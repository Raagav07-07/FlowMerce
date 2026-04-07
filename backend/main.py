import json
import logging
from pathlib import Path
from typing import Optional

from aiokafka.errors import KafkaConnectionError
from fastapi import FastAPI, HTTPException
from core.kafka.producer import send_data, start_producer, stop_producer

app = FastAPI()
logger = logging.getLogger(__name__)
PRODUCTS_FILE = Path(__file__).resolve().parent / "data" / "product_data.json"

@app.on_event("startup")
async def startup():
    app.state.kafka_ready = False
    try:
        await start_producer()
        app.state.kafka_ready = True
    except KafkaConnectionError as exc:
        logger.warning("Kafka unavailable at startup: %s", exc)


@app.on_event("shutdown")
async def shutdown():
    await stop_producer()


def _ensure_kafka_ready() -> None:
    if not getattr(app.state, "kafka_ready", False):
        raise HTTPException(status_code=503, detail="Kafka is unavailable")

@app.get('/orders')
async def orders(product_id: Optional[int] = None, user_id: int = 101):
    _ensure_kafka_ready()
    event={"event":"order-events","user_id":user_id,"product_id":product_id}
    await send_data("order-events",event)
    return {"status":"order placed", "event": event}


@app.get('/add/cart')
async def add_to_cart(product_id: Optional[int] = None, user_id: int = 101):
    _ensure_kafka_ready()
    event={"event":"cart-events","user_id":user_id,"product_id":product_id}
    await send_data("cart-events",event)
    return {"status":"item added to cart", "event": event}

@app.get('/payments')
async def payments():
    _ensure_kafka_ready()
    event={"event":"payment-events","user_id":101}
    await send_data("payment-events",event)
    return {"status":"event sent"}

@app.get('/user_events')
async def signup():
    _ensure_kafka_ready()
    event={"event":"user-events","user_id":101}
    await send_data("user-events",event)
    return {"status":"event sent"}

@app.get('/products')
async def get_products():

    try:
        raw_data=PRODUCTS_FILE.read_text(encoding='utf-8-sig')
        if not raw_data:
            raise HTTPException(status_code=500,detail="File not found")
        products=json.loads(raw_data)
        return products
    except FileNotFoundError as ex:
        logger.error("Products file not found: %s", ex)
        raise HTTPException(status_code=500, detail="Products file not found")
    except json.JSONDecodeError as ex:
        logger.error("Invalid JSON in products file: %s", ex)
        raise HTTPException(status_code=500, detail="Invalid products data format")
    except Exception as exc:
        logger.error("Failed to read products data: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to load products data")
