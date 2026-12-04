from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class InscripcionCreate(BaseModel):
    estudiante_id: int = Field(..., gt=0, description="ID del estudiante a inscribir")
    curso_id: int = Field(..., gt=0, description="ID del curso seleccionado")
    metodo_pago: str = Field(
        default="tarjeta_credito",
        min_length=3,
        description="Método de pago enviado a la pasarela de pagos",
    )
    simular_fallo_pago: bool = Field(
        default=False,
        description="En caso de ser True, fuerza un rechazo de pago para pruebas de flujo de error",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "estudiante_id": 1,
                    "curso_id": 1,
                    "metodo_pago": "tarjeta_credito",
                    "simular_fallo_pago": False,
                }
            ]
        }
    }

class CompletarCursoRequest(BaseModel):
    simular_error_certificado: bool = Field(
        default=False,
        description="Simulación de un error, prueba con tres intentos y envío a DLQ.",
    )
    simular_error_correo: bool = Field(
        default=False,
        description="Simulación de un error en el envío de correo, prueba con tres intentos y envío a DLQ.",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "simular_error_certificado": False,
                    "simular_error_correo": False,
                }
            ]
        }
    }

class InscripcionResponse(BaseModel):
    id: int
    estudiante_id: int
    estudiante_nombre: str
    estudiante_correo: str
    curso_id: int
    curso_titulo: str
    monto_pagado: float
    pago_referencia: Optional[str]
    estatus: str
    detalle_estado: str
    evento_rabbitmq_publicado: Optional[bool] = None
    fecha_creacion: datetime

    model_config = ConfigDict(from_attributes=True)