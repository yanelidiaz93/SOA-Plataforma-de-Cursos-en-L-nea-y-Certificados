from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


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
        description="Si es True, fuerza una excepción para probar los reintentos y el envío a DLQ",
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