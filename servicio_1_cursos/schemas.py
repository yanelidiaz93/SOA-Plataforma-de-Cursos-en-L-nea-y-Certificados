from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

#----------ESQUEMAS PYDANTIC CON EJEMPLOS----------------

class CursoCreate(BaseModel):
    titulo: str = Field(..., min_length=3, description="Nombre del curso")
    descripcion: Optional[str] = Field(None, description="Temario o resumen del curso")
    instructor: str = Field(..., min_length=3, description="Nombre del instructor titular")
    precio: float = Field(..., gt=0, description="Costo de inscripción al curso")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "titulo": "Arquitectura Orientada a Servicios con FastAPI",
                    "descripcion": "Diseño de microservicios REST y mensajería con RabbitMQ",
                    "instructor": "Ing. Santiago Torres",
                    "precio": 499.00,
                }
            ]
        }
    }

class CursoUpdate(BaseModel):
    titulo: Optional[str] = Field(default=None,
        min_length=3,
        description="Nuevo nombre del curso",
        example="Arquitectura SOA con FastAPI y RabbitMQ",
    )
    descripcion: Optional[str] = Field(
        default=None,
        description="Nuevo temario o resumen del curso",
        example="Actualizado con laboratorio de Dead Letter Queues",
    )
    instructor: Optional[str] = Field(
        default=None,
        min_length=3,
        description="Nuevo nombre del instructor titular",
        example="Ing. Santiago Torres",
    )
    precio: Optional[float] = Field(
        default=None,
        gt=0,
        description="Nuevo costo de inscripción mayor a 0",
        example=549.0,
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "precio": 549.00,
                    "descripcion": "Actualizado con laboratorio de Dead Letter Queues",
                }
            ]
        }
    }

class CursoEstatusUpdate(BaseModel):
    activo: bool = Field(..., description="Define si el curso acepta nuevas inscripciones")

    model_config = {
        "json_schema_extra": {
            "examples": [{"activo": True}]
        }
    }

# Esquema de salida: Define los campos exactos que tendrá cada curso al responder
class CursoResponse(BaseModel):
    id: int
    titulo: str
    descripcion: Optional[str]
    instructor: str
    precio: float
    activo: bool

    model_config = ConfigDict(from_attributes=True)