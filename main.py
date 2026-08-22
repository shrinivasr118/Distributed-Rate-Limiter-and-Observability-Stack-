from fastapi import FastAPI, Request, HTTPException, Depends
from prometheus_fastapi_instrumentator import Instrumentator
import redis.asyncio as redis
import time
import os

app = FastAPI(title="Distributed Rate Limiter")

# Initialize Redis connection
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
redis_client = None

# The Lua script for an atomic Token Bucket algorithm
TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local current_timestamp = tonumber(ARGV[3])

local bucket = redis.call('HMGET', key, 'tokens', 'last_update')
local tokens = tonumber(bucket[1])
local last_update = tonumber(bucket[2])

if not tokens then
    tokens = capacity
    last_update = current_timestamp
end

local time_passed = math.max(0, current_timestamp - last_update)
local tokens_to_add = math.floor(time_passed * refill_rate)

tokens = math.min(capacity, tokens + tokens_to_add)

if tokens >= 1 then
    tokens = tokens - 1
    redis.call('HMSET', key, 'tokens', tokens, 'last_update', current_timestamp)
    -- Set expiry to avoid stale keys clogging memory
    redis.call('EXPIRE', key, math.ceil(capacity / refill_rate) * 2) 
    return {1, tokens}
else
    return {0, tokens}
end
"""
 # Initialize Prometheus Instrumentator
Instrumentator().instrument(app).expose(app)
@app.on_event("startup")
async def startup():
    global redis_client
    # Connect to Redis
    redis_client = redis.from_url(REDIS_URL, decode_responses=True)
    
   

@app.on_event("shutdown")
async def shutdown():
    if redis_client:
        await redis_client.close()

# The Rate Limiting Dependency
async def rate_limiter(request: Request):
    # Use client IP as the identifier. In production, this might be an API key or User ID.
    client_ip = request.client.host
    key = f"rate_limit:{client_ip}"
    
    capacity = 5       # Max burst of 5 requests
    refill_rate = 1    # Refills 1 token per second
    now = time.time()
    
    # Execute the Lua script
    result = await redis_client.eval(
        TOKEN_BUCKET_LUA, 
        1, # Number of keys
        key, 
        capacity, 
        refill_rate, 
        now
    )
    
    allowed, remaining_tokens = result
    
    if not allowed:
        raise HTTPException(
            status_code=429, 
            detail="Too Many Requests. Rate limit exceeded."
        )
    
    return {"client": client_ip, "remaining_tokens": remaining_tokens}

# Endpoints
@app.get("/health")
async def health():
    pong = await redis_client.ping()
    return {"status": "healthy", "redis_connected": pong}

@app.get("/data", dependencies=[Depends(rate_limiter)])
async def get_data():
    return {"message": "Success! You have enough tokens to access this data."}