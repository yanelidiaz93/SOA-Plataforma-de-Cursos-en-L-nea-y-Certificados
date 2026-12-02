import hashlib
import json
import logging
import time
import uuid
from datetime import datetime
from pathlib import Path
import pika
from fpdf import FPDF

from .database import SessionLocal
from .models import Certificado

logger = logging.getLogger("servicio_5_consumer")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

BASE_DIR = Path(__file__).resolve().parent
DIPLOMAS_DIR = BASE_DIR / "diplomas_generados"
DIPLOMAS_DIR.mkdir(exist_ok=True)

RABBITMQ_HOST = "localhost"
EXCHANGE_PRINCIPAL = "cursos_exchange"
EXCHANGE_DLX = "dlx_exchange"

QUEUE_CERTIFICADOS = "certificados_queue"
ROUTING_KEY_ENTRADA = "curso.completado"

QUEUE_DLQ = "certificados_dlq"
ROUTING_KEY_DLQ = "certificados.fallido"

ROUTING_KEY_SALIDA = "certificado.emitido"
MAX_REINTENTOS = 3


def generar_diploma_pdf(
    folio: str,
    estudiante_nombre: str,
    curso_titulo: str,
    instructor: str,
    fecha_emision: datetime,
) -> tuple[str, str]:
    """Genera el archivo PDF del diploma y devuelve (ruta_completa, hash_validacion)."""
    ruta_completa = DIPLOMAS_DIR / f"{folio}.pdf"
    cadena_firma = f"{folio}|{estudiante_nombre}|{curso_titulo}|{fecha_emision.isoformat()}"
    hash_validacion = hashlib.sha256(cadena_firma.encode("utf-8")).hexdigest()[:24].upper()

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()

    pdf.set_draw_color(25, 55, 109)
    pdf.set_line_width(2)
    pdf.rect(10, 10, 277, 190)
    pdf.set_line_width(0.5)
    pdf.rect(14, 14, 269, 182)

    pdf.set_font("Helvetica", "B", 26)
    pdf.set_text_color(25, 55, 109)
    pdf.ln(22)
    pdf.cell(0, 15, "CERTIFICADO DE FINALIZACION", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 13)
    pdf.set_text_color(80, 80, 80)
    pdf.ln(6)
    pdf.cell(0, 10, "Se otorga el presente reconocimiento a:", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 24)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)
    pdf.cell(0, 14, estudiante_nombre.upper(), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 13)
    pdf.set_text_color(80, 80, 80)
    pdf.ln(6)
    pdf.cell(0, 10, "Por haber completado satisfactoriamente el curso:", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(25, 55, 109)
    pdf.ln(2)
    pdf.cell(0, 12, f'"{curso_titulo}"', align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(22)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(40, 40, 40)
    pdf.cell(0, 8, f"Instructor: {instructor}", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(100, 100, 100)
    pdf.ln(6)
    pdf.cell(
        0,
        6,
        f"Folio: {folio}   |   Fecha: {fecha_emision.strftime('%Y-%m-%d %H:%M UTC')}   |   Sello: {hash_validacion}",
        align="C",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.output(str(ruta_completa))
    return str(ruta_completa), hash_validacion


def declarar_topologia(channel):
    """Configura Exchanges, cola principal y Dead Letter Queue (DLQ)."""
    channel.exchange_declare(exchange=EXCHANGE_PRINCIPAL, exchange_type="direct", durable=True)
    channel.exchange_declare(exchange=EXCHANGE_DLX, exchange_type="direct", durable=True)

    channel.queue_declare(queue=QUEUE_DLQ, durable=True)
    channel.queue_bind(exchange=EXCHANGE_DLX, queue=QUEUE_DLQ, routing_key=ROUTING_KEY_DLQ)

    args_cola = {
        "x-dead-letter-exchange": EXCHANGE_DLX,
        "x-dead-letter-routing-key": ROUTING_KEY_DLQ,
    }
    channel.queue_declare(queue=QUEUE_CERTIFICADOS, durable=True, arguments=args_cola)
    channel.queue_bind(
        exchange=EXCHANGE_PRINCIPAL,
        queue=QUEUE_CERTIFICADOS,
        routing_key=ROUTING_KEY_ENTRADA,
    )


def publicar_evento(routing_key: str, payload: dict):
    """Publica un mensaje JSON persistente en el exchange principal."""
    connection = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
    channel = connection.channel()
    declarar_topologia(channel)
    channel.basic_publish(
        exchange=EXCHANGE_PRINCIPAL,
        routing_key=routing_key,
        body=json.dumps(payload),
        properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
    )
    connection.close()


def procesar_mensaje(ch, method, properties, body):
    headers = dict(properties.headers) if properties and properties.headers else {}
    intentos = headers.get("x-retry-count", 0)

    try:
        data = json.loads(body.decode("utf-8"))
        logger.info(f"[Servicio 5] Procesando curso.completado (Intento {intentos + 1}/{MAX_REINTENTOS}): {data}")

        if data.get("simular_error") is True:
            raise ValueError("Error simulado en el renderizado del diploma PDF")

        campos_req = [
            "inscripcion_id",
            "estudiante_id",
            "estudiante_nombre",
            "estudiante_correo",
            "curso_id",
            "curso_titulo",
            "instructor",
        ]
        for campo in campos_req:
            if campo not in data or data[campo] is None:
                raise KeyError(f"Falta el campo obligatorio '{campo}'")

        time.sleep(1.5)

        fecha_emision = datetime.utcnow()
        folio = f"CERT-{fecha_emision.year}-{uuid.uuid4().hex[:6].upper()}"

        ruta_pdf, hash_validacion = generar_diploma_pdf(
            folio=folio,
            estudiante_nombre=data["estudiante_nombre"],
            curso_titulo=data["curso_titulo"],
            instructor=data["instructor"],
            fecha_emision=fecha_emision,
        )

        db = SessionLocal()
        try:
            nuevo_certificado = Certificado(
                folio=folio,
                inscripcion_id=data["inscripcion_id"],
                estudiante_id=data["estudiante_id"],
                estudiante_nombre=data["estudiante_nombre"],
                estudiante_correo=data["estudiante_correo"],
                curso_id=data["curso_id"],
                curso_titulo=data["curso_titulo"],
                instructor=data["instructor"],
                ruta_pdf=ruta_pdf,
                hash_validacion=hash_validacion,
                fecha_emision=fecha_emision,
            )
            db.add(nuevo_certificado)
            db.commit()
            db.refresh(nuevo_certificado)
        finally:
            db.close()

        logger.info(f"[Servicio 5] Certificado {folio} emitido y guardado en SQLite.")

        evento_salida = {
            "certificado_id": nuevo_certificado.id,
            "folio": folio,
            "estudiante_id": data["estudiante_id"],
            "estudiante_nombre": data["estudiante_nombre"],
            "estudiante_correo": data["estudiante_correo"],
            "curso_titulo": data["curso_titulo"],
            "url_descarga": f"http://localhost:8005/certificados/{folio}/descargar",
            "hash_validacion": hash_validacion,
            "simular_error_correo": data.get("simular_error_correo", False),
        }
        ch.basic_publish(
            exchange=EXCHANGE_PRINCIPAL,
            routing_key=ROUTING_KEY_SALIDA,
            body=json.dumps(evento_salida),
            properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
        )
        logger.info(f"[Servicio 5] Evento '{ROUTING_KEY_SALIDA}' publicado hacia Servicio 6.")
        ch.basic_ack(delivery_tag=method.delivery_tag)

    except Exception as exc:
        logger.error(f"[Servicio 5] Error procesando mensaje: {exc}")
        intentos += 1

        if intentos < MAX_REINTENTOS:
            logger.warning(f"[Servicio 5] Reintentando mensaje ({intentos}/{MAX_REINTENTOS})...")
            headers["x-retry-count"] = intentos
            ch.basic_publish(
                exchange=EXCHANGE_PRINCIPAL,
                routing_key=ROUTING_KEY_ENTRADA,
                body=body,
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    content_type="application/json",
                    headers=headers,
                ),
            )
            ch.basic_ack(delivery_tag=method.delivery_tag)
        else:
            logger.error(f"[Servicio 5] Reintentos agotados. Enviando mensaje a {QUEUE_DLQ}...")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def iniciar_consumidor():
    """Bucle resiliente que mantiene el worker escuchando RabbitMQ en segundo plano."""
    while True:
        try:
            connection = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
            channel = connection.channel()
            declarar_topologia(channel)

            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue=QUEUE_CERTIFICADOS, on_message_callback=procesar_mensaje)

            logger.info(f"[Servicio 5] Worker conectado y escuchando '{QUEUE_CERTIFICADOS}'...")
            channel.start_consuming()
        except pika.exceptions.AMQPConnectionError:
            logger.warning("[Servicio 5] RabbitMQ no disponible. Reintentando conexión en 5 segundos...")
            time.sleep(5)
        except Exception as e:
            logger.error(f"[Servicio 5] Error inesperado en consumidor: {e}")
            time.sleep(5)