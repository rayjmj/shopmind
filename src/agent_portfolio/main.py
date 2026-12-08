"""FastAPI 入口：只做组装，不放业务逻辑。

启动：
    uv run agent-portfolio serve --reload
"""

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator
from starlette.middleware.sessions import SessionMiddleware

from agent_portfolio.api.errors import register_error_handlers
from agent_portfolio.api.middleware import RequestContextMiddleware
from agent_portfolio.api.routers import api_router
from agent_portfolio.core.config import settings
from agent_portfolio.core.lifespan import app_lifespan
from agent_portfolio.core.logging import configure_logging
from agent_portfolio.core.telemetry import setup_sentry, setup_telemetry


def create_app() -> FastAPI:
    configure_logging(settings.log_level)
    setup_sentry()

    # FastAPI 0.165 自带原生遥测；统一交给 OpenTelemetry SDK + Prometheus，避免双重插桩
    app = FastAPI(
        title="Agent Portfolio API",
        version="0.1.0",
        lifespan=app_lifespan,
        telemetry={
            "tracing": False,
            "metrics": False,
            "logs": False,
            "operation_spans": False,
        },
    )
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret.get_secret_value(),
        same_site="lax",
        https_only=settings.cookie_secure,
    )
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)
    app.include_router(api_router)

    # /metrics 暴露 Prometheus 指标；健康检查与自身不统计，避免噪音
    Instrumentator(
        excluded_handlers=["/health", "/metrics"],
    ).instrument(app).expose(app, include_in_schema=False)

    setup_telemetry(app)
    return app


app = create_app()
