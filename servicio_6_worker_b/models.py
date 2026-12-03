from datetime import datetime
from sqlalchemy import Column, DateTime, Integer, String, Text
from .database import Base


class Notificacion(Base):
    __tablename__ = "notificaciones"

    id = Column(Integer, primary_key=True, index=True)
    certificado_id = Column(Integer, nullable=False)
    folio = Column(String(50), index=True, nullable=False)
    estudiante_id = Column(Integer, index=True, nullable=False)
    estudiante_nombre = Column(String(120), nullable=False)
    destinatario_correo = Column(String(150), nullable=False)
    curso_titulo = Column(String(150), nullable=False)
    asunto = Column(String(200), nullable=False)
    cuerpo_mensaje = Column(Text, nullable=False)
    url_descarga = Column(String(255), nullable=False)
    estado = Column(String(30), default="ENVIADO", nullable=False)
    fecha_envio = Column(DateTime, default=datetime.utcnow, nullable=False)