import logging
import os
from contextlib import asynccontextmanager
from typing import List, Optional

import httpx
from fastapi import Body, Depends, FastAPI, HTTPException, status
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Inscripcion
from .rabbitmq_publisher import publicar_evento
from .schemas import CompletarCursoRequest, InscripcionCreate, InscripcionResponse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("orquestador")

URL_CURSOS = os.getenv("URL_CURSOS", "http://127.0.0.1:8001")
URL_ESTUDIANTES = os.getenv("URL_ESTUDIANTES", "http://127.0.0.1:8002")
URL_PAGOS = os.getenv("URL_PAGOS", "http://127.0.0.1:8004")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Servicio Orquestador de Inscripciones",
    description=(
        "Microservicio central que coordina la inscripción de estudiantes a cursos, "
        "gestiona el proceso de pago y valida la disponibilidad."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


async def _cambiar_estatus_curso(client: httpx.AsyncClient, curso_id: int, activo: bool) -> None:
    """Ejecuta bloqueo o desbloqueo temporal del curso en el Servicio de Cursos"""
    try:
        resp = await client.patch(
            f"{URL_CURSOS}/cursos/{curso_id}/estatus",
            json={"activo": activo},
        )
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        logger.error("Error al actualizar estatus del curso %s a activo=%s: %s", curso_id, activo, exc)


@app.post(
    "/inscripciones",
    response_model=InscripcionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Inscripciones"],
    summary="Orquestar inscripción completa (Saga distribuida)",
    description=(
        "1) Valida estudiante y curso."
        "2) Bloquea temporalmente el curso. "
        "3) Procesa el pago. Si falla, ejecuta un rollback. "
        "4) Confirma inscripción, inicializa avance en el servicio de Estudiantes y publica evento en RabbitMQ."
    ),
)
async def crear_inscripcion(datos: InscripcionCreate, db: Session = Depends(get_db)):
    async with httpx.AsyncClient(timeout=8.0) as client:
        # Validar Estudiante
        try:
            resp_est = await client.get(f"{URL_ESTUDIANTES}/estudiantes/{datos.estudiante_id}")
        except httpx.RequestError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de Estudiantes (:8002) no disponible.",
            )

        if resp_est.status_code == status.HTTP_404_NOT_FOUND:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estudiante no encontrado.")
        resp_est.raise_for_status()
        estudiante = resp_est.json()

        if not estudiante.get("activo", False):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El estudiante se encuentra inactivo y no puede inscribirse.",
            )

        # 2. Validar Curso
        try:
            resp_curso = await client.get(f"{URL_CURSOS}/cursos/{datos.curso_id}")
        except httpx.RequestError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de Cursos (:8001) no disponible.",
            )

        if resp_curso.status_code == status.HTTP_404_NOT_FOUND:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso no encontrado.")
        resp_curso.raise_for_status()
        curso = resp_curso.json()

        if not curso.get("activo", False):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="El curso no está disponible actualmente (bloqueado o inactivo).",
            )

        precio_curso = float(curso["precio"])

        # 3. Bloquear temporalmente el curso durante la transacción distribuida
        await _cambiar_estatus_curso(client, datos.curso_id, activo=False)

        # 4. Procesar Pago
        try:
            resp_pago = await client.post(
                f"{URL_PAGOS}/pagos",
                json={
                    "estudiante_id": datos.estudiante_id,
                    "curso_id": datos.curso_id,
                    "monto": precio_curso,
                    "metodo_pago": datos.metodo_pago,
                    "simular_fallo": datos.simular_fallo_pago,
                },
            )
        except httpx.RequestError:
            # Rollback. Liberar curso porque la pasarela no respondió
            await _cambiar_estatus_curso(client, datos.curso_id, activo=True)
            inscripcion_fallida = Inscripcion(
                estudiante_id=datos.estudiante_id,
                estudiante_nombre=estudiante["nombre"],
                estudiante_correo=estudiante["correo"],
                curso_id=datos.curso_id,
                curso_titulo=curso["titulo"],
                monto_pagado=precio_curso,
                pago_referencia=None,
                estatus="CANCELADA_ERROR_PASARELA",
                detalle_estado="Pasarela de pagos (:8004) no disponible. Curso restaurado.",
            )
            db.add(inscripcion_fallida)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Pasarela de pagos no disponible. El curso volvió a estar disponible.",
            )

        # Verificar si el pago fue rechazado
        if resp_pago.status_code >= 400:
            # ROLLBACK DISTRIBUIDO: restaurar disponibilidad del curso en :8001
            await _cambiar_estatus_curso(client, datos.curso_id, activo=True)

            detalle_pago = {}
            try:
                detalle_pago = resp_pago.json().get("detail", {})
            except Exception:
                pass

            referencia_fallida = detalle_pago.get("referencia") if isinstance(detalle_pago, dict) else None
            inscripcion_cancelada = Inscripcion(
                estudiante_id=datos.estudiante_id,
                estudiante_nombre=estudiante["nombre"],
                estudiante_correo=estudiante["correo"],
                curso_id=datos.curso_id,
                curso_titulo=curso["titulo"],
                monto_pagado=precio_curso,
                pago_referencia=referencia_fallida,
                estatus="CANCELADA_PAGO_FALLIDO",
                detalle_estado="Pago rechazado, curso restaurado.",
            )
            db.add(inscripcion_cancelada)
            db.commit()

            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail={
                    "mensaje": "Inscripción cancelada por pago rechazado. Rollback aplicado en Servicio de Cursos.",
                    "inscripcion_id": inscripcion_cancelada.id,
                    "curso_restaurado": True,
                    "detalle_pasarela": detalle_pago,
                },
            )

        pago_aprobado = resp_pago.json()

        # Pago exitoso. Liberar catálogo para nuevos alumnos e inicializar avance en :8002
        await _cambiar_estatus_curso(client, datos.curso_id, activo=True)

        try:
            await client.post(
                f"{URL_ESTUDIANTES}/estudiantes/{datos.estudiante_id}/avance",
                json={"curso_id": datos.curso_id, "progreso": 0.0},
            )
        except httpx.HTTPError as exc:
            logger.warning("No se pudo inicializar avance en el servicio de estudiantes: %s", exc)

    # Guardar inscripción confirmada en SQLite
    nueva_inscripcion = Inscripcion(
        estudiante_id=datos.estudiante_id,
        estudiante_nombre=estudiante["nombre"],
        estudiante_correo=estudiante["correo"],
        curso_id=datos.curso_id,
        curso_titulo=curso["titulo"],
        monto_pagado=precio_curso,
        pago_referencia=pago_aprobado["referencia"],
        estatus="CONFIRMADA",
        detalle_estado="Inscripción confirmada y pago liquidado.",
    )
    db.add(nueva_inscripcion)
    db.commit()
    db.refresh(nueva_inscripcion)

    # Publicar evento asíncrono en RabbitMQ
    publicado = publicar_evento(
        routing_key="inscripcion.confirmada",
        payload={
            "inscripcion_id": nueva_inscripcion.id,
            "estudiante_id": nueva_inscripcion.estudiante_id,
            "estudiante_nombre": nueva_inscripcion.estudiante_nombre,
            "estudiante_correo": nueva_inscripcion.estudiante_correo,
            "curso_id": nueva_inscripcion.curso_id,
            "curso_titulo": nueva_inscripcion.curso_titulo,
            "instructor": curso["instructor"],
            "monto_pagado": nueva_inscripcion.monto_pagado,
            "pago_referencia": nueva_inscripcion.pago_referencia,
        },
    )

    respuesta = InscripcionResponse.model_validate(nueva_inscripcion)
    respuesta.evento_rabbitmq_publicado = publicado
    return respuesta


@app.post(
    "/inscripciones/{inscripcion_id}/completar",
    response_model=InscripcionResponse,
    tags=["Inscripciones"],
    summary="Marcar curso como completado y emitir evento de certificado",
    description=(
        "Actualiza el avance del estudiante al 100%, marca la inscripción como COMPLETADA "
        "y notificar."
    ),
)
async def completar_curso(
    inscripcion_id: int,
    opciones: CompletarCursoRequest = Body(default_factory=CompletarCursoRequest),
    db: Session = Depends(get_db),
):
    inscripcion = db.query(Inscripcion).filter(Inscripcion.id == inscripcion_id).first()
    if not inscripcion:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inscripción no encontrada.")

    if inscripcion.estatus == "CANCELADA_PAGO_FALLIDO":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se puede completar una inscripción cuyo pago fue rechazado.",
        )

    instructor = "Instructor Titular"
    async with httpx.AsyncClient(timeout=8.0) as client:
        # Actualizar avance al 100%
        try:
            resp_avance = await client.post(
                f"{URL_ESTUDIANTES}/estudiantes/{inscripcion.estudiante_id}/avance",
                json={"curso_id": inscripcion.curso_id, "progreso": 100.0},
            )
            resp_avance.raise_for_status()
        except httpx.HTTPError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No se pudo actualizar el avance al 100%.",
            )

        # Consultar instructor actualizado
        try:
            resp_curso = await client.get(f"{URL_CURSOS}/cursos/{inscripcion.curso_id}")
            if resp_curso.status_code == 200:
                instructor = resp_curso.json().get("instructor", instructor)
        except httpx.HTTPError:
            pass

    inscripcion.estatus = "COMPLETADA"
    inscripcion.detalle_estado = "Curso completado al 100%. Solicitud de certificado enviada."
    db.commit()
    db.refresh(inscripcion)

    publicado = publicar_evento(
        routing_key="curso.completado",
        payload={
            "inscripcion_id": inscripcion.id,
            "estudiante_id": inscripcion.estudiante_id,
            "estudiante_nombre": inscripcion.estudiante_nombre,
            "estudiante_correo": inscripcion.estudiante_correo,
            "curso_id": inscripcion.curso_id,
            "curso_titulo": inscripcion.curso_titulo,
            "instructor": instructor,
            "simular_error": opciones.simular_error_certificado,
            "simular_error_correo": opciones.simular_error_correo,
        },
    )

    respuesta = InscripcionResponse.model_validate(inscripcion)
    respuesta.evento_rabbitmq_publicado = publicado
    return respuesta


@app.get(
    "/inscripciones",
    response_model=List[InscripcionResponse],
    tags=["Inscripciones"],
    summary="Listar todas las inscripciones del sistema",
    description="Devuelve el historial completo de matrículas (confirmadas, canceladas por rollback y completadas).",
)
def listar_todas_inscripciones(db: Session = Depends(get_db)):
    return db.query(Inscripcion).order_by(Inscripcion.id.desc()).all()


@app.get(
    "/inscripciones/estudiante/{estudiante_id}",
    response_model=List[InscripcionResponse],
    tags=["Inscripciones"],
    summary="Listar inscripciones de un estudiante",
    description="Filtra y devuelve todas las inscripciones asociadas al ID de un estudiante específico.",
)
def listar_inscripciones_por_estudiante(estudiante_id: int, db: Session = Depends(get_db)):
    return (
        db.query(Inscripcion)
        .filter(Inscripcion.estudiante_id == estudiante_id)
        .order_by(Inscripcion.id.desc())
        .all()
    )


@app.get(
    "/inscripciones/{inscripcion_id}",
    response_model=InscripcionResponse,
    tags=["Inscripciones"],
    summary="Consultar inscripción por ID",
)
def obtener_inscripcion(inscripcion_id: int, db: Session = Depends(get_db)):
    inscripcion = db.query(Inscripcion).filter(Inscripcion.id == inscripcion_id).first()
    if not inscripcion:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inscripción no encontrada.")
    return inscripcion