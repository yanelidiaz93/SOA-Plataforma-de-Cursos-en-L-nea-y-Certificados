import json
import logging
import os
from datetime import datetime, timezone
import pika

logger = logging.getLogger("orquestador.rabbitmq")

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
RABBITMQ_PASS = os.getenv("RABBITMQ_PASS", "guest")

EXCHANGE_PRINCIPAL = "cursos_exchange"
EXCHANGE_DLX = "dlx_exchange"
QUEUE_CERTIFICADOS = "certificados_queue"
QUEUE_DLQ = "certificados_dlq"
ROUTING_KEY_DLQ = "certificados.fallido"


def publicar_evento(routing_key: str, payload: dict) -> bool:
    """
    Publica un evento JSON en RabbitMQ bajo el exchange topic 'cursos_eventos'.
    Retorna True si se publicó correctamente, False si RabbitMQ no está disponible.
    """
    try:
        credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASS)
        parameters = pika.ConnectionParameters(
            host=RABBITMQ_HOST,
            port=RABBITMQ_PORT,
            credentials=credentials,
            blocked_connection_timeout=3,
            socket_timeout=3,
        )
        connection = pika.BlockingConnection(parameters)
        channel = connection.channel()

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
            routing_key="curso.completado",
        )

        channel.basic_publish(
            exchange=EXCHANGE_PRINCIPAL,
            routing_key=routing_key,
            body=json.dumps(payload, ensure_ascii=False),
            properties=pika.BasicProperties(
                delivery_mode=2,
                content_type="application/json",
            ),
        )
        connection.close()
        logger.info("Evento '%s' publicado en '%s': %s", routing_key, EXCHANGE_PRINCIPAL, payload)
        return True
    except Exception as exc:
        logger.warning("No se pudo publicar evento '%s' en RabbitMQ: %s", routing_key, exc)
        return False