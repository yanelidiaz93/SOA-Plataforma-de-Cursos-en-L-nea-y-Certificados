import threading
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .consumer import iniciar_consumidor, publicar_evento_notificacion
from .database import Base, engine, get_db
from .models import Notificacion


# --- ESQUEMAS PYDANTIC ---
class NotificacionResponse(BaseModel):
    id: int
    certificado_id: int
    folio: str
    estudiante_id: int
    estudiante_nombre: str
    destinatario_correo: str
    curso_titulo: str
    asunto: str
    cuerpo_mensaje: str
    url_descarga: str
    estado: str
    fecha_envio: datetime

    model_config = ConfigDict(from_attributes=True)


class EventoCertificadoEmitido(BaseModel):
    certificado_id: int = Field(..., gt=0, description="ID interno del certificado emitido en :8005")
    folio: str = Field(..., min_length=5, description="Folio único del diploma (ej. CERT-2026-F743A0)")
    estudiante_id: int = Field(..., gt=0, description="ID del estudiante")
    estudiante_nombre: str = Field(..., min_length=2, description="Nombre completo del alumno")
    estudiante_correo: str = Field(..., min_length=5, description="Correo destino de la notificación")
    curso_titulo: str = Field(..., min_length=3, description="Nombre del curso completado")
    url_descarga: str = Field(..., description="Enlace REST para descargar el diploma PDF")
    hash_validacion: str = Field(..., description="Sello SHA-256 de autenticidad")
    simular_error_correo: bool = Field(
        default=False,
        description="Si es True, fuerza un fallo SMTP para probar los reintentos y envío a notificaciones_dlq",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "certificado_id": 1,
                    "folio": "CERT-2026-F743A0",
                    "estudiante_id": 1,
                    "estudiante_nombre": "Jhoel Hernández Perrusquia",
                    "estudiante_correo": "l21140780@queretaro.tecnm.mx",
                    "curso_titulo": "Arquitectura Orientada a Servicios con FastAPI",
                    "url_descarga": "http://localhost:8005/certificados/CERT-2026-F743A0/descargar",
                    "hash_validacion": "A1B2C3D4E5F6789012345678",
                    "simular_error_correo": False,
                }
            ]
        }
    }


# --- CICLO DE VIDA Y APP FASTAPI ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    hilo_worker = threading.Thread(target=iniciar_consumidor, daemon=True)
    hilo_worker.start()
    yield


app = FastAPI(
    title="Servicio de Notificaciones y Diplomas (Worker B)",
    description="Microservicio consumidor de RabbitMQ encargado de notificar por correo electrónico el enlace al diploma PDF emitido.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get(
    "/notificaciones",
    response_model=List[NotificacionResponse],
    tags=["Notificaciones"],
    summary="Listar historial de notificaciones",
    description="Devuelve todas las notificaciones de diplomas enviadas y almacenadas en servicio_6.db.",
)
def listar_notificaciones(db: Session = Depends(get_db)):
    return db.query(Notificacion).order_by(Notificacion.id.desc()).all()


@app.get(
    "/notificaciones/estudiante/{estudiante_id}",
    response_model=List[NotificacionResponse],
    tags=["Notificaciones"],
    summary="Consultar notificaciones por estudiante",
    description="Filtra los correos y enlaces de certificados enviados a un alumno específico.",
)
def listar_notificaciones_estudiante(estudiante_id: int, db: Session = Depends(get_db)):
    return (
        db.query(Notificacion)
        .filter(Notificacion.estudiante_id == estudiante_id)
        .order_by(Notificacion.id.desc())
        .all()
    )


@app.post(
    "/notificaciones/publicar-prueba",
    status_code=status.HTTP_202_ACCEPTED,
    tags=["Pruebas RabbitMQ"],
    summary="Simular evento certificado.emitido (Prueba independiente)",
    description="Publica manualmente un evento en RabbitMQ para probar el envío de correo y la cola notificaciones_dlq.",
)
def simular_evento_certificado(evento: EventoCertificadoEmitido):
    try:
        publicar_evento_notificacion(evento.model_dump())
        return {
            "mensaje": "Evento 'certificado.emitido' publicado en RabbitMQ correctamente",
            "cola_destino": "notificaciones_queue",
            "payload": evento.model_dump(),
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"No se pudo conectar con RabbitMQ: {str(e)}",
        )