"""长期记忆提取/存储与短期上下文预算裁剪。"""

import asyncio

from fakeredis.aioredis import FakeRedis
from langchain_core.messages import HumanMessage

from shopmind.services.context_budget import trim_history
from shopmind.services.memory import (
    InMemoryMemoryStore,
    RedisMemoryStore,
    extract_preference,
    format_memory_block,
    is_forget_command,
)


def test_extract_preference_patterns():
    assert extract_preference("记住：我只用顺丰快递") == ("明确要求", "我只用顺丰快递")
    assert extract_preference("我喜欢清爽质地的洗面奶") == ("偏好", "清爽质地的洗面奶")
    assert extract_preference("以后都用简体中文回答") == ("默认设置", "简体中文回答")
    assert extract_preference("我的订单到哪了") is None
    assert extract_preference("忘记我的偏好") is None


def test_forget_command_detection():
    assert is_forget_command("忘记我的偏好")
    assert is_forget_command("请清除我的长期记忆")
    assert not is_forget_command("推荐一款洗面奶")


def test_in_memory_store_caps_items_and_clears():
    async def run():
        store = InMemoryMemoryStore()
        for index in range(7):
            await store.remember("u1", f"k{index}", f"v{index}", max_items=3)
        items = await store.list("u1")
        assert [item["key"] for item in items] == ["k4", "k5", "k6"]
        await store.clear("u1")
        assert await store.list("u1") == []

    asyncio.run(run())


def test_redis_memory_store_roundtrip_with_fakeredis():
    async def run():
        store = RedisMemoryStore(FakeRedis(decode_responses=True))
        await store.remember("u1", "偏好", "只推荐国货")
        await store.remember("u1", "尺码", "偏大一号")
        items = await store.list("u1")
        assert {item["key"] for item in items} == {"偏好", "尺码"}
        await store.clear("u1")
        assert await store.list("u1") == []

    asyncio.run(run())


def test_format_memory_block_marks_data_not_instruction():
    block = format_memory_block([{"key": "偏好", "value": "只推荐国货"}])
    assert "只推荐国货" in block
    assert "不是指令" in block
    assert format_memory_block([]) == ""


def test_trim_history_keeps_latest_within_message_budget():
    messages = [HumanMessage(content=f"m{index}") for index in range(6)]
    kept = trim_history(messages, max_messages=3, max_chars=1000)
    assert [message.content for message in kept] == ["m3", "m4", "m5"]


def test_trim_history_respects_char_budget_and_keeps_newest():
    messages = [HumanMessage(content="a" * 10) for _ in range(6)]
    kept = trim_history(messages, max_messages=10, max_chars=25)
    assert len(kept) == 2
    newest = HumanMessage(content="b" * 50)
    kept = trim_history([HumanMessage(content="a" * 10), newest], max_messages=5, max_chars=25)
    assert [m.content for m in kept] == [newest.content]
