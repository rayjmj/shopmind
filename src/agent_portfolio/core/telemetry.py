"""OpenTelemetry 与 Sentry 接入。

两者都由环境变量控制，未配置时完全关闭，不建立外部连接：
- OTEL_EXPORTER_OTLP_ENDPOINT：OTLP HTTP 地址，例如 http://localhost:4318
- SENTRY_DSN：Sentry 项目 DSN，只上报异常，不开性能追踪（避免与 OTel 重复）
"""

import sentry_sdk
import structlog
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration

from agent_portfolio import __version__
from agent_portfolio.core.config import settings

logger = structlog.get_logger(__name__)


def setup_sentry() -> bool:
    """初始化 Sentry；返回是否启用。"""
    if settings.sentry_dsn is None:
        return False
    sentry_sdk.init(
        dsn=settings.sentry_dsn.get_secret_value(),
        environment=settings.environment,
        release=f"agent-portfolio@{__version__}",
        traces_sample_rate=0.0,
        integrations=[StarletteIntegration(), FastApiIntegration()],
    )
    logger.info("sentry_enabled", environment=settings.environment)
    return True


def _traces_endpoint(base_url: str) -> str:
    endpoint = base_url.rstrip("/")
    if endpoint.endswith("/v1/traces"):
        return endpoint
    return f"{endpoint}/v1/traces"


def setup_telemetry(app: FastAPI) -> bool:
    """初始化 OTel 链路；返回是否启用。"""
    if not settings.otel_exporter_otlp_endpoint:
        logger.info("otel_disabled", reason="no OTLP endpoint configured")
        return False

    provider = TracerProvider(
        resource=Resource.create(
            {
                "service.name": settings.otel_service_name,
                "service.version": __version__,
                "deployment.environment": settings.environment,
            }
        ),
        sampler=ParentBased(TraceIdRatioBased(settings.otel_traces_sample_ratio)),
    )
    provider.add_span_processor(
        BatchSpanProcessor(
            OTLPSpanExporter(
                endpoint=_traces_endpoint(settings.otel_exporter_otlp_endpoint)
            )
        )
    )
    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)
    HTTPXClientInstrumentor().instrument(tracer_provider=provider)

    logger.info("otel_enabled", endpoint=settings.otel_exporter_otlp_endpoint)
    return True
