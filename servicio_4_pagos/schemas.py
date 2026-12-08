from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class PagoCreate(BaseModel):
    estudiante_id: int = Field(..., gt=0, description="ID del estudiante que realiza el pago")
    curso_id: int = Field(..., gt=0, description="ID del curso a pagar")
    monto: float = Field(..., gt=0, description="Monto total a cobrar en MXN")
    metodo_pago: str = Field(
        default="tarjeta_credito",
        min_length=3,
        description="Método de pago (ej. efectivo, tarjeta, tarjeta_credito, tarjeta_debito, transferencia, tarjeta_rechazada)",
    )
    simular_fallo: bool = Field(
        default=False,
        description="Si True (o metodo_pago es 'tarjeta_rechazada'), simula fondos insuficientes y retorna HTTP 402.",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "estudiante_id": 1,
                    "curso_id": 1,
                    "monto": 499.00,
                    "metodo_pago": "tarjeta_credito",
                    "simular_fallo": False,
                }
            ]
        }
    }


class PagoResponse(BaseModel):
    id: int
    estudiante_id: int
    curso_id: int
    monto: float
    metodo_pago: str
    estatus: str
    referencia: str
    mensaje: str
    fecha_creacion: datetime

    model_config = ConfigDict(from_attributes=True)