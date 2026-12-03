from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Float, Integer, String
from .database import Base


class Inscripcion(Base):
    __tablename__ = "inscripciones"

    id = Column(Integer, primary_key=True, index=True)
    estudiante_id = Column(Integer, nullable=False, index=True)
    estudiante_nombre = Column(String(120), nullable=False)
    estudiante_correo = Column(String(150), nullable=False)
    curso_id = Column(Integer, nullable=False, index=True)
    curso_titulo = Column(String(150), nullable=False)
    monto_pagado = Column(Float, nullable=False)
    pago_referencia = Column(String(60), nullable=True)
    estatus = Column(
        String(40),
        nullable=False,
        default="PENDIENTE",
    )  # CONFIRMADA, CANCELADA, COMPLETADA
    detalle_estado = Column(String(300), nullable=False)
    fecha_creacion = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )