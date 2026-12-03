import json
import logging
import time
from datetime import datetime
import pika

from .database import SessionLocal
from .models import Notificacion

logger = logging.getLogger("servicio_6_consumer")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

RABBITMQ_HOST = "localhost"
EXCHANGE_PRINCIPAL = "cursos_exchange"
EXCHANGE_DLX = "dlx_exchange"

QUEUE_NOTIFICACIONES = "notificaciones_queue"
ROUTING_KEY_ENTRADA = "certificado.emitido"

QUEUE_DLQ = "notificaciones_dlq"
ROUTING_KEY_DLQ = "notificaciones.fallido"

MAX_REINTENTOS = 3


def declarar_topologia(channel):
    """Declara Exchanges, cola de notificaciones y su Dead Letter Queue (DLQ)."""
    channel.exchange_declare(exchange=EXCHANGE_PRINCIPAL, exchange_type="direct", durable=True)
    channel.exchange_declare(exchange=EXCHANGE_DLX, exchange_type="direct", durable=True)

    channel.queue_declare(queue=QUEUE_DLQ, durable=True)
    channel.queue_bind(exchange=EXCHANGE_DLX, queue=QUEUE_DLQ, routing_key=ROUTING_KEY_DLQ)

    args_cola = {
        "x-dead-letter-exchange": EXCHANGE_DLX,
        "x-dead-letter-routing-key": ROUTING_KEY_DLQ,
    }
    channel.queue_declare(queue=QUEUE_NOTIFICACIONES, durable=True, arguments=args_cola)
    channel.queue_bind(
        exchange=EXCHANGE_PRINCIPAL,
        queue=QUEUE_NOTIFICACIONES,
        routing_key=ROUTING_KEY_ENTRADA,
    )


def publicar_evento_notificacion(payload: dict):
    """Publica manualmente un evento certificado.emitido para pruebas unitarias."""
    connection = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
    channel = connection.channel()
    declarar_topologia(channel)
    channel.basic_publish(
        exchange=EXCHANGE_PRINCIPAL,
        routing_key=ROUTING_KEY_ENTRADA,
        body=json.dumps(payload),
        properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
    )
    connection.close()


def procesar_notificacion(ch, method, properties, body):
    headers = dict(properties.headers) if properties and properties.headers else {}
    intentos = headers.get("x-retry-count", 0)

    try:
        data = json.loads(body.decode("utf-8"))
        logger.info(
            f"[Servicio 6] Procesando notificación de diploma (Intento {intentos + 1}/{MAX_REINTENTOS}): Folio {data.get('folio')}"
        )

        if data.get("simular_error_correo") is True:
            raise ConnectionError("Fallo simulado al conectar con servidor SMTP de correo")

        campos_req = [
            "certificado_id",
            "folio",
            "estudiante_id",
            "estudiante_nombre",
            "estudiante_correo",
            "curso_titulo",
            "url_descarga",
        ]
        for campo in campos_req:
            if campo not in data or data[campo] is None:
                raise KeyError(f"Falta el campo obligatorio '{campo}'")

        time.sleep(0.8)

        asunto = f"¡Felicidades {data['estudiante_nombre']}! Tu diploma del curso '{data['curso_titulo']}' está listo"
        cuerpo = (
            f"Hola {data['estudiante_nombre']},\n\n"
            f"Has completado exitosamente el curso '{data['curso_titulo']}'.\n"
            f"Folio de certificado: {data['folio']}\n"
            f"Sello digital: {data.get('hash_validacion', 'N/A')}\n"
            f"Descarga tu diploma oficial en PDF aquí: {data['url_descarga']}\n"
        )

        db = SessionLocal()
        try:
            registro = Notificacion(
                certificado_id=data["certificado_id"],
                folio=data["folio"],
                estudiante_id=data["estudiante_id"],
                estudiante_nombre=data["estudiante_nombre"],
                destinatario_correo=data["estudiante_correo"],
                curso_titulo=data["curso_titulo"],
                asunto=asunto,
                cuerpo_mensaje=cuerpo,
                url_descarga=data["url_descarga"],
                estado="ENVIADO",
                fecha_envio=datetime.utcnow(),
            )
            db.add(registro)
            db.commit()
        finally:
            db.close()

        logger.info(
            f"[Servicio 6] Correo enviado a {data['estudiante_correo']} con enlace {data['url_descarga']}."
        )
        ch.basic_ack(delivery_tag=method.delivery_tag)

    except Exception as exc:
        logger.error(f"[Servicio 6] Error al enviar notificación: {exc}")
        intentos += 1

        if intentos < MAX_REINTENTOS:
            logger.warning(f"[Servicio 6] Reintentando envío ({intentos}/{MAX_REINTENTOS})...")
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
            logger.error(f"[Servicio 6] Reintentos agotados. Enviando mensaje a {QUEUE_DLQ}...")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def iniciar_consumidor():
    """Mantiene el worker de notificaciones escuchando RabbitMQ de forma resiliente."""
    while True:
        try:
            connection = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
            channel = connection.channel()
            declarar_topologia(channel)

            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue=QUEUE_NOTIFICACIONES, on_message_callback=procesar_notificacion)

            logger.info(f"[Servicio 6] Worker conectado y escuchando '{QUEUE_NOTIFICACIONES}'...")
            channel.start_consuming()
        except pika.exceptions.AMQPConnectionError:
            logger.warning("[Servicio 6] RabbitMQ no disponible. Reintentando en 5 segundos...")
            time.sleep(5)
        except Exception as e:
            logger.error(f"[Servicio 6] Error inesperado en consumidor: {e}")
            time.sleep(5)