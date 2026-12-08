"""滑动窗口限流：单个 Lua 脚本保证「清理 + 计数 + 写入」原子执行。"""

import time
from dataclasses import dataclass
from uuid import uuid4

from redis.asyncio import Redis

SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
local count = redis.call('ZCARD', key)
if count < limit then
    redis.call('ZADD', key, now, member)
    redis.call('PEXPIRE', key, window)
    return {1, limit - count - 1}
end
return {0, 0}
"""


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    remaining: int
    retry_after: int


class RateLimiter:
    def __init__(
        self,
        redis: Redis | None,
        *,
        limit: int,
        window_seconds: int,
    ) -> None:
        self._redis = redis
        self._limit = limit
        self._window_seconds = window_seconds

    async def check(self, key: str) -> RateLimitResult:
        # 未配置 Redis 时放行（限流属于保护能力，不应阻塞主流程）
        if self._redis is None:
            return RateLimitResult(allowed=True, remaining=self._limit, retry_after=0)

        now_ms = int(time.time() * 1000)
        raw = await self._redis.eval(
            SLIDING_WINDOW_LUA,
            1,
            key,
            now_ms,
            self._window_seconds * 1000,
            self._limit,
            f"{now_ms}:{uuid4().hex}",
        )
        allowed, remaining = int(raw[0]), int(raw[1])
        return RateLimitResult(
            allowed=bool(allowed),
            remaining=remaining,
            retry_after=self._window_seconds,
        )
