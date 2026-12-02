# Plataforma de Cursos en Línea y Certificados
* **Elaborado por:**\
  Yaneli Guadalupe Díaz García  - 22140752\
  Jhoel Hernández Perrusquia    - 21140780\
  Camila Patricia Mata Gallegos - 22140820

* **Asignatura:** Arquitectura Orientada a Servicios

## Descripción y Arquitectura del Sistema
Plataforma distribuida para la gestión de cursos en línea, perfiles de estudiantes y avance académico, inscripción con validación y cobro coordinado, y emisión asíncrona de certificados y notificaciones mediante colas de mensajería. Cada microservicio mantiene aislamiento estricto de datos (*Database-per-Service*) con su propia base de datos SQLite y se comunica mediante HTTP REST síncrono para validaciones/orquestación y RabbitMQ asíncrono para procesamiento desacoplado y tolerancia a fallos.

## Diagrama de Arquitectura
![Diagrama de Arquitectura](docs/arquitectura.png)

## Catálogo de Microservicios y Puertos
<table>
  <tr>
    <td align="center">Puerto</td>
    <td align="center">Microservicio</td>
    <td align="center">Base de Datos SQLite</td>
    <td align="center">Endpoints Principales</td>
    <td align="center">Rol en RabbitMQ</td>
  </tr>

  <tr>
    <td align="center">:8001</td>
    <td align="center">Servicios de Cursos y Contenidos</td>
    <td align="center">cursos.db</td>
    <td>
      <ul>
        <li>POST /cursos</li>
        <li>GET /cursos</li>
        <li>GET /cursos/{curso_id}</li>
        <li>PATCH /cursos/{curso_id}</li>
        <li>PATCH /cursos/{curso_id}/estatus</li>
        <li>DELETE /cursos/{curso_id}</li>
      </ul>
    </td>
    <td align="center">N/A</td>
  </tr>

  <tr>
    <td align="center">:8002</td>
    <td align="center">Servicio de Estudiantes</td>
    <td align="center">estudiantes.db</td>
    <td>
      <ul>
        <li>POST /estudiantes</li>
        <li>GET /estuadiantes</li>
        <li>GET /estudiantes/{estudiante_id}</li>
        <li>PATCH /estudiantes/{estudiante_id}</li>
        <li>POST /estudiantes/{estudiante_id}/avance</li>
        <li>GET /estudiantes/{estudiante_id}/avance</li>
      </ul>
    </td>
    <td align="center">N/A</td>
  </tr>
</table>

## Requisitos Previos e Instalación
1. Entorno Python\
Se utiliza Python 3.10+ (en entorno virtual local venv). Para crear y activar el entorno en Windows (PowerShell):
```markdown
python -m venv venv
.\venv\Scripts\Activate.ps1
```

2. Instalación de dependencias
```markdown
pip install -r requirements.txt
```
3. Levantar RabbitMQ (con Docker)\
-----------------PENDIENTE-------------------
   
## Instrucciones de Ejecución
```markdown
uvicorn servicio_1_cursos.main:app --port 8001 --reload
uvicorn servicio_2_estudiantes.main:app --port 8002 --reload
uvicorn servicio_3_orquestador.main:app --port 8003 --reload
uvicorn servicio_4_pagos.main:app --port 8004 --reload
uvicorn servicio_5_worker_a.main:app --port 8005 --reload
uvicorn servicio_6_worker_b.main:app --port 8006 --reload
```

## Guía de Pruebas y Escenarios de Validación
1. Flujo Feliz (Happy Path)\
-----------------PENDIENTE-------------------

2. Transacción Compensatoria (Rollback Distribuido),\
-----------------PENDIENTE-------------------
   
3. Desacoplamiento Asíncrono\
-----------------PENDIENTE-------------------
   
4. Manejo de Fallos y Dead Letter Queue (DLQ)\
-----------------PENDIENTE-------------------

## Evidencias de Funcionamiento
-----------------PENDIENTE-------------------
