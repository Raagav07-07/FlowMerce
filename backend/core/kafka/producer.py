import json
import os
from typing import Optional

from aiokafka import AIOKafkaProducer

producer: Optional[AIOKafkaProducer] = None


def _build_producer() -> AIOKafkaProducer:
    bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    return AIOKafkaProducer(
        bootstrap_servers=bootstrap_servers,
        value_serializer=lambda v: json.dumps(v).encode(),
    )


async def start_producer() -> None:
    global producer
    if producer is not None:
        return

    kafka_producer = _build_producer()
    try:
        await kafka_producer.start()
        producer = kafka_producer
    except Exception:
        # Prevent leaked producer resources if startup fails before assignment.
        await kafka_producer.stop()
        raise


async def stop_producer() -> None:
    global producer
    if producer is None:
        return

    await producer.stop()
    producer = None


async def send_data(topic: str, data: dict) -> None:
    if producer is None:
        raise RuntimeError("Kafka producer is not started")

    await producer.send_and_wait(topic, data)