import logging
import os
import uuid
from contextlib import asynccontextmanager
from typing import List, Optional

import httpx
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Pago
from .schemas import PagoCreate, PagoResponse

logger = logging.getLogger("pagos")
URL_CURSOS = os.getenv("URL_CURSOS", "http://127.0.0.1:8001")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Servicio de Pasarela de Pagos",
    description="Microservicio encargado de autorizar o rechazar cobros y registrar transacciones.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.post(
    "/pagos",
    response_model=PagoResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Pagos"],
    summary="Procesar cobro de inscripción",
    description=(
        "Verifica contra el catálogo que el monto cubra el precio del curso y procesa la autorización. "
    ),
)
async def procesar_pago(datos: PagoCreate, db: Session = Depends(get_db)):
    referencia = f"PAY-{uuid.uuid4().hex[:10].upper()}"

    # 1. Consultar precio oficial
    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            resp_curso = await client.get(f"{URL_CURSOS}/cursos/{datos.curso_id}")
        except httpx.RequestError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No se pudo verificar el precio del curso en :8001.",
            )

        if resp_curso.status_code == status.HTTP_404_NOT_FOUND:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"El curso {datos.curso_id} no existe en el catálogo.",
            )
        resp_curso.raise_for_status()
        precio_oficial = float(resp_curso.json()["precio"])

   # 2. Validar que el monto pagado no sea menor al costo del curso
    if datos.monto < precio_oficial:
        pago_insuficiente = Pago(
            referencia=referencia,
            estudiante_id=datos.estudiante_id,
            curso_id=datos.curso_id,
            monto=datos.monto,
            metodo_pago=datos.metodo_pago,
            estatus="RECHAZADO",
            mensaje=f"Monto insuficiente: se enviaron ${datos.monto:.2f}, pero el curso cuesta ${precio_oficial:.2f}.",
        )
        db.add(pago_insuficiente)
        db.commit()
        db.refresh(pago_insuficiente)

        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={
                "mensaje": "Pago rechazado: monto menor al costo del curso.",
                "referencia": referencia,
                "monto_enviado": datos.monto,
                "precio_curso": precio_oficial,
            },
        )

    # 3. Simulación de fallo de fondos / tarjeta rechazada
    if datos.simular_fallo:
        pago_rechazado = Pago(
            referencia=referencia,
            estudiante_id=datos.estudiante_id,
            curso_id=datos.curso_id,
            monto=datos.monto,
            metodo_pago=datos.metodo_pago,
            estatus="RECHAZADO",
            mensaje="Fondos insuficientes o tarjeta declinada por el banco emisor.",
        )
        db.add(pago_rechazado)
        db.commit()
        db.refresh(pago_rechazado)

        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={
                "mensaje": "Pago rechazado por la pasarela bancaria.",
                "referencia": referencia,
                "motivo": pago_rechazado.mensaje,
            },
        )

    # 4. Cobro aprobado
    nuevo_pago = Pago(
        referencia=referencia,
        estudiante_id=datos.estudiante_id,
        curso_id=datos.curso_id,
        monto=datos.monto,
        metodo_pago=datos.metodo_pago,
        estatus="APROBADO",
        mensaje="Cargo autorizado correctamente.",
    )
    db.add(nuevo_pago)
    db.commit()
    db.refresh(nuevo_pago)
    return nuevo_pago


@app.get(
    "/pagos",
    response_model=List[PagoResponse],
    tags=["Pagos"],
    summary="Listar historial de transacciones",
)
def listar_pagos(estudiante_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(Pago)
    if estudiante_id is not None:
        query = query.filter(Pago.estudiante_id == estudiante_id)
    return query.order_by(Pago.id.desc()).all()