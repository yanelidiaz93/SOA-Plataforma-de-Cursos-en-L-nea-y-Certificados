import sqlite3
from contextlib import asynccontextmanager
from typing import List, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

DB_PATH = "servicio_2_estudiantes/estudiantes.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@asynccontextmanager
async def lifespan(app: FastAPI):
    with get_db() as conn:
        conn.execute("""
                CREATE TABLE IF NOT EXISTS estudiantes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT NOT NULL,
                    correo TEXT NOT NULL UNIQUE,
                    activo INTEGER NOT NULL DEFAULT 1
                )
            """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS avances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                estudiante_id INTEGER NOT NULL,
                curso_id INTEGER NOT NULL,
                progreso REAL NOT NULL DEFAULT 0.0,
                completado INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (estudiante_id) REFERENCES estudiantes(id) ON DELETE CASCADE,
                UNIQUE(estudiante_id, curso_id) 
            )
        """)
    yield

app = FastAPI(
    title="Servicio de Estudiantes",
    description="Microservicio encargado de gestionar perfiles de alumnos y su avance en los cursos de la plataforma.",
    version="1.0.0",
    lifespan=lifespan,
)