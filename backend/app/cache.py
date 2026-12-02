"""Кеш на Redis. Кеш не є джерелом істини: його відмова не ламає API."""

import json
import logging
from typing import Any

import redis

from .config import get_settings
from .metrics import CACHE_REQUESTS

log = logging.getLogger("docflow.cache")

_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(
            get_settings().redis_url,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
    return _client


def set_redis(client: redis.Redis | None) -> None:
    """Підміна клієнта (використовується в тестах)."""
    global _client
    _client = client


def cache_get(cache: str, key: str) -> Any | None:
    try:
        raw = get_redis().get(key)
    except redis.RedisError as exc:
        log.warning("redis недоступний (get): %s", exc)
        CACHE_REQUESTS.labels(cache, "error").inc()
        return None
    CACHE_REQUESTS.labels(cache, "hit" if raw is not None else "miss").inc()
    return json.loads(raw) if raw is not None else None


def cache_set(key: str, value: Any, ttl: int) -> None:
    try:
        get_redis().set(key, json.dumps(value), ex=ttl)
    except redis.RedisError as exc:
        log.warning("redis недоступний (set): %s", exc)


def cache_delete(key: str) -> None:
    try:
        get_redis().delete(key)
    except redis.RedisError as exc:
        log.warning("redis недоступний (delete): %s", exc)


def ping() -> bool:
    try:
        return bool(get_redis().ping())
    except redis.RedisError:
        return False
