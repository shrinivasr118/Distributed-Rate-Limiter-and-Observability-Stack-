from fastapi import FastAPI
import os
import redis.asyncio as redis

app = FastAPI(title="Distributed Rate Limiter")

# Initialize Redis connection
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
redis_client = None

@app.on_event("startup")
async def startup():
    global redis_client
    redis_client = redis.from_url(REDIS_URL, decode_responses=True)

@app.on_event("shutdown")
async def shutdown():
    if redis_client:
        await redis_client.close()

@app.get("/")
async def root():
    return {"status": "online", "message": "Rate limiter API is running"}

@app.get("/health")
async def health():
    # Ping Redis to verify connection
    pong = await redis_client.ping()
    return {"status": "healthy", "redis_connected": pong}