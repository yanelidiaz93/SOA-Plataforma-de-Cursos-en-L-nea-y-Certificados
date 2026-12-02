import json
import logging
import time
import uuid
from datetime import datetime
import pika

from .database import SessionLocal
from .models import Certificado
from .pdf_generator import generar_diploma_pdf

logger = logging.getLogger("servicio_5_consumer")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

RABBITMQ_HOST = "localhost"
EXCHANGE_PRINCIPAL = "cursos_exchange"
EXCHANGE_DLX = "dlx_exchange"

QUEUE_CERTIFICADOS = "certificados_queue"
ROUTING_KEY_ENTRADA = "curso.completado"

QUEUE_DLQ = "certificados_dlq"
ROUTING_KEY_DLQ = "certificados.fallido"

ROUTING_KEY_SALIDA = "certificado.emitido"
MAX_REINTENTOS = 3


def declarar_topologia(channel):
    """Configura Exchanges, Colas principales y Dead Letter Queue (DLQ)."""
    channel.exchange_declare(exchange=EXCHANGE_PRINCIPAL, exchange_type="direct", durable=True)
    channel.exchange_declare(exchange=EXCHANGE_DLX, exchange_type="direct", durable=True)

    # Cola de cartas muertas (DLQ)
    channel.queue_declare(queue=QUEUE_DLQ, durable=True)
    channel.queue_bind(exchange=EXCHANGE_DLX, queue=QUEUE_DLQ, routing_key=ROUTING_KEY_DLQ)

    # Cola principal enlazada a la DLX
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
    """Publica un mensaje JSON en el exchange principal."""
    connection = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
    channel = connection.channel()
    declarar_topologia(channel)
    channel.basic_publish(
        exchange=EXCHANGE_PRINCIPAL,
        routing_key=routing_key,
        body=json.dumps(payload),
        properties=pika.BasicProperties(
            delivery_mode=2,  # Mensaje persistente
            content_type="application/json",
        ),
    )
    connection.close()


def procesar_mensaje(ch, method, properties, body):
    headers = dict(properties.headers) if properties and properties.headers else {}
    intentos = headers.get("x-retry-count", 0)

    try:
        data = json.loads(body.decode("utf-8"))
        logger.info(f"[Servicio 5] Procesando evento curso.completado (Intento {intentos + 1}/{MAX_REINTENTOS}): {data}")

        # Simulación controlada para probar Tolerancia a Fallos y DLQ en vivo
        if data.get("simular_error") is True:
            raise ValueError("Error simulado en el renderizado del diploma PDF")

        # Validación mínima de campos obligatorios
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
                raise KeyError(f"Falta el campo obligatorio '{campo}' en el payload")

        # Simula carga pesada de renderizado (1.5s) para evidenciar asincronía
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

        # Guardar en certificados.db (Database-per-Service)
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

        # Encadenar evento hacia Servicio 6 (:8006)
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
            # basic_nack con requeue=False dispara la ruta hacia x-dead-letter-exchange (DLQ)
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def iniciar_consumidor():
    """Bucle resiliente que mantiene el worker escuchando RabbitMQ en segundo plano."""
    while True:
        try:
            connection = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
            channel = connection.channel()
            declarar_topologia(channel)

            # Patrón Competing Consumers / Fair Dispatch (1 mensaje pesado a la vez por worker)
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