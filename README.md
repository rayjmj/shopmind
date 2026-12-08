# Agent Portfolio

一个**最小可运行**的 LangGraph + FastAPI 脚手架：先跑通「HTTP → service → 图 → 模型 → 响应」，
再按 [docs/roadmap.md](docs/roadmap.md) 逐步加业务。

当前能力：

- `POST /chat`：一次请求执行一轮图；同一个 `session_id` 复用历史消息（多轮对话）
- 分层结构：`api → services → agent`，数据库读写走 `repositories`
- OIDC 登录（Authlib，Authorization Code + PKCE），未配置时本地匿名访问
- PostgreSQL + Alembic（`app_users` 表），Redis Lua 滑动窗口限流
- Milvus 向量库客户端与 `MilvusVectorStore` 读写封装
- 可观测性：structlog JSON、Prometheus `/metrics`、OpenTelemetry、Sentry、Langfuse
- 测试不调用真实模型和外部服务（Fake Model / SQLite / fakeredis / Mock OIDC）

## 目录结构

```
agent-portfolio/
├── .github/workflows/
│   ├── backend-ci.yml           # 后端 lint/type/test + 镜像扫描推送
│   └── frontend-ci.yml          # 前端 lint/build + Vercel 部署
├── frontend/                    # Next.js 聊天页，/api/* 代理到后端
├── keycloak/realm.json          # 本地 Keycloak realm（用户 demo/demo）
├── migrations/                  # Alembic 迁移脚本
├── alembic.ini
├── docker-compose.infra.yml     # 本地 Postgres + Redis + Keycloak
├── docker-compose.milvus.yml    # 本地 Milvus standalone
├── docker-compose.observability.yml  # 本地 Grafana LGTM
│
├── src/agent_portfolio/         # 后端核心包（一切 import 的起点）
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py                   # uv run agent-portfolio serve [--reload]
│   ├── main.py                  # create_app：中间件、路由、lifespan
│   │
│   ├── api/                     # ① 接口层：只做 HTTP 适配
│   │   ├── deps.py              # current_user / db_session / rate_limit / chat_service
│   │   ├── errors.py            # 异常 → HTTP 状态码
│   │   ├── middleware.py        # request_id + 访问日志
│   │   └── routers/
│   │       ├── __init__.py      # api_router 聚合
│   │       ├── auth.py          # /auth/login|callback|logout|me
│   │       ├── chat.py          # POST /chat
│   │       └── health.py        # GET /health|/health/ready
│   │
│   ├── services/                # ② 应用层：编排用例，不依赖 FastAPI
│   │   ├── auth.py              # OIDC claims → UserInfo
│   │   ├── chat.py              # 一轮对话 + Langfuse 元数据
│   │   ├── rate_limit.py        # Redis Lua 滑动窗口
│   │   └── vector_store.py      # Milvus 向量读写
│   │
│   ├── agent/                   # ③ 智能体层：LangGraph 实现
│   │   ├── state.py             # ChatState（messages + add_messages）
│   │   ├── prompts.py           # System Message 构造
│   │   ├── nodes/chat.py        # 节点：调用模型
│   │   ├── graphs/chat.py       # 图组装：START → chat → END
│   │   ├── tools/__init__.py    # 工具注册表 TOOLS（当前为空）
│   │   └── runtime.py           # 图单例、线程安全编译、reset
│   │
│   ├── repositories/            # ④ 仓储层：只封装数据库读写
│   │   └── users.py             # 按 OIDC sub 幂等 upsert
│   │
│   ├── db/                      # SQLAlchemy 模型
│   │   ├── __init__.py
│   │   └── models.py            # Base / UserRecord
│   │
│   ├── core/                    # ⑤ 基础设施：与业务无关
│   │   ├── config.py            # 环境变量 / .env → Settings
│   │   ├── checkpointer.py      # 会话记忆（当前 InMemorySaver）
│   │   ├── database.py          # async engine / session factory
│   │   ├── exceptions.py        # AppError / ConfigurationError / AuthenticationError
│   │   ├── langfuse.py          # LLM 追踪客户端与 callback
│   │   ├── milvus.py            # Milvus 客户端
│   │   ├── lifespan.py          # 启动/关闭时创建与释放资源
│   │   ├── logging.py           # structlog JSON + trace_id
│   │   ├── oidc.py              # Authlib OIDC 客户端
│   │   ├── redis.py             # Redis 客户端
│   │   └── telemetry.py         # OTel 链路 + Sentry
│   │
│   └── schemas/                 # ⑥ 数据契约：Pydantic 模型
│       ├── __init__.py
│       ├── auth.py              # UserInfo
│       └── chat.py              # ChatRequest / ChatResponse
│
├── tests/
│   ├── conftest.py              # 默认关闭所有外部依赖
│   ├── test_auth.py
│   ├── test_chat.py
│   ├── test_db.py               # SQLite
│   ├── test_langfuse.py
│   ├── test_milvus.py
│   └── test_rate_limit.py       # fakeredis + Lua
│
├── k8s/                         # Deployment / Service / 迁移 Job
├── docs/                        # 需求、路线图
├── Dockerfile                   # 非 root + 健康检查 + 优雅停机
├── pyproject.toml               # uv 依赖 + ruff/mypy/pytest 配置
└── uv.lock
```

### 分层与依赖方向

请求链路：

```
api/routers/chat.py       # 参数校验、组装响应
  → api/deps.py           # 注入用户 / 限流 / ChatService
  → services/chat.py      # 用例：thread_id、调图、Langfuse 元数据
  → agent/runtime.py      # 已编译的图（进程内单例）
  → agent/graphs/chat.py  # 图结构
  → agent/nodes/chat.py   # 调用模型
```

依赖只能向下，禁止反向：

| 层 | 职责 | 不应该做 |
|---|---|---|
| `api/` | 路由、校验、依赖注入、异常映射 | 写业务逻辑、直接调模型 |
| `services/` | 编排用例（一轮对话 / 一次登录） | 依赖 FastAPI 的 `Request` |
| `agent/` | 状态、提示词、节点、工具、图、运行时 | 拼 HTTP 响应、读写数据库 |
| `repositories/` | 数据库读写 | 业务规则 |
| `db/` | SQLAlchemy 模型 | 查询编排 |
| `core/` | 配置、DB/Redis 客户端、OIDC、可观测性 | 业务规则 |
| `schemas/` | 请求 / 响应模型 | 复杂业务逻辑 |

`agent/` 内部同样单向：`runtime → graphs → nodes → prompts / state`。

## 快速开始

前置：Python 3.12、[uv](https://docs.astral.sh/uv/)、Docker（本地依赖）；前端可选，需要 Node 20+。

```bash
# 1. 启动 Postgres + Redis + Keycloak（Keycloak 首次启动约 30s）
docker compose -f docker-compose.infra.yml up -d
# 若本机还没有 Milvus：
docker compose -f docker-compose.milvus.yml up -d

# 2. 安装依赖并配置
uv sync
cp .env.example .env          # 填入 OPENAI_API_KEY 等

# 3. 建表
uv run alembic upgrade head

# 4. 启动
uv run agent-portfolio serve --reload
```

本地 Keycloak（可选，用于登录）：

```bash
# .env
SESSION_SECRET=<随机值>        # 启用 OIDC 必须替换默认值
OIDC_ISSUER=http://127.0.0.1:8080/realms/agent-portfolio
OIDC_CLIENT_ID=agent-portfolio
OIDC_CLIENT_SECRET=dev-secret
OIDC_REDIRECT_URI=http://127.0.0.1:8000/auth/callback
FRONTEND_URL=http://localhost:3000
```

Keycloak 控制台：<http://localhost:8080>（admin/admin），realm 已自动导入，
测试用户 `demo / demo`。启用 OIDC 后 `/chat` 默认要求登录。

如果从 Next 前端点「登录」，把 `OIDC_REDIRECT_URI` 设为
`http://localhost:3000/api/auth/callback`（`/api/*` 会代理到后端），
并在 IdP 中登记该地址；直接访问后端时用 `http://127.0.0.1:8000/auth/callback`。

```bash
curl http://127.0.0.1:8000/health
# {"status":"ok","model":"deepseek-chat"}

curl -X POST http://127.0.0.1:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"你好","session_id":"demo"}'
# {"answer":"...","session_id":"demo"}
```

> 未配置 OIDC 时本地以匿名用户运行；未配置 `OPENAI_API_KEY` 时服务仍能启动和跑测试，
> 只有真正调用 `/chat` 才会报错。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 存活探针，返回当前模型名 |
| GET | `/health/ready` | 就绪探针：检查 Postgres / Redis / Milvus |
| GET | `/metrics` | Prometheus 指标 |
| GET | `/auth/login` | 跳转 OIDC Provider |
| GET | `/auth/callback` | 接收授权码、写入会话 Cookie |
| POST | `/auth/logout` | 清除会话 |
| GET | `/auth/me` | 当前登录用户 |
| POST | `/chat` | `{message, session_id?}` → `{answer, session_id}` |

`/chat` 响应包含 `X-Request-ID`、`X-RateLimit-Limit`、`X-RateLimit-Remaining`；
超限时返回 `429` 与 `Retry-After`。完整 OpenAPI 见 `http://127.0.0.1:8000/docs`。

## 配置

复制 `.env.example` 为 `.env`：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `ENVIRONMENT` | `local` | 环境名，写入日志与追踪资源 |
| `LOG_LEVEL` | `INFO` | 日志级别 |
| `OPENAI_API_KEY` | 空 | OpenAI 兼容接口的密钥 |
| `OPENAI_BASE_URL` | `https://api.deepseek.com/v1` | 模型服务地址 |
| `CHAT_MODEL` | `deepseek-chat` | 模型名 |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | 服务监听地址 |
| `SHUTDOWN_TIMEOUT_SECONDS` | `30` | 优雅停机等待时间 |
| `SENTRY_DSN` | 空 | Sentry 异常上报；留空关闭 |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | 空 | OTLP HTTP 地址；留空关闭 |
| `OTEL_SERVICE_NAME` | `agent-portfolio` | 追踪资源中的服务名 |
| `OTEL_TRACES_SAMPLE_RATIO` | `0.1` | 链路采样率 |
| `SESSION_SECRET` | 开发默认值 | 会话 Cookie 签名；启用 OIDC 必须替换 |
| `AUTH_REQUIRED` | 跟随 OIDC | 未登录是否拒绝 `/chat` |
| `OIDC_ISSUER` | 空 | IdP issuer，例如 Keycloak realm URL |
| `OIDC_CLIENT_ID` / `OIDC_CLIENT_SECRET` | 空 | OIDC 客户端凭据 |
| `OIDC_REDIRECT_URI` | `http://127.0.0.1:8000/auth/callback` | 必须与 IdP 配置一致 |
| `OIDC_SCOPES` | `openid email profile` | 请求的 scope |
| `FRONTEND_URL` | `http://localhost:3000` | 登录成功后的跳转地址 |
| `DATABASE_URL` | 空 | PostgreSQL；同步写法会自动转 asyncpg |
| `MILVUS_URI` | 空 | Milvus 地址；留空则不启用 |
| `MILVUS_TOKEN` | 空 | Milvus 认证 token（可选） |
| `MILVUS_COLLECTION` | `knowledge` | 默认集合名 |
| `REDIS_URL` | 空 | Redis；留空则限流放行 |
| `RATE_LIMIT_REQUESTS` | `30` | 窗口内允许的请求数 |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | 限流窗口（秒） |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` | 空 | Langfuse 凭据，必须成对配置 |
| `LANGFUSE_HOST` | `https://cloud.langfuse.com` | Langfuse Cloud 或自托管地址 |

## 认证（OIDC）

- 使用 Authorization Code + PKCE（Authlib），`state`/`nonce` 存在签名会话 Cookie 中。
- `/auth/login` 跳转 IdP；`/auth/callback` 校验 token、把 `sub/name/email` 写入会话。
- 用户按 OIDC `sub` 幂等写入 `app_users` 表（配置了数据库时）。
- 启用 OIDC 后默认 `AUTH_REQUIRED=true`；未登录访问 `/chat` 返回 `401`。
- 生产环境必须设置随机 `SESSION_SECRET`，并将 `COOKIE_SECURE=true`（HTTPS）。

## 数据库与迁移

```bash
uv run alembic upgrade head                    # 应用迁移
uv run alembic revision --autogenerate -m "add xxx"  # 修改模型后生成迁移
uv run alembic downgrade -1                    # 回滚一步
```

- `DATABASE_URL` 支持 `postgresql://` 或 `postgresql+asyncpg://`。
- 未配置数据库时服务照常启动，OIDC 登录仍可用，只是不落库。

## 向量库（Milvus）

- 客户端：[core/milvus.py](src/agent_portfolio/core/milvus.py)，未配置 `MILVUS_URI` 时自动禁用。
- 读写封装：[services/vector_store.py](src/agent_portfolio/services/vector_store.py)
  提供 `ensure_collection / upsert / search / delete`，只接收已生成的向量，不绑定 Embedding 实现。
- 本地启动（如果尚未运行 Milvus）：

```bash
docker compose -f docker-compose.milvus.yml up -d
```

- `GET /health/ready` 会检查 Milvus 是否可用；未配置时标记为 `disabled`。
- 当前仓库里已有的旧集合不会被修改；新集合名由 `MILVUS_COLLECTION` 指定。

## 限流

- 每个用户（匿名用户按 IP）在 `/chat` 上使用 Redis **滑动窗口**限流。
- 清理、计数、写入由单个 Lua 脚本原子完成（`services/rate_limit.py`）。
- 超限返回 `429` + `Retry-After`，成功响应带 `X-RateLimit-*` 头。
- 未配置 `REDIS_URL` 时自动放行（fail-open），避免限流组件故障拖垮主流程。

## 可观测性

| 能力 | 实现 | 入口 |
|---|---|---|
| 日志 | `structlog` JSON，自动带 `request_id` / `trace_id` | stdout |
| 指标 | `prometheus-fastapi-instrumentator` | `GET /metrics` |
| 链路 | OpenTelemetry（FastAPI + httpx） | `OTEL_EXPORTER_OTLP_ENDPOINT` |
| 异常 | Sentry | `SENTRY_DSN` |
| LLM 观测 | Langfuse（LangChain callback） | `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` |

本地体验：

```bash
docker compose -f docker-compose.observability.yml up -d

OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318 \
OTEL_TRACES_SAMPLE_RATIO=1.0 \
uv run agent-portfolio serve --reload
```

Grafana：<http://localhost:3000>（admin/admin）。未配置 OTLP / Sentry 时对应能力自动关闭；
本地调试建议把采样率设为 `1.0`，否则默认 10% 采样可能看不到链路。

### Langfuse

- 配置 public/secret 后，`ChatService` 会把 `langfuse_user_id` / `langfuse_session_id`
  写入图调用 metadata，并挂上 LangChain callback。
- 进程退出时自动 `flush()`，避免丢失最后一批 trace。
- Langfuse 与 OTel 分工：OTel 看服务/HTTP/DB 链路，Langfuse 看模型、提示词、token 与评测。

## 继续开发

- **加工具**：在 [`agent/tools/`](src/agent_portfolio/agent/tools/__init__.py) 用 `@tool` 定义，
  到 [`agent/graphs/chat.py`](src/agent_portfolio/agent/graphs/chat.py) 接 `ToolNode` 与条件边。
- **加节点**：在 `agent/nodes/` 写函数，在 `graphs/` 里 `add_node` + `add_edge`。
- **换持久化记忆**：改 [`core/checkpointer.py`](src/agent_portfolio/core/checkpointer.py)。
- **加接口**：`api/routers/` + `services/` + `schemas/`，在 `routers/__init__.py` 的 `api_router` 里 include。
- **加数据表**：`db/models.py` → `alembic revision --autogenerate` → `repositories/`。
- **业务模块**：`mcp/`、`prompts/`、`rag/`、`skills/` 的旧实现见提交 `02fd33e`，可按当前分层恢复；
  旧的会话型 auth 已被 OIDC 取代，历史实现仅用于对照。仓库根 `.mcp.json` 仍保留给 IDE 使用。

## 测试

```bash
uv run pytest
uv run pytest --cov=agent_portfolio --cov-report=term-missing
```

`tests/conftest.py` 默认关闭数据库、Redis、OIDC、Sentry、OTel、Langfuse，
所以测试不需要任何外部服务；需要时在单个测试里用 `monkeypatch` 打开。

## 前端

```bash
cd frontend
npm install
npm run dev
```

打开 <http://localhost:3000>。`next.config.ts` 把 `/api/*` 代理到后端，
地址由 `BACKEND_URL` 控制（默认 `http://127.0.0.1:8001`，请与后端 `PORT` 保持一致）。

## CI/CD

| 工作流 | 触发 | 做什么 |
|---|---|---|
| [backend-ci.yml](.github/workflows/backend-ci.yml) | 后端相关文件变更 | PR：`ruff` + `mypy` + `pytest`（覆盖率 ≥ 80%）+ Alembic 离线 SQL 校验；main 推送：Trivy 扫描后推送镜像 |
| [frontend-ci.yml](.github/workflows/frontend-ci.yml) | `frontend/**` 变更 | PR：`npm ci` + `lint` + `build`；main 推送：部署到 Vercel |

需要的仓库配置：

- **GHCR 推送**：使用内置 `GITHUB_TOKEN`，无需额外 Secret。
- **Vercel 部署**：配置 `VERCEL_TOKEN`、`VERCEL_ORG_ID`、`VERCEL_PROJECT_ID`；未配置时跳过部署。

## 部署

```bash
docker build -t agent-portfolio:latest .
docker run --rm -p 8000:8000 --env-file .env agent-portfolio:latest
```

镜像以非 root（UID 10001）运行，带 `HEALTHCHECK` 与 30s 优雅停机。
Kubernetes 示例见 [k8s/README.md](k8s/README.md)：包含 probes、resources、只读根文件系统、
`securityContext`、`preStop` 与 Alembic 迁移 Job。上线前先执行迁移，再滚动更新应用。

## 文档

- [docs/roadmap.md](docs/roadmap.md)：3 周实施计划与目标架构
- [docs/requirements.md](docs/requirements.md)：业务需求与评测种子
