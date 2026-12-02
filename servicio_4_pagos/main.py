import uuid
from contextlib import asynccontextmanager
from typing import List, Optional
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Pago
from .schemas import PagoCreate, PagoResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Servicio de Pasarela de Pagos",
    description="Microservicio encargado de procesar transacciones, validar fondos y emitir comprobantes de cobro para inscripciones.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.post(
    "/pagos",
    response_model=PagoResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Pagos"],
    summary="Procesar cobro de inscripción",
    description="Valida y registra un pago.",
)
def procesar_pago(pago: PagoCreate, db: Session = Depends(get_db)):
    referencia = f"PAY-{uuid.uuid4().hex[:10].upper()}"
    metodo_normalizado = pago.metodo_pago.strip().lower()

    rechazado = pago.simular_fallo or metodo_normalizado in {
        "tarjeta_rechazada",
        "rechazado",
        "sin_fondos",
    }

    if rechazado:
        registro_fallido = Pago(
            estudiante_id=pago.estudiante_id,
            curso_id=pago.curso_id,
            monto=pago.monto,
            metodo_pago=metodo_normalizado,
            estatus="RECHAZADO",
            referencia=referencia,
            mensaje="Transacción declinada por la entidad emisora.",
        )
        db.add(registro_fallido)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={
                "estatus": "RECHAZADO",
                "referencia": referencia,
                "mensaje": "Pago declinado: fondos insuficientes o método de pago rechazado.",
            },
        )

    nuevo_pago = Pago(
        estudiante_id=pago.estudiante_id,
        curso_id=pago.curso_id,
        monto=pago.monto,
        metodo_pago=metodo_normalizado,
        estatus="APROBADO",
        referencia=referencia,
        mensaje="Pago autorizado y liquidado correctamente.",
    )
    db.add(nuevo_pago)
    db.commit()
    db.refresh(nuevo_pago)
    return nuevo_pago


@app.get(
    "/pagos",
    response_model=List[PagoResponse],
    tags=["Pagos"],
    summary="Listar historial de pagos",
    description="Devuelve todas las transacciones registradas, con filtro opcional por estudiante.",
)
def listar_pagos(estudiante_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(Pago)
    if estudiante_id is not None:
        query = query.filter(Pago.estudiante_id == estudiante_id)
    return query.order_by(Pago.id.desc()).all()


@app.get(
    "/pagos/{pago_id}",
    response_model=PagoResponse,
    tags=["Pagos"],
    summary="Consultar pago por ID",
    description="Obtiene el detalle y referencia de una transacción específica.",
)
def obtener_pago(pago_id: int, db: Session = Depends(get_db)):
    pago = db.query(Pago).filter(Pago.id == pago_id).first()
    if not pago:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro de pago no encontrado",
        )
    return pago