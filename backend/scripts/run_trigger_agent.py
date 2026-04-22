import asyncio
import json
import logging
import os
from typing import Any

from aiokafka import AIOKafkaConsumer

from core.agents.trigger_engine import TriggerEngine
from core.events.schema import build_event
from core.kafka.producer import send_data, start_producer, stop_producer
from core.kafka.topics import AGENT_TASKS_TOPIC, CART_EVENTS_TOPIC, ORDER_EVENTS_TOPIC, USER_EVENTS_TOPIC

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def _consumer() -> AIOKafkaConsumer:
    bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    group_id = os.getenv("TRIGGER_GROUP_ID", "trigger-agent-group")
    return AIOKafkaConsumer(
        CART_EVENTS_TOPIC,
        ORDER_EVENTS_TOPIC,
        USER_EVENTS_TOPIC,
        bootstrap_servers=bootstrap_servers,
        group_id=group_id,
        auto_offset_reset="latest",
        enable_auto_commit=True,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
    )


def _normalize_event(raw: dict[str, Any]) -> dict[str, Any]:
    if "event_type" in raw and "payload" in raw:
        return raw

    event_name = str(raw.get("event", "unknown"))
    user_id = int(raw.get("user_id", 0))
    payload = dict(raw)
    payload.pop("event", None)
    return {
        "event_type": event_name,
        "user_id": user_id,
        "payload": payload,
    }


async def main() -> None:
    engine = TriggerEngine()
    consumer = _consumer()

    await start_producer()
    await consumer.start()
    logger.info("Trigger engine consumer started")

    try:
        async for msg in consumer:
            event = _normalize_event(msg.value)
            task_payload = engine.process_event(event)
            if task_payload is None:
                continue

            task_event = build_event(
                event_type="agent.task.created",
                user_id=task_payload["user_id"],
                payload=task_payload,
            )
            await send_data(AGENT_TASKS_TOPIC, task_event)
            logger.info("Agent task created for user_id=%s", task_payload["user_id"])
    finally:
        await consumer.stop()
        await stop_producer()


if __name__ == "__main__":
    asyncio.run(main())
