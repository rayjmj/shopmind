"""测试隔离：默认关闭所有外部依赖，单个测试可按需重新打开。"""

import pytest

from shopmind.core.config import settings


@pytest.fixture(autouse=True)
def _isolate_external_services(monkeypatch):
    for field in (
        "openai_api_key",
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
