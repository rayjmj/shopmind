"""Redis Lua 滑动窗口限流测试。"""

import asyncio

from fakeredis.aioredis import FakeRedis

from agent_portfolio.services.rate_limit import RateLimiter


def test_sliding_window_blocks_after_limit():
    async def run() -> None:
        redis = FakeRedis(decode_responses=True)
        limiter = RateLimiter(redis, limit=2, window_seconds=60)

        first = await limiter.check("rl:test")
        second = await limiter.check("rl:test")
        third = await limiter.check("rl:test")

        assert [first.allowed, second.allowed, third.allowed] == [True, True, False]
        assert first.remaining == 1
        assert second.remaining == 0
        assert third.retry_after == 60

        await redis.aclose()

    asyncio.run(run())


def test_without_redis_allows_all():
    limiter = RateLimiter(None, limit=5, window_seconds=60)

    result = asyncio.run(limiter.check("rl:test"))

    assert result.allowed is True
    assert result.remaining == 5
