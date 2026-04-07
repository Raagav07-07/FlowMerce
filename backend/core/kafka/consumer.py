import asyncio
from aiokafka import AIOKafkaConsumer

async def consume_topic(topic, group_id):
    consumer = AIOKafkaConsumer(
        topic,
        bootstrap_servers='localhost:9092',
        group_id=group_id,
        auto_offset_reset="earliest"
    )

    await consumer.start()
    try:
        async for msg in consumer:
            print(f"[{topic}] consumed:", msg.value)
    finally:
        await consumer.stop()


async def main():
    await asyncio.gather(
        consume_topic("order-events", "order-group"),
        consume_topic("user-events", "user-group"),
        consume_topic("payment-events", "payment-group"),
        consume_topic("cart-events", "cart-group")
    )

asyncio.run(main())