import asyncio
import json
import logging
import os
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional
from aiokafka import AIOKafkaConsumer
from pydantic import BaseModel, Field
from aiokafka.errors import KafkaConnectionError
from fastapi import FastAPI, HTTPException
from core.events.schema import build_event
from core.kafka.producer import send_data, start_producer, stop_producer
from core.kafka.topics import (
    AGENT_ACTIONS_TOPIC,
    CART_EVENTS_TOPIC,
    ORDER_EVENTS_TOPIC,
    PAYMENT_EVENTS_TOPIC,
    USER_EVENTS_TOPIC,
)

app = FastAPI()
logger = logging.getLogger(__name__)
PRODUCTS_FILE = Path(__file__).resolve().parent / "data" / "product_data.json"

carts:dict[int,dict[int,int]]={} # user_id -> {product_id: quantity}
class AddCartItemRequest(BaseModel):
    user_id:int=Field(default=101,ge=1)
    product_id:int=Field(default=None,ge=1)
    quantity:int=Field(default=1,ge=1)

class UpdateCartItemRequest(BaseModel):
    user_id:int=Field(default=101,ge=1)
    quantity:int=Field(ge=0)



@app.on_event("startup")
async def startup():
    app.state.kafka_ready = False
    app.state.recommendations = {}
    app.state.recommendations_consumer = None
    app.state.recommendations_task = None
    try:
        await start_producer()
        app.state.kafka_ready = True
    except KafkaConnectionError as exc:
        logger.warning("Kafka unavailable at startup: %s", exc)

    app.state.recommendations_task = asyncio.create_task(_consume_recommendations())


@app.on_event("shutdown")
async def shutdown():
    await stop_producer()
    consumer = getattr(app.state, "recommendations_consumer", None)
    if consumer is not None:
        await consumer.stop()
    task = getattr(app.state, "recommendations_task", None)
    if task is not None:
        task.cancel()
async def _load_products() -> list[dict]:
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

async def find_product(product_id:int)->dict:
    products=await _load_products()
    for product in products:
        if product.get("id")==product_id:
            return product
    raise HTTPException(status_code=404,detail="Product not found")

async def _build_cart_response(user_id:int)->dict:
    cart=carts.get(user_id,{})
    products=await _load_products()
    product_map={p['id']:p for p in products if 'id' in p}
    items=[]
    subtotal=0.0
    for pid,qty in cart.items():
        product=product_map.get(pid)
        if product:
            item_total=product.get("price",0)*qty
            items.append({
                "product_id": pid,
                "quantity": qty,
                "line_total": item_total,
                "product": product
            })
            subtotal+=item_total
    total_items=sum(item["quantity"] for item in items)
    return {
        "user_id": user_id,
        "items": items,
        "subtotal": subtotal,
        "item_count": len(items),
        "total_items": total_items} 

@app.post('/api/cart/items')
@app.post('/cart/items')
async def add_cart_item(request:AddCartItemRequest):
    await _ensure_kafka_ready()
    user_cart=carts.setdefault(request.user_id,{})
    product=await find_product(request.product_id)
    user_cart[request.product_id]=user_cart.get(request.product_id,0)+request.quantity

    line_total = float(product.get("price", 0.0)) * request.quantity
    cart_event = build_event(
        event_type="cart.item.added",
        user_id=request.user_id,
        payload={
            "event": "cart-events",
            "product_id": request.product_id,
            "quantity": request.quantity,
            "product_name":product.get("title","unknown"),
            "unit_price": product.get("price", 0.0),
            "line_total": line_total,
        },
    )
    await send_data(CART_EVENTS_TOPIC, cart_event)

    user_event = build_event(
        event_type="user.activity",
        user_id=request.user_id,
        payload={
            "event": "user-events",
            "action": "added_to_cart",
            "product_name": product.get("title") if request.product_id else "N/A",
        },
        trace_id=cart_event["trace_id"],
    )
    await send_data(USER_EVENTS_TOPIC, user_event)
    print(user_cart)
    return {"status":"item added to cart", "cart": await _build_cart_response(request.user_id)}

@app.get('/api/cart')
@app.get('/cart')
async def get_cart(user_id:int=101):
    return await _build_cart_response(user_id)

@app.patch('/api/cart/items/{product_id}')
@app.patch('/cart/items/{product_id}')
async def update_cart_item(product_id:int, request:UpdateCartItemRequest):
    await _ensure_kafka_ready()
    user_cart = carts.get(request.user_id, {})
    if product_id in user_cart:
        user_cart[product_id] = request.quantity
        cart_event = build_event(
            event_type="cart.item.updated",
            user_id=request.user_id,
            payload={
                "event": "cart-events",
                "product_id": product_id,
                "quantity": request.quantity,
            },
        )
        await send_data(CART_EVENTS_TOPIC, cart_event)
        return {"status": "item updated in cart", "cart": await _build_cart_response(request.user_id)}
    raise HTTPException(status_code=404, detail="Item not found in cart")

@app.delete('/api/cart/items/{product_id}')
@app.delete('/cart/items/{product_id}')
async def remove_cart_item(user_id:int=101, product_id:int=0):
    await _ensure_kafka_ready()
    user_cart = carts.get(user_id, {})
    if product_id in user_cart:
        del user_cart[product_id]
        cart_event = build_event(
            event_type="cart.item.removed",
            user_id=user_id,
            payload={
                "event": "cart-events",
                "product_id": product_id,
                "quantity": 0,
            },
        )
        await send_data(CART_EVENTS_TOPIC, cart_event)
        return {"status": "item removed from cart", "cart": await _build_cart_response(user_id)}
    raise HTTPException(status_code=404, detail="Item not found in cart")

async def _ensure_kafka_ready() -> None:
    if getattr(app.state, "kafka_ready", False):
        return

    # Kafka may have been unavailable during startup; retry lazily per request.
    try:
        await start_producer()
        app.state.kafka_ready = True
        logger.info("Kafka producer reconnected successfully")
    except Exception as exc:
        logger.warning("Kafka still unavailable: %s", exc)
        raise HTTPException(status_code=503, detail="Kafka is unavailable") from exc


async def _consume_recommendations() -> None:
    bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    group_id = os.getenv("RECOMMENDATIONS_GROUP_ID", "recommendations-api-group")

    consumer = AIOKafkaConsumer(
        AGENT_ACTIONS_TOPIC,
        bootstrap_servers=bootstrap_servers,
        group_id=group_id,
        auto_offset_reset="latest",
        enable_auto_commit=True,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
    )

    app.state.recommendations_consumer = consumer

    try:
        await consumer.start()
        async for msg in consumer:
            event = msg.value
            payload = event.get("payload") or {}
            user_id = int(payload.get("user_id", event.get("user_id", 0)) or 0)
            action_text = payload.get("action")
            context = payload.get("context", {})

            recommendations = []
            raw = action_text
            if isinstance(action_text, str):
                try:
                    parsed = json.loads(action_text)
                    recommendations = parsed.get("recommendations", []) if isinstance(parsed, dict) else []
                except json.JSONDecodeError:
                    recommendations = []

            if user_id > 0:
                app.state.recommendations[user_id] = {
                    "user_id": user_id,
                    "recommendations": recommendations,
                    "raw": raw,
                    "context": context,
                    "trace_id": event.get("trace_id"),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
                logger.info(
                    "Recommendations updated user_id=%s count=%s",
                    user_id,
                    len(recommendations),
                )
    except Exception as exc:
        logger.warning("Recommendations consumer stopped: %s", exc)
    finally:
        await consumer.stop()

@app.get('/api/orders')
@app.get('/orders')
async def orders(product_id: Optional[int] = None, user_id: int = 101):
    await _ensure_kafka_ready()
    product=await find_product(product_id) if product_id else None
    order_event = build_event(
        event_type="order.placed",
        user_id=user_id,
        payload={
            "event": "order-events",
            "product_id": product_id,
            "product_name": product.get("title") if product else "unknown",
        },
    )
    await send_data(ORDER_EVENTS_TOPIC, order_event)
    user_event = build_event(
        event_type="user.activity",
        user_id=user_id,
        payload={
            "event": "user-events",
            "action": "order",
            "product_name": product.get("title") if product_id else "N/A",
        },
        trace_id=order_event["trace_id"],
    )
    await send_data(USER_EVENTS_TOPIC, user_event)
    return {"status":"order placed", "event": order_event}

@app.get('/api/payments')
@app.get('/payments')
async def payments():
    await _ensure_kafka_ready()
    event = build_event(
        event_type="payment.requested",
        user_id=101,
        payload={"event": "payment-events"},
    )
    await send_data(PAYMENT_EVENTS_TOPIC,event)
    return {"status":"event sent"}

@app.get('/api/user_events')
@app.get('/user_events')
async def signup():
    await _ensure_kafka_ready()
    event = build_event(
        event_type="user.activity",
        user_id=101,
        payload={"event": "user-events", "action": "signup"},
    )
    await send_data(USER_EVENTS_TOPIC,event)
    return {"status":"event sent"}

@app.get('/api/products')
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


@app.get('/api/recommendations')
@app.get('/recommendations')
async def get_recommendations(user_id: int = 101):
    recommendations = app.state.recommendations.get(user_id)
    if recommendations is None:
        return {
            "user_id": user_id,
            "recommendations": [],
            "status": "empty",
        }
    return recommendations
