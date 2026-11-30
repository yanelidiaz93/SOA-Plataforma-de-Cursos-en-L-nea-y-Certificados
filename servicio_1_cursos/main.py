from contextlib import asynccontextmanager
from typing import List
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Curso
from .schemas import CursoCreate, CursoEstatusUpdate, CursoResponse, CursoUpdate

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(
    title="Servicio de Cursos y Contenidos",
    description="Microservicio encargado de la gestión del catálogo de cursos, instructores y precios del módulo.",
    version="1.0.0",
    lifespan=lifespan
)


#----------------ENDPOINTS----------------------

@app.post(
    "/cursos",
    response_model=CursoResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Cursos"],
    summary="Registrar un nuevo curso",
    description="Crea un curso en el catálogo con su instructor y preciO.",
)
def crear_curso(curso: CursoCreate, db: Session = Depends(get_db)):
    nuevo = Curso(**curso.model_dump())
    db.add(nuevo)
    db.commit()
    db.refresh(nuevo)
    return nuevo


@app.get(
    "/cursos",
    response_model=List[CursoResponse],
    tags=["Cursos"],
    summary="Mostrar catálogo de cursos",
    description="Devuelve todos los cursos registrados, con opción de filtrar solo los activos.",
)
def listar_cursos(solo_activos: bool = False, db: Session = Depends(get_db)):
    query = db.query(Curso)
    if solo_activos:
        query = query.filter(Curso.activo.is_(True))
    return query.all()


@app.get(
    "/cursos/{curso_id}",
    response_model=CursoResponse,
    tags=["Cursos"],
    summary="Consultar curso por ID",
    description="Obtiene los datos, instructor, precio y disponibilidad de un curso específico.",
)
def obtener_curso(curso_id: int, db: Session = Depends(get_db)):
    curso = db.query(Curso).filter(Curso.id == curso_id).first()
    if not curso:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso no encontrado")
    return curso


@app.patch(
    "/cursos/{curso_id}",
    response_model=CursoResponse,
    tags=["Cursos"],
    summary="Actualizar información del curso",
    description="Modifica parcialmente título, descripción, instructor o precio de un curso.",
)
def actualizar_curso(curso_id: int, datos: CursoUpdate, db: Session = Depends(get_db)):
    curso = db.query(Curso).filter(Curso.id == curso_id).first()
    if not curso:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso no encontrado")

    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(curso, campo, valor)

    db.commit()
    db.refresh(curso)
    return curso


@app.patch(
    "/cursos/{curso_id}/estatus",
    response_model=CursoResponse,
    tags=["Cursos"],
    summary="Activar o desactivar curso",
    description="Cambia la disponibilidad del curso para nuevas inscripciones.",
)
def cambiar_estatus(curso_id: int, body: CursoEstatusUpdate, db: Session = Depends(get_db)):
    curso = db.query(Curso).filter(Curso.id == curso_id).first()
    if not curso:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso no encontrado")

    curso.activo = body.activo
    db.commit()
    db.refresh(curso)
    return curso


@app.delete(
    "/cursos/{curso_id}",
    status_code=status.HTTP_200_OK,
    tags=["Cursos"],
    summary="Eliminar curso",
    description="Elimina un curso del catálogo por su ID.",
)
def eliminar_curso(curso_id: int, db: Session = Depends(get_db)):
    curso = db.query(Curso).filter(Curso.id == curso_id).first()
    if not curso:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso no encontrado")

    db.delete(curso)
    db.commit()
    return {"mensaje": f"Curso {curso_id} eliminado correctamente"}