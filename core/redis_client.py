"""Redis 客户端封装 — 异步连接池管理"""
import json
import time
import hashlib
from typing import Optional
from urllib.parse import urlparse

import redis.asyncio as aioredis
from redis.asyncio import ConnectionPool

from config import settings


def _parse_redis_url(url: str):
    """从 REDIS_URL 中解析连接参数"""
    parsed = urlparse(url)
    return {
        "host": parsed.hostname or "localhost",
        "port": parsed.port or 6379,
        "db": int(parsed.path.lstrip("/") or "0"),
        "password": parsed.password or None,
    }


class RedisClient:
    """Redis 封装，支持 async，连接池自动管理"""

    def __init__(self):
        params = _parse_redis_url(settings.REDIS_URL or "redis://localhost:6379/0")
        self._pool = ConnectionPool(
            host=params["host"],
            port=params["port"],
            db=params["db"],
            password=params["password"],
            max_connections=50,
            decode_responses=True,
        )
        self._client: Optional[aioredis.Redis] = None

    async def connect(self):
        if self._client is None:
            self._client = aioredis.Redis(connection_pool=self._pool)

    async def close(self):
        if self._client is not None:
            await self._client.close()
            self._client = None
        await self._pool.disconnect()

    # ---- 会话缓存 ----

    async def set_session_state(self, session_id: str, state_dict: dict, ttl: int = 3600) -> None:
        key = f"session:{session_id}"
        await self._client.setex(key, ttl, json.dumps(state_dict, ensure_ascii=False))

    async def get_session_state(self, session_id: str) -> Optional[dict]:
        key = f"session:{session_id}"
        raw = await self._client.get(key)
        if raw:
            return json.loads(raw)
        return None

    async def delete_session_state(self, session_id: str) -> None:
        key = f"session:{session_id}"
        await self._client.delete(key)

    # ---- 限流计数器 ----

    async def check_rate_limit(self, key: str, max_requests: int, window_seconds: int) -> bool:
        """滑动窗口限流。返回 True 表示未超限"""
        redis_key = f"rate_limit:{key}"
        current = int(time.time())
        window_start = current - window_seconds

        async with self._client.pipeline(transaction=True) as pipe:
            pipe.zremrangebyscore(redis_key, 0, window_start)
            pipe.zcard(redis_key)
            pipe.zadd(redis_key, {str(current): current})
            pipe.expire(redis_key, window_seconds + 1)
            _, count, _, _ = await pipe.execute()

        return count < max_requests

    # ---- LLM 响应缓存 ----

    def _hash_query(self, query: str) -> str:
        return hashlib.sha256(query.encode("utf-8")).hexdigest()

    async def cache_llm_response(self, query: str, response: str, ttl: int = 600) -> None:
        query_hash = self._hash_query(query)
        key = f"llm_cache:{query_hash}"
        await self._client.setex(key, ttl, response)

    async def get_cached_llm_response(self, query: str) -> Optional[str]:
        query_hash = self._hash_query(query)
        key = f"llm_cache:{query_hash}"
        return await self._client.get(key)


# ---- 全局单例 ----

_redis_instance: Optional[RedisClient] = None


def get_redis() -> RedisClient:
    """获取 RedisClient 全局单例"""
    global _redis_instance
    if _redis_instance is None:
        _redis_instance = RedisClient()
    return _redis_instance
