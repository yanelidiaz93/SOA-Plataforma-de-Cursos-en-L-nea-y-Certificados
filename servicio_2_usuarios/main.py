from contextlib import asynccontextmanager
from typing import List, Optional
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Avance, Estudiante
from .schemas import (
    AvanceResponse,
    AvanceUpdate,
    EstudianteCreate,
    EstudianteResponse,
    EstudianteUpdate,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(
    title="Servicio de Estudiantes",
    description="Microservicio encargado de gestionar perfiles de alumnos y su avance en los cursos de la plataforma.",
    version="1.0.0",
    lifespan=lifespan,
)

@app.post(
    "/estudiantes",
    response_model=EstudianteResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Estudiantes"],
    summary="Registrar estudiante",
    description="Crea un estudiante con su nombre, correo y estado (activo/ inactivo)."
)
def crear_estudiante(estudiante: EstudianteCreate, db: Session = Depends(get_db)):
    nuevo = Estudiante(
        nombre=estudiante.nombre.strip(),
        correo=estudiante.correo.strip().lower(),
    )
    db.add(nuevo)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un estudiante registrado con ese correo",
        )
    db.refresh(nuevo)
    return nuevo

@app.get(
    "/estudiantes",
    response_model=List[EstudianteResponse],
    tags=["Estudiantes"],
    summary="Listar estudiantes",
    description="Muestra todos los estudiantes registrados."
)
def listar_estudiantes(db: Session = Depends(get_db)):
    return db.query(Estudiante).all()

@app.get(
    "/estudiantes/{estudiante_id}",
    response_model=EstudianteResponse,
    tags=["Estudiantes"],
    summary="Consultar estudiante por ID",
    description="Obtiene los datos de un estudiante específico"
)
def obtener_estudiante(estudiante_id: int, db: Session = Depends(get_db)):
    est = db.query(Estudiante).filter(Estudiante.id == estudiante_id).first()
    if not est:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estudiante no encontrado")
    return est

@app.patch(
    "/estudiantes/{estudiante_id}",
    response_model=EstudianteResponse,
    tags=["Estudiantes"],
    summary="Actualizar perfil de estudiante",
    description="Modifica parcialmente nombre, correo o estado de activo."
)
def actualizar_estudiante(estudiante_id: int, datos: EstudianteUpdate, db: Session = Depends(get_db)):
    est = db.query(Estudiante).filter(Estudiante.id == estudiante_id).first()
    if not est:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estudiante no encontrado")

    campos = datos.model_dump(exclude_unset=True)
    if "nombre" in campos and campos["nombre"] is not None:
        campos["nombre"] = campos["nombre"].strip()
    if "correo" in campos and campos["correo"] is not None:
        campos["correo"] = campos["correo"].strip().lower()

    for campo, valor in campos.items():
        setattr(est, campo, valor)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo ya está registrado en otro estudiante",
        )
    db.refresh(est)
    return est

@app.post(
    "/estudiantes/{estudiante_id}/avance",
    response_model=AvanceResponse,
    tags=["Avance"],
    summary="Registrar o actualizar avance en curso",
    description= "Actualiza el avance de progreso en un curso para un estudiante específico."
)
def registrar_avance(estudiante_id: int, avance: AvanceUpdate, db: Session = Depends(get_db)):
    est = db.query(Estudiante).filter(Estudiante.id == estudiante_id).first()
    if not est:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estudiante no encontrado")

    completado = avance.progreso >= 100.0
    registro = (
        db.query(Avance)
        .filter(Avance.estudiante_id == estudiante_id, Avance.curso_id == avance.curso_id)
        .first()
    )

    if registro:
        registro.progreso = avance.progreso
        registro.completado = completado
    else:
        registro = Avance(
            estudiante_id=estudiante_id,
            curso_id=avance.curso_id,
            progreso=avance.progreso,
            completado=completado,
        )
        db.add(registro)

    db.commit()
    db.refresh(registro)
    return registro

@app.get(
    "/estudiantes/{estudiante_id}/avance",
    response_model=List[AvanceResponse],
    tags=["Avance"],
    summary="Consultar avance de un estudiante",
    description="Muestra el avance registrado de un estudiante en un curso específico."
)
def consultar_avance(
    estudiante_id: int,
    curso_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    est = db.query(Estudiante).filter(Estudiante.id == estudiante_id).first()
    if not est:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estudiante no encontrado")

    query = db.query(Avance).filter(Avance.estudiante_id == estudiante_id)
    if curso_id is not None:
        query = query.filter(Avance.curso_id == curso_id)
    return query.all()