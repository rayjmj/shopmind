# 生产镜像：uv 管理依赖，uvicorn 启动 FastAPI
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# 基础镜像自带的部分 Debian 包可能落后于安全公告；先升级再装应用依赖
RUN apt-get -o Acquire::Retries=3 update \
    && apt-get -o Acquire::Retries=3 upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# 非 root 运行；UID/GID 与 k8s securityContext 保持一致
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --home-dir /app --no-create-home \
        --shell /usr/sbin/nologin app

WORKDIR /app

# 先只复制依赖清单，依赖没变时可复用这一层缓存
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY --chown=app:app src ./src
# 迁移 Job 在容器内执行 `alembic upgrade head`，需要配置文件与 scripts 目录
COPY --chown=app:app alembic.ini ./
COPY --chown=app:app migrations ./migrations
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"

USER 10001:10001

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

# 优雅停机：等待在途请求完成后再退出
CMD ["uvicorn", "shopmind.main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "30", "--no-access-log"]
