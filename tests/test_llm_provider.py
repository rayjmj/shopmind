"""多模型提供商切换（OpenAI 兼容 / vLLM / Ollama）与密钥处理测试。"""

from pydantic import SecretStr

from shopmind.core.config import settings
from shopmind.core.llm import (
    build_chat_model,
    effective_api_key,
    effective_base_url,
    effective_model,
    normalize_provider,
)


def test_default_cloud_provider(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai", raising=False)
    monkeypatch.setattr(settings, "openai_api_key", SecretStr("sk-test-secret"), raising=False)
    assert normalize_provider() == "openai"
    assert effective_base_url() == settings.openai_base_url
    assert effective_model() == settings.chat_model
    assert effective_api_key() == "sk-test-secret"
    model = build_chat_model(temperature=0)
    assert model.model_name == settings.chat_model
    assert str(model.openai_api_base).rstrip("/") == settings.openai_base_url.rstrip("/")
    assert settings.has_llm is True


def test_vllm_local_provider_uses_placeholder_key(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "vllm", raising=False)
    monkeypatch.setattr(settings, "vllm_base_url", "http://10.0.0.5:8000/v1", raising=False)
    assert normalize_provider() == "vllm"
    assert effective_base_url() == "http://10.0.0.5:8000/v1"
    assert effective_model() == settings.vllm_model
    assert effective_api_key() == "EMPTY"
    assert settings.has_llm is True
    model = build_chat_model()
    assert model.model_name == settings.vllm_model
    assert model.openai_api_base == "http://10.0.0.5:8000/v1"


def test_ollama_local_provider(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "ollama", raising=False)
    assert normalize_provider() == "ollama"
    assert effective_base_url() == settings.ollama_base_url
    assert effective_model() == settings.ollama_model
    assert effective_api_key() == "EMPTY"
    assert settings.has_llm is True


def test_unknown_provider_falls_back_to_openai(monkeypatch):
    assert normalize_provider("some-unknown") == "openai"
