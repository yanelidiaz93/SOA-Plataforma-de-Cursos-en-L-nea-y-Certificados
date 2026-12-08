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
        <li>GET /estudiantes</li>
        <li>GET /estudiantes/{estudiante_id}</li>
        <li>PATCH /estudiantes/{estudiante_id}</li>
        <li>POST /estudiantes/{estudiante_id}/avance</li>
        <li>GET /estudiantes/{estudiante_id}/avance</li>
      </ul>
    </td>
    <td align="center">N/A</td>
  </tr>

  <tr>
      <td align="center">:8003</td>
      <td align="center">Servicio de Inscripciones (Orquestador)</td>
      <td align="center">inscripciones.db</td>
      <td>
        <ul>
          <li>POST /inscripciones</li>
          <li>POST /inscripciones/{inscripcion_id}/completar</li>
          <li>GET /inscripciones</li>
          <li>GET /inscripciones/estudiante/{estudiante_id}</li>
          <li>GET /inscripciones/{inscripcion_id}</li>
        </ul>
      </td>
      <td align="center">Productor<br>(<code>inscripcion.confirmada</code>, <code>curso.completado</code>)</td>
  </tr>

  <tr>
      <td align="center">:8004</td>
      <td align="center">Servicio de Pasarela de Pagos</td>
      <td align="center">pagos.db</td>
      <td>
        <ul>
          <li>POST /pagos</li>
          <li>GET /pagos</li>
          <li>GET /pagos/{pago_id}</li>
        </ul>
      </td>
      <td align="center">N/A</td>
  </tr>

  <tr>
      <td align="center">:8005</td>
      <td align="center">Servicio de Emisión de Certificados</td>
      <td align="center">certificados.db</td>
      <td>
        <ul>
          <li>GET /certificados</li>
          <li>GET /certificados/{folio}</li>
          <li>GET /certificados/{folio}/descargar</li>
          <li>POST /certificados/publicar-prueba</li>
        </ul>
      </td>
      <td align="center">Consumidor (<code>certificados_queue</code>)<br>Productor (<code>certificado.emitido</code>)</td>
    </tr>

   <tr>
      <td align="center">:8006</td>
      <td align="center">Servicio de Notificaciones y Diplomas</td>
      <td align="center">notificaciones.db</td>
      <td>
        <ul>
          <li>GET /notificaciones</li>
          <li>GET /notificaciones/estudiante/{estudiante_id}</li>
          <li>POST /notificaciones/publicar-prueba</li>
        </ul>
      </td>
      <td align="center">Consumidor<br>(<code>notificaciones_queue</code>)</td>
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
3. Levantar RabbitMQ
- **Opcion A** - Instalación nativa en Windows (Erlang/OTP 27 + RabbitMQ 4.x):
El servicio RabbitMQ se ejecuta en segundo plano automáticamente en los puertos 5672 (AMQP) y 15672 (Management UI). Para iniciarlo manualmente desde PowerShell (Administrador):
```markdown
Start-Service RabbitMQ
```
- **Opcion B** - Contenedor Docker:
```markdown
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management
```
- Acceso al panel web: http://localhost:15672 (Usuario: guest / Contraseña: guest).
   
## Instrucciones de Ejecución
```markdown
uvicorn servicio_1_catalogo.main:app --port 8001 --reload
uvicorn servicio_2_usuarios.main:app --port 8002 --reload
uvicorn servicio_3_orquestador.main:app --port 8003 --reload
uvicorn servicio_4_pagos.main:app --port 8004 --reload
uvicorn servicio_5_worker_a.main:app --port 8005 --reload
uvicorn servicio_6_worker_b.main:app --port 8006 --reload
```

## Guía de Pruebas y Escenarios de Validación
Asegurarse de tener RabbitMQ activo (`http://localhost:15672`) y los microservicios levantados en sus puertos correspondientes (`:8001` Cursos, `:8002` Estudiantes, `:8003` Orquestador, `:8004` Pagos y `:8005` Certificados) antes de ejecutar las pruebas[cite: 1, 2, 3, 4, 5, 7].

### 1. Flujo Feliz (*Happy Path*)
  a. **Registrar un curso** en `:8001` (`POST /cursos`):
  ```json
   {
     "titulo": "Arquitectura SOA con FastAPI",
     "descripcion": "Diseño de microservicios REST y mensajería con RabbitMQ",
     "instructor": "Ing. Santiago Torres",
     "precio": 499.0
   }
  ```
  b. **Registrar un estudiante** en `:8002` (`POST /estudiantes`):
  ```json
   {
      "nombre": "Valeria Mendoza",
      "correo": "valeria.mendoza@gmail.com"
    }
  ```
  c. **Orquestar la inscripción** en `:8003` (`POST /inscripciones`):
  ```json
    {
      "estudiante_id": 1,
      "curso_id": 1,
      "metodo_pago": "tarjeta",
      "simular_fallo_pago": false
    }
  ```
  d. **Completar el curso** en `:8003` (`POST /inscripciones/{inscripcion_id}/completar`):
  ```json
    {
      "simular_error_certificado": false,
      "simular_error_correo": false
    }
  ```
  e. **Resultado esperado:** El pago se aprueba en `:8004`, el curso permanece disponible (activo: true) en :8001, el avance queda en **0.0** al inscribir y en **100.0** (completado: `true`) al completar en `:8002`, la inscripción pasa a COMPLETADA en :8003, se publica el evento curso.completado en **RabbitMQ** y `:8005` genera el diploma PDF y lo expone en GET /certificados.
  
### 2. Transacción Compensatoria (Rollback Distribuido)
  a. Con un curso activo en `:8001` y un estudiante activo en `:8002`, envía una petición a `:8003` (**POST /inscripciones**) simulando rechazo en el pago:
 ```json
    {
      "estudiante_id": 1,
      "curso_id": 1,
      "metodo_pago": "tarjeta_rechazada",
      "simular_fallo_pago": true
    }
  ```
  b. **Resultado esperado:** El servicio `:8004` rechaza el cobro (`HTTP 402`), el orquestador `:8003` aplica la compensación restaurando el curso a activo: true en `:8001`, registra la inscripción como **CANCELADA_PAGO_FALLIDO** y devuelve `HTTP 402`. Verifica con `GET /cursos/{curso_id}` en `:8001` que el curso volvió a quedar disponible.
   
### 3. Desacoplamiento Asíncrono
a. **Detener temporalmente el consumidor de certificados** (`:8005`) presionando `Ctrl + C` en su terminal correspondiente (manteniendo activos `:8001`, `:8002`, `:8003`, `:8004`, `:8006` y RabbitMQ).

b. Con una inscripción confirmada previamente en `:8003`, ejecutar **Completar el curso** en `:8003` (`POST /inscripciones/{inscripcion_id}/completar`):
  ```json
    {
      "simular_error_certificado": false,
      "simular_error_correo": false
    }
  ```
  c. **Resultado esperado (Fase 1 - Encolado):** El orquestador `:8003` responde inmediatamente `HTTP 200 OK` sin bloquearse ni lanzar error a pesar de que `:8005` está apagado. En el panel web de RabbitMQ (`http://localhost:15672` > pestaña **Queues**) se observa `1` mensaje retenido en `certificados_queue` con estado `Ready`.
  
  d. **Reactivar el consumidor de certificados** en `:8005`:
  ```powershell
  python -m uvicorn servicio_5_worker_a.main:app --port 8005 --reload
  ```
  e. **Resultado esperado (Fase 2 - Procesamiento Diferido):** Al conectarse, `:8005` consume automáticamente el mensaje pendiente de `certificados_queue`, genera el diploma PDF en `GET /certificados` y publica `certificado.emitido`, disparando a su vez el registro de notificación en `:8006` (`GET /notificaciones`).
   
### 4. Manejo de Fallos y Dead Letter Queue (DLQ)
a. Con todos los microservicios activos y una inscripción confirmada en `:8003`, ejecutar **Completar el curso** en `:8003` (`POST /inscripciones/{inscripcion_id}/completar`) forzando un fallo controlado en el procesamiento del certificado:
  ```json
    {
      "simular_error_certificado": true,
      "simular_error_correo": false
    }
  ```
  *(Nota: Para validar la DLQ del servicio de notificaciones `:8006`, repetir el paso enviando `"simular_error_certificado": false` y `"simular_error_correo": true`).*
  
  b. **Resultado esperado:** El consumidor `:8005` captura la excepción simulada y reintenta procesar el evento hasta **3 veces** incrementando la cabecera `x-retry-count`. Al agotar los reintentos, ejecuta `basic_nack(..., requeue=False)` sin detener el microservicio, y RabbitMQ enruta el mensaje a través de `dlx_exchange` hacia `certificados_dlq` (o `notificaciones_dlq`), donde puede inspeccionarse en `http://localhost:15672` bajo la pestaña **Queues**.

## Evidencias de Funcionamiento

### 1. Flujo Feliz (Happy Path)
**Curso creado (`:8001`):**

![Creación de curso exitoso](docs/Flujo%20feliz/Captura%20de%20pantalla%202026-12-08%20142213.png)

**Alumno creado (`:8002`):**  

![Creación de alumnos exitoso](docs/Flujo%20feliz/Captura%20de%20pantalla%202026-12-08%20142336.png)

**Inscripción orquestada y pago aprobado (`:8003` y `:8004`):**

![Inscripción exitosa](docs/Flujo%20feliz/Captura%20de%20pantalla%202026-12-08%20150052.png)

**Inscripción completada (`:8003` y `:8002`):**

![](docs/Flujo%20feliz/Captura%20de%20pantalla%202026-12-08%20150243.png)

![](docs/Flujo%20feliz/Captura%20de%20pantalla%202026-12-08%20150346.png)

**Generación y descarga del diploma PDF (`:8005`):**

![Generación de certificado exitoso](docs/Flujo%20feliz/Captura%20de%20pantalla%202026-12-08%20150515.png)

![](docs/Flujo%20feliz/Captura%20de%20pantalla%202026-12-08%20150601.png)

![Certificado generado](/docs/Flujo%20feliz/Captura%20de%20pantalla%202026-12-08%20155113.png)

**Notificación registrada en Worker B (`:8006`):**

![Notificación generada](docs/Flujo%20feliz/Captura%20de%20pantalla%202026-12-08%20150731.png)

![](/docs/Flujo%20feliz/Captura%20de%20pantalla%202026-12-08%20150750.png)

### 2. Transacción Compensatoria (Rollback Distribuido)

**Verificación de activación del curso en `:8001` (`activo: true`):**

![Curso en modo activo](/docs/Transacción%20Compensatoria/Captura%20de%20pantalla%202026-12-08%20151106.png)

**Rechazo de pago (`HTTP 402`) y liberación automática del curso en `:8001` (`activo: true`):**

![Pago rechazado](/docs/Transacción%20Compensatoria/Captura%20de%20pantalla%202026-12-08%20151209.png)

![Curso liberado](/docs/Transacción%20Compensatoria/Captura%20de%20pantalla%202026-12-08%20151245.png)

**Historial de pagos `:8003` (`id: 2 pago rechazado`):**

![Comprobación de pago rechazado](/docs/Transacción%20Compensatoria/Captura%20de%20pantalla%202026-12-08%20151341.png)

### 3. Desacoplamiento Asíncrono

**Creación de inscripción en `:8003`:**

![Inscripción creada](/docs/Desacoplamiento%20Asíncrono/Captura%20de%20pantalla%202026-12-08%20151727.png)

**Completar inscripción en `8003` con el consumidor `:8005` detenido:**

![Inscripción completada](/docs/Desacoplamiento%20Asíncrono/Captura%20de%20pantalla%202026-12-08%20151912.png)

**Mensaje encolado en `certificados_queue` con el consumidor `:8005` detenido:**

![Mensaje encolado](/docs/Desacoplamiento%20Asíncrono/Captura%20de%20pantalla%202026-12-08%20151951.png)

![](/docs/Desacoplamiento%20Asíncrono/Captura%20de%20pantalla%202026-12-08%20152002.png)

![Mensaje ready, 0 consumers](/docs/Desacoplamiento%20Asíncrono/Captura%20de%20pantalla%202026-12-08%20152028.png)

**Mensaje consumido en `:8005` en `certificados_queue`al reactivar el servicio de certificados:**

![0 Mensajes ready, 1 cosumer](/docs/Desacoplamiento%20Asíncrono/Captura%20de%20pantalla%202026-12-08%20152111.png)

![Servicio de certificaciones](/docs/Desacoplamiento%20Asíncrono/Captura%20de%20pantalla%202026-12-08%20152154.png)

![Servicio de notificaciones](/docs/Desacoplamiento%20Asíncrono/Captura%20de%20pantalla%202026-12-08%20152227.png)

### 4. Manejo de Fallos y Dead Letter Queues (DLQ)

**Creación de inscripción en `:8003`:**

![Inscripción creada](/docs/Tolerancia%20a%20Fallos/Captura%20de%20pantalla%202026-12-08%20152645.png)

**Completar inscripción en `8003` con simulación de error de certificaciones:**

![Inscripción completada](/docs/Tolerancia%20a%20Fallos/Captura%20de%20pantalla%202026-12-08%20152756.png)

**Intentos de envío de mensajes en terminal del servicio `8005` hasta enviar un DLQ:**

![Mensajes en terminal 8005](/docs/Tolerancia%20a%20Fallos/Captura%20de%20pantalla%202026-12-08%20152812.png)

**Mensajes enrutados en `certificados_dlq`**

![](/docs/Tolerancia%20a%20Fallos/Captura%20de%20pantalla%202026-12-08%20152853.png)

**Creación de otra inscripción en `:8003`:**

![Inscripción creada](/docs/Tolerancia%20a%20Fallos/Captura%20de%20pantalla%202026-12-08%20153016.png)

**Completar inscripción en `8003` con simulación de error de notificaciones:**

![Inscripción completada](/docs/Tolerancia%20a%20Fallos/Captura%20de%20pantalla%202026-12-08%20153116.png)

**Intentos de envío de mensajes en terminal del servicio `8006` hasta enviar un DLQ:**

![Mensajes en terminal](/docs/Tolerancia%20a%20Fallos/Captura%20de%20pantalla%202026-12-08%20153155.png)

![](/docs/Tolerancia%20a%20Fallos/Captura%20de%20pantalla%202026-12-08%20153220.png)

**Mensajes enrutados en `notificaciones_dlq`**

![](/docs/Tolerancia%20a%20Fallos/Captura%20de%20pantalla%202026-12-08%20153258.png)
**Mensajes enrutados a `certificados_dlq` y `notificaciones_dlq` tras 3 reintentos:**
![Mensajes en RabbitMQ](/docs/Tolerancia%20a%20Fallos/Captura%20de%20pantalla%202026-12-08%20153313.png)
