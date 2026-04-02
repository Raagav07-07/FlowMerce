from fastapi import FastAPI
from core.kafka.producer import send_data, start_producer, stop_producer

app=FastAPI()

@app.on_event("startup")
async def startup():
    await start_producer()
@app.on_event("shutdown")
async def shutdown():
    await stop_producer()

@app.get('/orders')
async def orders():
    event={"event":"order-events","user_id":101}
    await send_data("order-events",event)
    return {"status":"event sent"}

@app.get('/payments')
async def payments():
    event={"event":"payment-events","user_id":101}
    await send_data("payment-events",event)
    return {"status":"event sent"}

@app.get('/user_events')
async def signup():
    event={"event":"user-events","user_id":101}
    await send_data("user-events",event)
    return {"status":"event sent"}
