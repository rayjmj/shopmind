"""LLM 接入工厂：一套 OpenAI 兼容协议对接云端与本地推理服务（vLLM / Ollama）。

招聘里常见说法是「模型服务 / 推理部署」，落到代码就是：
同一个 ChatOpenAI 客户端，通过 LLM_PROVIDER 切换 base_url 与鉴权方式，
业务代码（分类器、工具调用子图、Embedding）不感知厂商差异。
"""

from __future__ import annotations

from typing import Any

from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from shopmind.core.config import settings

# 本地推理服务不校验真实密钥，但 OpenAI SDK 要求 api_key 非空
LOCAL_PROVIDERS = frozenset({"vllm", "ollama"})
SUPPORTED_PROVIDERS = frozenset({"openai", "deepseek", "vllm", "ollama"})


def normalize_provider(provider: str | None = None) -> str:
    value = (provider or settings.llm_provider or "openai").strip().lower()
    return value if value in SUPPORTED_PROVIDERS else "openai"


def effective_base_url(provider: str | None = None) -> str:
    """按 provider 解析 OpenAI 兼容接口地址。"""
    name = normalize_provider(provider)
    if name == "vllm":
        return settings.vllm_base_url.rstrip("/")
    if name == "ollama":
        return settings.ollama_base_url.rstrip("/")
    return settings.openai_base_url.rstrip("/")


def effective_api_key(provider: str | None = None) -> str:
    """云端用真实密钥；本地 vLLM / Ollama 用占位符 EMPTY 即可。"""
    name = normalize_provider(provider)
    if name in LOCAL_PROVIDERS:
        return "EMPTY"
    value = settings.openai_api_key
    if value is None:
        return "EMPTY"
    raw = value.get_secret_value() if hasattr(value, "get_secret_value") else str(value)
    return raw or "EMPTY"


def effective_model(provider: str | None = None) -> str:
    name = normalize_provider(provider)
    if name == "vllm":
        return settings.vllm_model or settings.chat_model
    if name == "ollama":
        return settings.ollama_model or settings.chat_model
    return settings.chat_model


def build_chat_model(
    *,
    model: str | None = None,
    temperature: float = 0.0,
    provider: str | None = None,
    **kwargs: Any,
) -> ChatOpenAI:
    """构造对话模型客户端；本地服务同样走 OpenAI 兼容的 /v1/chat/completions。"""
    name = normalize_provider(provider)
    return ChatOpenAI(
        model=model or effective_model(name),
        api_key=SecretStr(effective_api_key(name)),
        base_url=effective_base_url(name),
        temperature=temperature,
        **kwargs,
    )


__all__ = [
    "LOCAL_PROVIDERS",
    "SUPPORTED_PROVIDERS",
    "build_chat_model",
    "effective_api_key",
    "effective_base_url",
    "effective_model",
    "normalize_provider",
]
