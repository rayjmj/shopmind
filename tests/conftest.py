"""测试隔离：默认关闭所有外部依赖，单个测试可按需重新打开。"""

import pytest

from shopmind.core.config import settings


@pytest.fixture(autouse=True)
def _isolate_external_services(monkeypatch):
    for field in (
        "openai_api_key",
        "dashscope_api_key",
        "database_url",
        "redis_url",
        "milvus_uri",
        "milvus_token",
        "sentry_dsn",
        "otel_exporter_otlp_endpoint",
        "langfuse_public_key",
        "langfuse_secret_key",
        "oidc_issuer",
        "oidc_client_id",
        "oidc_client_secret",
        "auth_required",
    ):
        monkeypatch.setattr(settings, field, None)
    monkeypatch.setattr(settings, "llm_provider", "openai", raising=False)
    monkeypatch.setattr(settings, "agent_tool_calling_enabled", False, raising=False)
    monkeypatch.setattr(settings, "embedding_provider", "auto", raising=False)
    monkeypatch.setattr(settings, "rag_milvus_enabled", True, raising=False)


@pytest.fixture(autouse=True)
def _reset_runtime_caches():
    """长期记忆 / 分类缓存 / 检索器是进程内单例，测试之间必须重置，避免互相污染。"""
    from shopmind.repositories.policies import reset_knowledge_retriever, reset_policy_retriever
    from shopmind.services.cache import reset_intent_cache
    from shopmind.services.memory import reset_memory_store

    reset_memory_store()
    reset_intent_cache()
    reset_policy_retriever()
    reset_knowledge_retriever()
    yield
    reset_memory_store()
    reset_intent_cache()
    reset_policy_retriever()
    reset_knowledge_retriever()
