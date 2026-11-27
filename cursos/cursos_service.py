import sqlite3
from contextlib import asynccontextmanager
from contextlib import contextmanager
from typing import List, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

DB_PATH = "cursos/cursos.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@asynccontextmanager
async def lifespan(app: FastAPI):
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cursos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                descripcion TEXT,
                instructor TEXT NOT NULL,
                precio REAL NOT NULL,
                activo INTEGER NOT NULL DEFAULT 1
            )
        """)
    yield

app = FastAPI(
    title="Servicio de Cursos y Contenidos",
    description="Microservicio encargado de la gestión del catálogo de cursos, instructores y precios del módulo.",
    version="1.0.0",
    lifespan=lifespan
)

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

#Lee cada columna por nombre, convierte el "activo" a booleano, y al final devuelve el objeto CursoResponse
def row_to_curso(row: sqlite3.Row) -> CursoResponse:
    return CursoResponse(
        id=row["id"],
        titulo=row["titulo"],
        descripcion=row["descripcion"],
        instructor=row["instructor"],
        precio=row["precio"],
        activo=bool(row["activo"]),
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
def crear_curso(curso: CursoCreate):
    with get_db() as conn:
        cursor = conn.execute(
            """
            INSERT INTO cursos (titulo, descripcion, instructor, precio, activo)
            VALUES (?, ?, ?, ?, 1)
            """,
            (curso.titulo, curso.descripcion, curso.instructor, curso.precio),
        )
        nuevo_id = cursor.lastrowid
        row = conn.execute("SELECT * FROM cursos WHERE id = ?", (nuevo_id,)).fetchone()
    return row_to_curso(row)


@app.get(
    "/cursos",
    response_model=List[CursoResponse],
    tags=["Cursos"],
    summary="Mostrar catálogo de cursos",
    description="Devuelve todos los cursos registrados, con opción de filtrar solo los activos.",
)
def listar_cursos(solo_activos: bool = False):
    with get_db() as conn:
        if solo_activos:
            rows = conn.execute("SELECT * FROM cursos WHERE activo = 1").fetchall()
        else:
            rows = conn.execute("SELECT * FROM cursos").fetchall()
    return [row_to_curso(r) for r in rows]


@app.get(
    "/cursos/{curso_id}",
    response_model=CursoResponse,
    tags=["Cursos"],
    summary="Consultar curso por ID",
    description="Obtiene los datos, instructor, precio y disponibilidad de un curso específico.",
)
def obtener_curso(curso_id: int):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM cursos WHERE id = ?", (curso_id,)).fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Curso con ID {curso_id} no encontrado",
        )
    return row_to_curso(row)


@app.patch(
    "/cursos/{curso_id}",
    response_model=CursoResponse,
    tags=["Cursos"],
    summary="Actualizar información del curso",
    description="Modifica parcialmente título, descripción, instructor o precio de un curso.",
)
def actualizar_curso(curso_id: int, datos: CursoUpdate):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM cursos WHERE id = ?", (curso_id,)).fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Curso con ID {curso_id} no encontrado",
            )

        campos = datos.model_dump(exclude_unset=True)
        if not campos:
            return row_to_curso(row)

        set_clause = ", ".join(f"{k} = ?" for k in campos)
        valores = list(campos.values()) + [curso_id]
        conn.execute(f"UPDATE cursos SET {set_clause} WHERE id = ?", valores)
        row_actualizada = conn.execute("SELECT * FROM cursos WHERE id = ?", (curso_id,)).fetchone()
    return row_to_curso(row_actualizada)


@app.patch(
    "/cursos/{curso_id}/estatus",
    response_model=CursoResponse,
    tags=["Cursos"],
    summary="Activar o desactivar curso",
    description="Cambia la disponibilidad del curso para nuevas inscripciones.",
)
def cambiar_estatus_curso(curso_id: int, estatus: CursoEstatusUpdate):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM cursos WHERE id = ?", (curso_id,)).fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Curso con ID {curso_id} no encontrado",
            )
        conn.execute(
            "UPDATE cursos SET activo = ? WHERE id = ?",
            (1 if estatus.activo else 0, curso_id),
        )
        row_actualizada = conn.execute("SELECT * FROM cursos WHERE id = ?", (curso_id,)).fetchone()
    return row_to_curso(row_actualizada)


@app.delete(
    "/cursos/{curso_id}",
    status_code=status.HTTP_200_OK,
    tags=["Cursos"],
    summary="Eliminar curso",
    description="Elimina un curso del catálogo por su ID.",
)
def eliminar_curso(curso_id: int):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM cursos WHERE id = ?", (curso_id,)).fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Curso con ID {curso_id} no encontrado",
            )
        conn.execute("DELETE FROM cursos WHERE id = ?", (curso_id,))
    return {"mensaje": f"Curso con ID {curso_id} eliminado correctamente"}