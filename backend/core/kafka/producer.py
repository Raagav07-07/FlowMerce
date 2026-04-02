from aiokafka import AIOKafkaProducer
import json

producer= AIOKafkaProducer(
    bootstrap_servers='localhost:9092',
    value_serializer=lambda v:json.dumps(v).encode()
)
async def start_producer():
    await producer.start()

async def stop_producer():
    await producer.stop()
    
async def send_data(topic,data):
    await producer.send_and_wait(topic,data)