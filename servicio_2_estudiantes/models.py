from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, String, UniqueConstraint
from .database import Base


class Estudiante(Base):
    __tablename__ = "estudiantes"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(120), nullable=False)
    correo = Column(String(150), unique=True, index=True, nullable=False)
    activo = Column(Boolean, default=True, nullable=False)


class Avance(Base):
    __tablename__ = "avances"
    __table_args__ = (UniqueConstraint("estudiante_id", "curso_id", name="uq_estudiante_curso"),)

    id = Column(Integer, primary_key=True, index=True)
    estudiante_id = Column(Integer, ForeignKey("estudiantes.id", ondelete="CASCADE"), nullable=False)
    curso_id = Column(Integer, nullable=False)
    progreso = Column(Float, default=0.0, nullable=False)
    completado = Column(Boolean, default=False, nullable=False)