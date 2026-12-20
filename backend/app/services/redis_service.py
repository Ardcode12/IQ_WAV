import redis.asyncio as aioredis
import json
from app.config import get_settings

settings = get_settings()

_redis_pool: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis_pool


async def publish_job_progress(job_id: str, payload: dict) -> None:
    """Publish a job progress update to the Redis pub/sub channel."""
    r = await get_redis()
    await r.publish(f"job:{job_id}", json.dumps(payload))


async def close_redis() -> None:
    global _redis_pool
    if _redis_pool:
        await _redis_pool.close()
        _redis_pool = None
