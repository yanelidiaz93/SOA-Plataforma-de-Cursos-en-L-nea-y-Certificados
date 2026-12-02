from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Float, Integer, String
from .database import Base


class Pago(Base):
    __tablename__ = "pagos"

    id = Column(Integer, primary_key=True, index=True)
    estudiante_id = Column(Integer, nullable=False, index=True)
    curso_id = Column(Integer, nullable=False, index=True)
    monto = Column(Float, nullable=False)
    metodo_pago = Column(String(50), nullable=False)
    estatus = Column(String(30), nullable=False)  # pago aprobado o rechazado
    referencia = Column(String(60), unique=True, nullable=False)
    mensaje = Column(String(250), nullable=False)
    fecha_creacion = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )