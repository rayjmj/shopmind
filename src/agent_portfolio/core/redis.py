"""Redis 客户端；未配置 REDIS_URL 时返回 None，限流自动降级为放行。"""

from redis.asyncio import Redis

from agent_portfolio.core.config import settings


def create_redis() -> Redis | None:
    if not settings.redis_url:
        return None
    return Redis.from_url(settings.redis_url, decode_responses=True)
