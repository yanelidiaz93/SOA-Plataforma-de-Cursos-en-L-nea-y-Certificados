import threading
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import List
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .consumer import ROUTING_KEY_ENTRADA, iniciar_consumidor, publicar_evento
from .database import Base, engine, get_db
from .models import Certificado


# --- ESQUEMAS PYDANTIC ---
class CertificadoResponse(BaseModel):
    id: int
    folio: str
    inscripcion_id: int
    estudiante_id: int
    estudiante_nombre: str
    estudiante_correo: str
    curso_id: int
    curso_titulo: str
    instructor: str
    ruta_pdf: str
    hash_validacion: str
    fecha_emision: datetime

    model_config = ConfigDict(from_attributes=True)


class EventoCursoCompletado(BaseModel):
    inscripcion_id: int = Field(..., gt=0, description="ID de la matrícula completada")
    estudiante_id: int = Field(..., gt=0, description="ID del estudiante en :8002")
    estudiante_nombre: str = Field(..., min_length=2, description="Nombre completo del alumno")
    estudiante_correo: str = Field(..., min_length=5, description="Correo electrónico del alumno")
    curso_id: int = Field(..., gt=0, description="ID del curso en :8001")
    curso_titulo: str = Field(..., min_length=3, description="Título del curso finalizado")
    instructor: str = Field(..., min_length=3, description="Nombre del instructor del curso")
    simular_error: bool = Field(
        default=False,
        description="Si es True, fuerza una excepción para probar los reintentos y el envío a certificados_dlq",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "inscripcion_id": 101,
                    "estudiante_id": 1,
                    "estudiante_nombre": "Jhoel Hernández Perrusquia",
                    "estudiante_correo": "l21140780@queretaro.tecnm.mx",
                    "curso_id": 1,
                    "curso_titulo": "Arquitectura Orientada a Servicios con FastAPI",
                    "instructor": "Ing. Santiago Torres",
                    "simular_error": False,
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
    title="Servicio de Emisión de Certificados (Worker A)",
    description="Microservicio consumidor de RabbitMQ encargado de generar diplomas en PDF con sello digital y publicar eventos de emisión.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get(
    "/certificados",
    response_model=List[CertificadoResponse],
    tags=["Certificados"],
    summary="Listar certificados emitidos",
    description="Devuelve todos los diplomas generados y almacenados en servicio_5.db.",
)
def listar_certificados(db: Session = Depends(get_db)):
    return db.query(Certificado).order_by(Certificado.id.desc()).all()


@app.get(
    "/certificados/{folio}",
    response_model=CertificadoResponse,
    tags=["Certificados"],
    summary="Consultar certificado por folio",
    description="Obtiene los metadatos y sello digital de un certificado específico.",
)
def obtener_certificado(folio: str, db: Session = Depends(get_db)):
    cert = db.query(Certificado).filter(Certificado.folio == folio.upper()).first()
    if not cert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró ningún certificado con el folio {folio}",
        )
    return cert


@app.get(
    "/certificados/{folio}/descargar",
    tags=["Certificados"],
    summary="Descargar diploma en PDF",
    description="Devuelve el archivo PDF generado del diploma listo para visualizar o descargar.",
)
def descargar_certificado(folio: str, db: Session = Depends(get_db)):
    cert = db.query(Certificado).filter(Certificado.folio == folio.upper()).first()
    if not cert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificado no encontrado")

    ruta = Path(cert.ruta_pdf)
    if not ruta.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="El archivo PDF no existe en disco")

    return FileResponse(path=ruta, media_type="application/pdf", filename=f"{cert.folio}.pdf")


@app.post(
    "/certificados/publicar-prueba",
    status_code=status.HTTP_202_ACCEPTED,
    tags=["Pruebas RabbitMQ"],
    summary="Simular evento curso.completado (Prueba independiente)",
    description="Publica manualmente un mensaje en RabbitMQ para probar la generación asíncrona de diplomas y la DLQ sin depender del Orquestador (:8003).",
)
def simular_evento_orquestador(evento: EventoCursoCompletado):
    try:
        publicar_evento(ROUTING_KEY_ENTRADA, evento.model_dump())
        return {
            "mensaje": "Evento 'curso.completado' publicado en RabbitMQ correctamente",
            "cola_destino": "certificados_queue",
            "payload": evento.model_dump(),
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"No se pudo conectar con RabbitMQ: {str(e)}",
        )