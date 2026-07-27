from __future__ import annotations

import os

from redis import Redis


def get_redis_client() -> Redis:
    """AI Worker에서 사용하는 Redis 동기 클라이언트를 반환한다."""

    return Redis.from_url(
        os.getenv("REDIS_URL", "redis://redis:6379/0"),
        encoding="utf-8",
        decode_responses=True,
    )
