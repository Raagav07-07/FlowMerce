import asyncio
import json
import logging
import os
import time
from typing import Any

from aiokafka import AIOKafkaConsumer
from core.utils.recommender_agent import agent
from core.events.schema import build_event
from core.kafka.producer import send_data, start_producer, stop_producer
from core.kafka.topics import AGENT_ACTIONS_TOPIC, AGENT_TASKS_TOPIC

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def _consumer() -> AIOKafkaConsumer:
    bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    group_id = os.getenv("AGENT_WORKER_GROUP_ID", "agent-worker-group")
    return AIOKafkaConsumer(
        AGENT_TASKS_TOPIC,
        bootstrap_servers=bootstrap_servers,
        group_id=group_id,
        auto_offset_reset="latest",
        enable_auto_commit=True,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
    )


def _extract_action_text(action_result: Any) -> str:
    if isinstance(action_result, dict) and "messages" in action_result:
        messages = action_result.get("messages") or []
        if messages:
            last_message = messages[-1]
            content = getattr(last_message, "content", None)
            if content is not None:
                return str(content)
            return str(last_message)
    content = getattr(action_result, "content", None)
    if content is not None:
        return str(content)
    return str(action_result)


def _build_action(task_event: dict[str, Any]) -> dict[str, Any]:
    payload = task_event.get("payload") or {}
    user_id = int(task_event.get("user_id", payload.get("user_id", 0)))
    context = payload.get("context", {})
    print(payload)
    prompt_text = json.dumps(
        {
            "task_type": payload.get("task_type", "unknown"),
            "reason": payload.get("reason", "none"),
            "priority": payload.get("priority", "normal"),
            "context": {
                "cart_value": context.get("cart_value", 0),
                "cart_items": context.get("cart_items", 0),
                "recent_actions": context.get("recent_actions", []),
                "items_in_cart": context.get("items_in_cart", []),
            },
            "user_id": user_id,
        },
        ensure_ascii=True,
    )
    start_time = time.perf_counter()
    action_result = agent.invoke({"messages": [("user", f"Context payload:\n{prompt_text}")]})
    action = _extract_action_text(action_result)
    duration_ms = (time.perf_counter() - start_time) * 1000
    logger.info(
        "Recommender agent completed user_id=%s task_type=%s duration_ms=%.2f output_chars=%s",
        user_id,
        payload.get("task_type", "unknown"),
        duration_ms,
        len(action),
    )
    print(action)
    return {
        "action": action,
        "task_type": payload.get("task_type", "unknown"),
        "reason": payload.get("reason", "none"),
        "priority": payload.get("priority", "normal"),
        "context": context,
        "user_id": user_id,
    }


async def main() -> None:
    consumer = _consumer()
    processed_task_ids: set[str] = set()

    await start_producer()
    await consumer.start()
    logger.info("Agent worker started")

    try:
        async for msg in consumer:
            task_event = msg.value
            task_id = str(task_event.get("event_id", ""))
            if task_id and task_id in processed_task_ids:
                continue

            action_payload = _build_action(task_event)
            action_event = build_event(
                event_type="agent.action.created",
                user_id=action_payload["user_id"],
                payload=action_payload,
                trace_id=task_event.get("trace_id"),
            )
            await send_data(AGENT_ACTIONS_TOPIC, action_event)

            if task_id:
                processed_task_ids.add(task_id)
                if len(processed_task_ids) > 20000:
                    processed_task_ids.clear()

            logger.info("Action emitted for user_id=%s", action_payload["user_id"])
    finally:
        await consumer.stop()
        await stop_producer()


if __name__ == "__main__":
    asyncio.run(main())
