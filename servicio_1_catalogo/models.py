from sqlalchemy import Boolean, Column, Float, Integer, String
from .database import Base


class Curso(Base):
    __tablename__ = "cursos"

    id = Column(Integer, primary_key=True, index=True)
    titulo = Column(String(150), nullable=False)
    descripcion = Column(String(500), nullable=True)
    instructor = Column(String(120), nullable=False)
    precio = Column(Float, nullable=False)
    activo = Column(Boolean, default=True, nullable=False)