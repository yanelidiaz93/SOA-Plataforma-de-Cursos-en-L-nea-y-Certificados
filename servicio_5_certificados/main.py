import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .consumer import ROUTING_KEY_ENTRADA, iniciar_consumidor, publicar_evento
from .database import Base, engine, get_db
from .models import Certificado
from .schemas import CertificadoResponse, EventoCursoCompletado


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    hilo_worker = threading.Thread(target=iniciar_consumidor, daemon=True)
    hilo_worker.start()
    yield


app = FastAPI(
    title="Servicio de emisión de certificados",
    description="Microservicio consumidor de RabbitMQ encargado de generar diplomas en PDF con sello digital y publicar eventos de emisión.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get(
    "/certificados",
    response_model=List[CertificadoResponse],
    tags=["Certificados"],
    summary="Listar certificados emitidos",
    description="Devuelve todos los diplomas generados y almacenados en certificados.db.",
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