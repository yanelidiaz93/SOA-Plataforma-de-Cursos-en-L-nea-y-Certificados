from datetime import datetime
from sqlalchemy import Column, DateTime, Integer, String
from .database import Base


class Certificado(Base):
    __tablename__ = "certificados"

    id = Column(Integer, primary_key=True, index=True)
    folio = Column(String(50), unique=True, index=True, nullable=False)
    inscripcion_id = Column(Integer, nullable=False)
    estudiante_id = Column(Integer, nullable=False)
    estudiante_nombre = Column(String(120), nullable=False)
    estudiante_correo = Column(String(150), nullable=False)
    curso_id = Column(Integer, nullable=False)
    curso_titulo = Column(String(150), nullable=False)
    instructor = Column(String(120), nullable=False)
    ruta_pdf = Column(String(255), nullable=False)
    hash_validacion = Column(String(64), nullable=False)
    fecha_emision = Column(DateTime, default=datetime.utcnow, nullable=False)