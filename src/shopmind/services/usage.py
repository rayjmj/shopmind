"""Token 用量与成本核算：每次 LLM 调用的 prompt/completion token 与估算费用。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

# 美元 / 1M tokens：(input, output)；本地模型（vLLM/Ollama）不在此表，按 0 计
PRICE_TABLE: dict[str, tuple[float, float]] = {
    "deepseek-chat": (0.27, 1.10),
    "deepseek-reasoner": (0.55, 2.19),
    "gpt-4o-mini": (0.15, 0.60),
    "qwen-plus": (0.40, 1.20),
}


def _price_for(model: str) -> tuple[float, float]:
    key = (model or "").lower()
    if key in PRICE_TABLE:
        return PRICE_TABLE[key]
    for name, price in PRICE_TABLE.items():
        # 只认完整型号或带版本后缀的同一型号（如 deepseek-chat-v3）；
        # 不能按厂商前缀匹配，否则本地 qwen2.5:7b 会被误算成 qwen-plus 的价格
        if key == name or key.startswith((f"{name}-", f"{name}@", f"{name}:")):
            return price
    return (0.0, 0.0)


def estimate_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    price_in, price_out = _price_for(model)
    return round((prompt_tokens * price_in + completion_tokens * price_out) / 1_000_000, 8)


def empty_usage(model: str = "") -> dict[str, Any]:
    return {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "llm_calls": 0,
        "model": model,
        "cost_usd": 0.0,
    }


def extract_token_usage(message: Any) -> tuple[int, int]:
    """兼容 usage_metadata（LangChain 标准）与 response_metadata.token_usage。"""
    usage = getattr(message, "usage_metadata", None) or {}
    if usage:
        return int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0))
    meta = getattr(message, "response_metadata", None) or {}
    token_usage = meta.get("token_usage") or meta.get("usage") or {}
    if isinstance(token_usage, Mapping):
        return (
            int(token_usage.get("prompt_tokens", 0)),
            int(token_usage.get("completion_tokens", 0)),
        )
    return 0, 0


def merge_usage(current: Mapping[str, Any] | None, message: Any, *, model: str) -> dict[str, Any]:
    result = dict(current) if current else empty_usage(model)
    prompt_tokens, completion_tokens = extract_token_usage(message)
    result["prompt_tokens"] = int(result.get("prompt_tokens", 0)) + prompt_tokens
    result["completion_tokens"] = int(result.get("completion_tokens", 0)) + completion_tokens
    result["total_tokens"] = result["prompt_tokens"] + result["completion_tokens"]
    result["llm_calls"] = int(result.get("llm_calls", 0)) + 1
    result["model"] = model
    result["cost_usd"] = estimate_cost_usd(
        model, result["prompt_tokens"], result["completion_tokens"]
    )
    return result


__all__ = [
    "PRICE_TABLE",
    "empty_usage",
    "estimate_cost_usd",
    "extract_token_usage",
    "merge_usage",
]
