from __future__ import annotations

import redis.asyncio as redis

from app.core.config import settings


_redis_client: redis.Redis | None = None


def get_redis_client() -> redis.Redis:
    """FastAPI 앱에서 공유해서 사용하는 Redis 비동기 클라이언트를 반환한다."""

    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_client


async def close_redis_client() -> None:
    """앱 종료 시 Redis 연결을 안전하게 닫는다."""

    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
