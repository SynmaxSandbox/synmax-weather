"""
Redis cache management.
"""

import json
from typing import Any, Optional
from redis.asyncio import Redis
from loguru import logger

from .config import settings


class Cache:
    """Redis cache manager."""

    def __init__(self, redis_url: str, default_ttl: int = 3600):
        self.redis_url = redis_url
        self.default_ttl = default_ttl
        self._client: Optional[Redis] = None

    async def connect(self) -> None:
        """Connect to Redis."""
        self._client = Redis.from_url(
            self.redis_url,
            decode_responses=True,
        )
        await self._client.ping()
        logger.info("Redis connected")

    async def close(self) -> None:
        """Close Redis connection."""
        if self._client:
            await self._client.close()

    @property
    def client(self) -> Redis:
        if self._client is None:
            raise RuntimeError("Redis not connected")
        return self._client

    async def get(self, key: str) -> Optional[Any]:
        """Get cached value."""
        value = await self.client.get(key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value
        return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set cached value."""
        ttl = ttl or self.default_ttl
        if isinstance(value, (dict, list)):
            value = json.dumps(value)
        await self.client.set(key, value, ex=ttl)

    async def delete(self, key: str) -> None:
        """Delete cached value."""
        await self.client.delete(key)


# Global instance
cache = Cache(settings.REDIS_URL, settings.CACHE_TTL)
