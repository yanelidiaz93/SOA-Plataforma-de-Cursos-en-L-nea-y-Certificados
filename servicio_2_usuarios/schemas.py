from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

class EstudianteCreate(BaseModel):
    nombre: str = Field(..., min_length=2, description="Nombre completo del estudiante")
    correo: str = Field(..., min_length=5, description="Correo electrónico del estudiante")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "nombre": "Yneli Díaz",
                    "correo": "yanelidiaz93@gmail.com",
                }
            ]
        }
    }


class EstudianteUpdate(BaseModel):
    nombre: Optional[str] = Field(
        default=None,
        min_length=2,
        description="Nuevo nombre del estudiante",
        example="Yneli Díaz García",
    )
    correo: Optional[str] = Field(
        default=None,
        min_length=5,
        description="Nuevo correo electrónico",
        example="l22140752@queretaro.tecnm.mx",
    )
    activo: Optional[bool] = Field(
        default=None,
        description="Estatus activo del perfil de estudiante",
        example=True,
    )


class EstudianteResponse(BaseModel):
    id: int
    nombre: str
    correo: str
    activo: bool

    model_config = ConfigDict(from_attributes=True)


class AvanceUpdate(BaseModel):
    curso_id: int = Field(..., gt=0, description="ID del curso en el que avanza el alumno")
    progreso: float = Field(..., ge=0.0, le=100.0, description="Porcentaje de avance del curso (de 0 a 100)")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "curso_id": 1,
                    "progreso": 100.0,
                }
            ]
        }
    }


class AvanceResponse(BaseModel):
    id: int
    estudiante_id: int
    curso_id: int
    progreso: float
    completado: bool

    model_config = ConfigDict(from_attributes=True)