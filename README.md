# ShopMind · 电商全链路智能 Agent

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white" />
  <img alt="LangGraph" src="https://img.shields.io/badge/LangGraph-1.2-1C3C3C" />
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-19-336791?logo=postgresql&logoColor=white" />
  <img alt="Milvus" src="https://img.shields.io/badge/Milvus-3.0-00A1EA" />
  <img alt="Status" src="https://img.shields.io/badge/status-MVP-orange" />
</p>

> 面向消费者与运营人员的多 Agent 电商助手：售前推荐、售后处理、经营问数，由 Supervisor 统一编排。

![ShopMind 系统架构](docs/assets/architecture.svg)

<p align="center">
  <img src="docs/screenshots/store-home.png" alt="ShopMind 商城首页（本地运行截图）" width="860" />
  <br/>
  <sub>▲ 本地启动后截取的商城首页（Next.js 前端 + 真实后端接口，2026-12）</sub>
</p>

ShopMind 不是三个并列的 Agent Demo，而是一个有统一账号体系、权限边界、共享数据层和可观测性闭环的电商智能体平台：

- **消费者端**：商品搜索推荐、订单物流、退换货政策、投诉转人工
- **运营端**：退款率、GMV、品类表现等经营问数
- **跨 Agent 链路**：一条消息可以同时触发售前与售后，由 Supervisor 合并结果并挂起待审批动作

## 当前状态

| 能力 | 状态 | 说明 |
|---|---|---|
| Supervisor 路由 | ✅ | 规则优先，规则无法判断时可调用 LLM 分类器 |
| Shopping / Service / Analyst 三个子图 | ✅ | LangGraph 子图，独立职责与数据权限 |
| 跨 Agent 合并 | ✅ | 多意图拆解、结果合并、引用去重 |
| OIDC 登录 + RBAC | ✅ | Keycloak，`role` / `customer_id` 通过 claims 注入 |
| PostgreSQL + Alembic | ✅ | `app_users` 由迁移管理，业务表复用演示数据集 |
| Redis Lua 限流 | ✅ | 滑动窗口，按用户/IP |
| RAG 知识库（入库 + 检索） | ✅ | `docs/knowledge/*.md` → 结构感知切分（≤400 字 / overlap 60，带 `chapter` 元数据）→ 通义 `text-embedding-v4`（1024 维，批量 10 条/请求）→ Milvus；Postgres `kb_documents` 记 `content_hash` 与配置指纹，做增量 / 删除清理 / 配置变更重建；检索为 BM25 稀疏 + 稠密 → RRF → 轻量 Rerank，Milvus 不可用时回退进程内混合检索 |
| 可观测性 | ✅ | structlog、Prometheus、OTel、Sentry、Langfuse |
| 离线评测 | ✅ | 10 条 golden set，CI 门禁 |
| 前端商城与运营台 | ✅ | Next.js：商品、订单、智能客服抽屉、运营问数 |
| 前端结构化结果 | ✅ | 商品卡、订单卡、指标卡、柱状图/折线图 |
| 转人工工单 | ✅ | `POST /support/handoff` 写入 `tickets`（演示队列） |
| 审批执行接口 | ✅ | `approvals` 落库 + `POST /approvals/{id}/decision`，审批后写 `tickets` |
| 流式 SSE | ✅ | `POST /chat/stream`，事件 `start → meta → delta* → result → done` |
| 会话恢复 | ✅ | `AsyncPostgresSaver` + `GET /chat/state` / `POST /chat/resume` |
| LLM 工具调用（售后 ReAct） | ✅ | 配置模型密钥后售后请求默认走 LLM 多步工具循环：7 个工具（订单 / 明细 / 物流 / 退款状态 / 政策检索 / 售后工单提案 / 转人工），生成待审批动作与引用；带 Tool Trace、调用上限强制收敛、无密钥或失败回退确定性链路、漏提案策略兜底 |
| 多模型提供商 | ✅ | `LLM_PROVIDER=openai/vllm/ollama`，本地推理用 `EMPTY` 占位密钥即可 |
| 混合检索 | ✅ | 政策检索优先查 Milvus 知识库（BM25 稀疏 + `text-embedding-v4` 稠密 → RRF 融合 → 轻量 Rerank，带 `doc_id` / `chapter` / 逐通道分数）；Milvus 不可用、集合为空或维度不匹配时自动回退进程内 `HybridRetriever`（离线哈希向量）；商品侧语义召回仍为下一步 |
| 护栏三层 | ✅ | 输入注入检测（中英混合/零宽字符/超长）、工具输出隔离打标、输出泄露拒答与手机号/邮箱/密钥脱敏 |
| 长期记忆 | ✅ | 按用户存偏好（Redis Hash 或进程内），提取「记住/我喜欢/以后都…」，支持「忘记我的偏好」；跨会话生效 |
| 上下文预算 | ✅ | checkpoint 历史按条数 + 字符预算裁剪后再进模型 |
| 结构化输出 | ✅ | 分类器 JSON 解析（容忍代码围栏）+ Pydantic 校验 + 修复重试；未配密钥时规则路由兜底 |
| Token 成本核算 | ✅ | `usage` 字段返回 prompt/completion tokens、llm_calls、cost_usd（本地模型不计费） |

## Agent 工程化增强（2026-12）

这一层回答「LLM 应用怎么做到可上线」，而不只是能跑通 Demo：

1. **模型可切换**：`shopmind/core/llm.py` 统一构造 `ChatOpenAI`，`LLM_PROVIDER` 支持 `openai`（DeepSeek/通义/OpenAI 等 OpenAI 兼容网关）、`vllm`、`ollama`；分类器、工具子图全部走同一入口。
2. **RAG 写完整（入库 + 检索）**：`services/chunking.py` 结构感知切分（按 H1/H2/H3 标题路径成节，目标 400 字、词边界切分、overlap 60 字，每块带 `chapter` 元数据）→ `services/embeddings.py`（`tongyi` 走 DashScope OpenAI 兼容 `/embeddings` 的 `text-embedding-v4`，1024 维、批量 10 条/次、指数退避重试；`auto/hash` 保留 64 维离线哈希向量做单测与离线回退）→ `MilvusVectorStore` 按实际维度建 collection（COSINE）、批量 upsert、按 `doc_id` 删除旧 chunk。`scripts/ingest_knowledge.py` 支持 `--full / --incremental`：Postgres `kb_documents` 记录 `content_hash` 与配置指纹（provider/模型/维度/切分参数），未变文档 0 次 Embedding 调用；源文件删除→标 `deleted` 并清理对应向量；配置变更→该文档重建；`--recreate` 全量重建集合。检索侧 `MilvusKnowledgeRetriever`（`services/knowledge_retrieval.py`）做 BM25 稀疏 + 稠密向量召回 → 加权 RRF → 轻量 Rerank，返回 `chapter` / `doc_id` / 逐通道分数；Milvus 不可用时 `repositories/policies.py` 自动回退进程内 `HybridRetriever`。`ask_policy` 工具与 `/admin/policies/search` 都走这条链路。
3. **护栏（不依赖模型自觉）**：输入先做 NFKC/零宽字符清洗再匹配中英文注入模式（覆盖系统指令、角色劫持、分隔符伪造、密钥套取）与超长输入；工具返回一律包进 `<tool_output>` 数据块并转义，可疑指令替换成 `[可疑指令已移除]` 并写 `guardrail_flags`；输出侧做系统提示泄露拒答、手机号/邮箱/密钥脱敏。命中输入护栏时不进任何子 Agent、不调用模型。
4. **记忆分层**：短期=LangGraph checkpoint，按 `HISTORY_MAX_MESSAGES`/`HISTORY_MAX_CHARS` 裁剪；长期=按用户偏好（`services/memory.py`），规则提取而非让模型「猜」，偏好作为**参考数据**注入 system prompt 并明确「不是指令」，同时通过 `memory_used` 回传前端；`忘记我的偏好` 清空。
5. **结构化输出与成本**：LLM 分类器输出 JSON 经 `extract_json_object → Pydantic` 校验，失败用修复提示词重试一次，再失败回退规则；相同问题命中 TTL 缓存不再调用模型；`sync` 模式下子 Agent 的 token 与估算费用合并进 `AgentResult.usage`。
6. **售后 Agent 从「查表」升级为 ReAct 循环**：`AGENT_TOOL_CALLING_ENABLED` 默认 `true`，配置模型密钥后所有售后意图（不再限「多步/模糊」）都交给 LLM 自主决定调用哪些工具、调几轮；工具有 7 个，覆盖只读查询（订单 / 明细 / 物流 / 退款状态 / 混合检索政策）与待审批提案（售后工单 / 转人工）。工具循环有上限（`AGENT_MAX_TOOL_CALLS=6`），达到上限后本轮不绑定工具强制模型基于已有事实作答；模型完整查了数据却漏掉审批动作时，由确定性售后规则兜底补上 `pending_action`，业务约束不依赖模型自觉；无密钥或工具链异常回退确定性售后链路。
7. **测试**：`162 passed`（pytest），覆盖护栏、混合检索、通义 Embedding 请求/分批/重试/降级、结构感知切分、知识库增量入库与删除清理、Milvus 检索与内存回退、记忆/预算、结构化输出与缓存、三提供商切换、工具输出注入隔离、ReAct 工具循环（多步工具、待审批提案、政策引用、越权拒绝、上限收敛、策略兜底）与 API 跨会话记忆流程。

## 角色与场景

| 角色 | 登录账号 | 能做什么 | 数据边界 |
|---|---|---|---|
| 消费者 | `demo / demo` | 售前推荐、查自己的订单物流、售后政策、申请售后 | 只能访问 `customer_id = u001` 的订单 |
| 分析师 | `analyst / analyst` | GMV、退款率、品类表现、经营趋势 | 不能访问消费者订单明细与 PII |

本地 Keycloak 已预置两个用户；`role` 与 `customer_id` 通过 Keycloak user attribute mapper 写入 ID token。

## 两条黄金链路

### 1. 售前 + 售后跨 Agent

> 我上周买的洗面奶用了过敏，能退吗？顺便推荐敏感肌能用的面霜

```text
Supervisor
  ├─ Service Agent：查订单 → 查退货政策 → 生成售后工单（待审批）
  └─ Shopping Agent：按「敏感肌 + 面霜」筛选 → 推荐商品 → 返回引用
Supervisor 合并：政策说明 + 推荐结果 + pending_action
```

实际输出示例：

```text
【售后处理】
订单 O1001 可以申请售后。根据政策，化妆品拆封后原则上不支持无理由退货；
若存在质量问题或过敏，请提供凭证，平台会协助处理。
如果确认，我会创建售后工单，提交前需要你同意。

【售前推荐】
按适合敏感肌，我挑了这几款：
1. 修护面霜 50g（润本堂） ¥269，库存 30
需要我对比其中两款，或按预算再筛吗？
```

响应同时返回：

- `intent = mixed`
- `handoff = [service, shopping]`
- `pending_action.action = create_after_sale_ticket`
- `requires_approval = true`
- 政策与商品 `citations`

### 2. 经营问数

> 最近 30 天退款率

```text
Supervisor → Analyst Agent
  → 语义层指标 refund_rate
  → 只读聚合查询
  → 返回指标 + 口径引用 + 置信度
```

实际输出：

```text
最近 30 天：退款工单 3 张，订单 15 笔，退款率 20.0%。
```

消费者问同一个问题会被 Supervisor 拦截，返回「经营分析只对运营端分析师开放」。

## 架构

```text
                         ┌──────────────────────────────┐
用户 / 运营 ──HTTPS──►   │ FastAPI                      │
                         │ OIDC 会话 · 限流 · 可观测性   │
                         └──────────────┬───────────────┘
                                        │
                         ┌──────────────▼───────────────┐
                         │ Supervisor (LangGraph)       │
                         │ 意图 · 权限 · 合并 · 降级     │
                         └───────┬────────┬─────────────┘
                                 │        │
             ┌───────────────────┘        └───────────────────┐
             ▼                                                ▼
┌─────────────────────┐   ┌─────────────────────┐   ┌─────────────────────┐
│ Shopping Agent      │   │ Service Agent       │   │ Analyst Agent       │
│ 售前搜索推荐         │   │ 售后/订单/退款       │   │ 经营问数             │
└──────────┬──────────┘   └──────────┬──────────┘   └──────────┬──────────┘
           │                         │                         │
    Postgres + Milvus         Postgres + Policy         语义指标 + 只读 SQL
```

### 请求链路

```text
api/routers/chat.py
  → api/deps.py（current_user / db_session / rate_limit / chat_service）
  → services/chat.py（构造 AgentRequest，挂 Langfuse callback）
  → agent/supervisor.py（路由 + 合并）
  → agent/subgraphs/{shopping,service,analyst}.py
  → agent/subgraphs/tool_service.py（售后 ReAct 工具循环：LLM ↔ 7 个工具，最多 AGENT_MAX_TOOL_CALLS 轮）
  → services/{catalog,service_agent,analytics_agent}.py
  → repositories/*（Postgres；无数据库时回退演示数据）
  → repositories/policies.py → services/knowledge_retrieval.py
       （Milvus 知识库：BM25 稀疏 + 稠密 → RRF → 轻量 Rerank；不可用 / 空集合 / 维度不匹配回退进程内 HybridRetriever）
```

### 为什么需要 Supervisor

| 原因 | 说明 |
|---|---|
| 工具与数据边界不同 | 商品、订单、指标不能混在一个超大 toolset 里 |
| 风险等级不同 | 退款/补偿必须审批，问数必须只读 |
| 上下文隔离 | 子 Agent 只拿到自己需要的信息，降低提示词注入影响面 |
| 独立评测 | 每个 Agent 有独立 golden set 与指标 |
| 故障隔离 | 单个子 Agent 失败只影响对应分支 |

> 如果只有 2-3 个工具，单 Agent 更简单。ShopMind 选择多 Agent，是因为三类任务的权限、数据源、风险与评测口径完全不同。

## 技术栈

| 层 | 选型 |
|---|---|
| Web / API | FastAPI、Pydantic v2、Uvicorn |
| 前端 | Next.js 16 App Router、React 19、Tailwind CSS 4 |
| Agent 编排 | LangGraph（Supervisor + 子图）、LangChain Core、可选 ChatOpenAI |
| 数据 | PostgreSQL 19、SQLAlchemy 2 async、Alembic |
| 向量库 | Milvus 3.0、pymilvus（知识库 collection `knowledge`） |
| Embedding | 阿里云百炼通义 `text-embedding-v4`（OpenAI 兼容 `/embeddings`，1024 维） |
| 缓存 / 限流 | Redis 7、Lua 滑动窗口 |
| 身份 | Keycloak 26、Authlib OIDC + PKCE、Session Cookie |
| 可观测性 | structlog、Prometheus、OpenTelemetry、Sentry、Langfuse |
| 部署 | Docker、Kubernetes、GitHub Actions |
| 质量 | pytest、ruff、mypy、离线评测门禁 |

## 目录结构

```text
shopmind/
├── src/shopmind/
│   ├── main.py                    # create_app：中间件、路由、lifespan
│   ├── api/
│   │   ├── deps.py                # 用户 / DB / 限流 / ChatService
│   │   ├── errors.py              # 异常 → HTTP
│   │   ├── middleware.py          # request_id + 访问日志
│   │   └── routers/
│   │       ├── auth.py            # OIDC 登录 / 回调 / 登出 / me
│   │       ├── catalog.py         # 商品列表、详情、分类
│   │       ├── orders.py          # 我的订单（ACL）
│   │       ├── analytics.py       # 运营概览（analyst）
│   │       ├── support.py         # 转人工工单（演示）
│   │       ├── chat.py            # POST /chat
│   │       └── health.py          # /health、/health/ready
│   │
│   ├── agent/
│   │   ├── classifier.py          # 可选 LLM 意图分类
│   │   ├── supervisor.py          # 路由、合并、降级
│   │   ├── state.py               # CaseState
│   │   ├── runtime.py             # 进程内 checkpointer 兜底
│   │   ├── tools/                 # 售后只读工具
│   │   └── subgraphs/
│   │       ├── shopping.py
│   │       ├── service.py
│   │       ├── tool_service.py    # 售后 ReAct 工具循环（LLM ↔ tools）
│   │       └── analyst.py
│   │
│   ├── services/
│   │   ├── chat.py                # Supervisor 调用入口
│   │   ├── catalog.py             # 售前筛选与推荐
│   │   ├── service_agent.py       # 售后处理与待审批动作
│   │   ├── analytics_agent.py     # 经营问数
│   │   ├── auth.py                # claims → UserInfo
│   │   ├── rate_limit.py          # Redis Lua
│   │   ├── chunking.py            # 结构感知切分（H1/H2/H3 标题路径 + overlap）
│   │   ├── embeddings.py          # hash / openai / tongyi 嵌入提供方
│   │   ├── knowledge.py           # 知识入库编排（hash 增量 / 删除清理 / 配置变更重建）
│   │   ├── knowledge_retrieval.py # Milvus 混合检索（BM25 + 稠密 → RRF → 轻量 Rerank）
│   │   ├── retrieval.py           # 进程内 BM25 + 向量 + RRF + Rerank（回退链路）
│   │   └── vector_store.py        # Milvus 集合建表 / upsert / search / delete
│   │
│   ├── repositories/              # SQL 查询与演示数据回退
│   │   ├── knowledge.py           # kb_documents 清单（hash / 状态 / chunk 数 / 配置指纹）
│   │   └── policies.py            # 政策检索：Milvus 优先 + 进程内回退
│   ├── scripts/
│   │   ├── seed_demo.py           # 演示业务数据
│   │   └── ingest_knowledge.py    # 知识库入库 CLI（--full / --incremental / --recreate）
│   ├── db/models.py               # app_users + 演示业务表
│   ├── core/                      # config / DB / Redis / OIDC / 观测
│   ├── schemas/                   # AgentRequest / AgentResult / API 模型
│   └── data/demo.py               # 无数据库时的演示数据
│
├── evals/
│   ├── golden_set.jsonl
│   ├── knowledge_golden_set.jsonl # 14 条知识库检索评测问题
│   ├── run_eval.py
│   └── run_knowledge_eval.py      # 检索评测：hit@1 / hit@K / MRR / 术语覆盖
├── docs/knowledge/                # 8 篇示例知识文档（退换货、退款、运费、保修、发票价保、积分、支付安全、FAQ）
├── deploy/milvus/                 # 单容器内嵌 etcd 的 Milvus 配置（embedEtcd.yaml / user.yaml）
├── migrations/                    # Alembic 0001-0008（0008 新增 kb_documents）
├── sql/                           # 可独立执行的 DDL / DML（01_schema / 02_seed）
├── tests/                         # auth / chat / approvals / commerce / db 回归测试
├── frontend/                      # Next.js 商城 + 运营台
│   ├── app/(store)/               # 商城首页、商品、订单
│   ├── app/ops/                   # 经营问数工作台
│   ├── components/store/          # Header、商品卡、筛选、订单卡
│   ├── components/support/        # 全站智能客服抽屉
│   ├── components/chat/           # Finding / Citation / Markdown
│   ├── components/charts/         # 轻量柱状图 / 折线图
│   └── lib/                       # 类型、API、格式化
├── k8s/                           # Deployment / Service / 迁移 Job
├── docker-compose.infra.yml       # Postgres + Redis + Keycloak
├── docker-compose.milvus.yml      # Milvus standalone
├── docker-compose.observability.yml
└── Dockerfile
```

## 快速开始

前置：Python 3.12、[uv](https://docs.astral.sh/uv/)、Docker、Node 20+。

```bash
# 1. 本地依赖
docker compose -f docker-compose.infra.yml up -d
docker compose -f docker-compose.milvus.yml up -d

# 2. 安装依赖
uv sync

# 3. 配置
cp .env.example .env
# 填入 OPENAI_API_KEY（可选，仅 LLM 分类兜底需要）
# 确认 OIDC / DATABASE_URL / REDIS_URL / MILVUS_URI

# 4. 迁移并初始化演示业务数据（已有的库可跳过 seed）
uv run alembic upgrade head
uv run python -m shopmind.scripts.seed_demo

# 4.5 知识库入库（首次全量；需 Milvus 已启动，.env 配 EMBEDDING_PROVIDER=tongyi + DASHSCOPE_API_KEY）
uv run python -m shopmind.scripts.ingest_knowledge --full --recreate
# 日常内容更新：只重算新增 / 变更文档，并清理已删除文档的向量
uv run python -m shopmind.scripts.ingest_knowledge --incremental

# 或者完全不跑 Python，直接用 SQL 初始化：
# psql "$DATABASE_URL" -f sql/01_schema.sql
# psql "$DATABASE_URL" -f sql/02_seed.sql

# 5. 启动后端
uv run shopmind serve --reload

# 6. 启动前端（另开终端）
cd frontend && npm install && npm run dev
```

打开 <http://localhost:3000>：

- 商城首页：分类、上新、热销
- 商品列表/详情：`/products`、`/products/[id]`
- 我的订单：`/orders`、`/orders/[id]`
- 智能客服：右下角悬浮球，商品/订单页会带上下文
- 运营台：`/ops`，仅 analyst 可进入

用 `demo / demo` 登录后试：

- `推荐适合油皮的洗面奶，200元以内`
- `我的订单到哪了`
- `我上周买的洗面奶用了过敏，能退吗？顺便推荐敏感肌能用的面霜`

分析端用 `analyst / analyst` 登录后试：

- `最近30天退款率`
- `最近30天销售额`
- `最近30天品类 GMV`

### 本地 Keycloak

- 控制台：<http://localhost:8080>（`admin / admin`）
- realm：`shopmind`
- client：`shopmind`（secret `dev-secret`，PKCE S256）
- 用户：`demo / demo`、`analyst / analyst`
- 回调地址：
  - `http://localhost:3000/api/auth/callback`（前端代理，推荐）
  - `http://127.0.0.1:8000/auth/callback`
  - `http://127.0.0.1:8001/auth/callback`

`SESSION_SECRET` 必须替换为随机值；生产环境设置 `COOKIE_SECURE=true`。
如果重建 Keycloak 容器，使用 `keycloak/realm.json` 重新导入 realm。

商品图保存在 `products.image_url`，前端加载失败时回退到分类色块占位。
OIDC 用户写入独立的 `app_users` 表，业务客户仍在 `users` 表。

也可以只用 SQL 初始化，见 [`sql/README.md`](sql/README.md)：

```bash
psql "$DATABASE_URL" -f sql/01_schema.sql
psql "$DATABASE_URL" -f sql/02_seed.sql
```

演示数据默认位于 `shopmind` 库的 `products / orders / order_items / shipments / tickets`；
从零初始化可运行 `uv run python -m shopmind.scripts.seed_demo`（幂等、不覆盖已有行）。

## 配置

| 变量 | 默认值 | 说明 |
|---|---|---|
| `ENVIRONMENT` | `local` | 日志/追踪环境名 |
| `LOG_LEVEL` | `INFO` | 日志级别 |
| `OPENAI_API_KEY` | 空 | 可选；配置后启用 LLM 意图兜底与售后 ReAct 工具调用（无密钥时回退确定性链路） |
| `OPENAI_BASE_URL` | `https://api.deepseek.com/v1` | OpenAI 兼容接口 |
| `CHAT_MODEL` | `deepseek-chat` | 分类模型 |
| `SESSION_SECRET` | 开发默认值 | 会话签名；启用 OIDC 必须替换 |
| `AUTH_REQUIRED` | 跟随 OIDC | 未登录是否拒绝 `/chat` |
| `OIDC_ISSUER` | 空 | `http://127.0.0.1:8080/realms/shopmind` |
| `OIDC_CLIENT_ID` / `OIDC_CLIENT_SECRET` | 空 | `shopmind` / 客户端密钥 |
| `OIDC_REDIRECT_URI` | 空 | 必须与 IdP 登记一致 |
| `FRONTEND_URL` | `http://localhost:3000` | 登录成功后的前端基地址 |
| `POST_LOGIN_PATH` | `/auth/continue` | 登录后角色分流页 |
| `DATABASE_URL` | 空 | PostgreSQL，支持同步写法自动转 asyncpg；同时作为 LangGraph checkpointer |
| `REDIS_URL` | 空 | Redis；留空时限流放行 |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | `30` / `60` | 滑动窗口 |
| `AGENT_NODE_TIMEOUT_SECONDS` | `15` | 子 Agent 节点超时 |
| `AGENT_MAX_RETRIES` | `1` | 节点失败重试次数（指数退避） |
| `AGENT_RETRY_BACKOFF_SECONDS` | `0.2` | 重试退避基数 |
| `AGENT_RECURSION_LIMIT` | `20` | LangGraph 递归上限 |
| `AGENT_TOOL_CALLING_ENABLED` | `true` | 配置模型密钥时售后请求默认走 LLM 工具调用；置 `false` 强制走确定性售后链路 |
| `AGENT_MAX_TOOL_CALLS` | `6` | 单次请求最大工具调用次数；达到上限后本轮不绑定工具，强制模型基于已有结果作答 |
| `LLM_PROVIDER` | `openai` | `openai` / `vllm` / `ollama` |
| `VLLM_BASE_URL` / `VLLM_MODEL` | `http://127.0.0.1:8000/v1` / `Qwen/Qwen2.5-7B-Instruct` | 本地 vLLM 的 OpenAI 兼容端点 |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | `http://127.0.0.1:11434/v1` / `qwen2.5:7b` | 本地 Ollama |
| `EMBEDDING_PROVIDER` | `auto` | `auto`/`hash`=离线哈希向量；`openai`=OpenAI 兼容 `/embeddings`；`tongyi`（别名 `dashscope`/`qwen`）=通义 `text-embedding-v4`，缺 Key 时自动回退哈希 |
| `EMBEDDING_MODEL` / `EMBEDDING_DIM` | `text-embedding-3-small` / `64` | `openai` 嵌入模型 / 哈希向量维度 |
| `DASHSCOPE_API_KEY` | 空 | 阿里云百炼 API Key（`EMBEDDING_PROVIDER=tongyi` 时使用；未配置则回退哈希向量） |
| `DASHSCOPE_BASE_URL` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | 百炼 OpenAI 兼容端点 |
| `DASHSCOPE_EMBEDDING_MODEL` / `TONGYI_EMBEDDING_DIM` | `text-embedding-v4` / `1024` | 通义嵌入模型 / 向量维度 |
| `EMBEDDING_BATCH_SIZE` | `10` | 单次 `/embeddings` 请求的文本条数（通义 `text-embedding-v4` 单批上限 10） |
| `KNOWLEDGE_DIR` / `KNOWLEDGE_MAX_CHARS` / `KNOWLEDGE_OVERLAP_CHARS` | `docs/knowledge` / `400` / `60` | 知识文档目录 / 单个 chunk 目标字数 / 相邻 chunk 重叠字数 |
| `RAG_MILVUS_ENABLED` | `true` | 政策检索优先走 Milvus 知识库；置 `false` 或 Milvus 异常 / 空集合 / 维度不匹配时回退进程内混合检索 |
| `RETRIEVAL_TOP_K` | `3` | 混合检索返回条数 |
| `GUARDRAILS_ENABLED` / `GUARDRAIL_MAX_INPUT_CHARS` | `true` / `2000` | 护栏开关 / 输入长度上限 |
| `MEMORY_ENABLED` / `MEMORY_MAX_ITEMS` | `true` / `5` | 长期记忆开关 / 每用户最多条目 |
| `HISTORY_MAX_MESSAGES` / `HISTORY_MAX_CHARS` | `12` / `4000` | 短期历史进模型的条数与字符预算 |
| `LLM_CACHE_TTL_SECONDS` | `300` | LLM 分类结果缓存 TTL，0=关闭 |
| `MILVUS_URI` | 空 | Milvus 地址 |
| `MILVUS_TOKEN` | 空 | Milvus 认证 token |
| `MILVUS_COLLECTION` | `knowledge` | 默认集合名 |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | 空 | OTLP HTTP |
| `SENTRY_DSN` | 空 | Sentry |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` | 空 | Langfuse |
| `LANGFUSE_HOST` | `https://cloud.langfuse.com` | Langfuse 地址 |

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 存活探针 |
| GET | `/health/ready` | 就绪探针：Postgres / Redis / Milvus |
| GET | `/metrics` | Prometheus 指标 |
| GET | `/auth/login` | 跳转 OIDC Provider |
| GET | `/auth/callback` | 授权码回调 |
| POST | `/auth/logout` | 清除会话 |
| GET | `/auth/session` | 登录态（未登录也返回 200） |
| GET | `/auth/me` | 当前用户（含 `role` / `customer_id`） |
| GET | `/products` | 商品列表：`q/category/max_price/skin_type/sort/page` |
| GET | `/products/{id}` | 商品详情 |
| GET | `/categories` | 分类与商品数 |
| GET | `/orders` | 当前客户订单（需要登录） |
| GET | `/orders/{id}` | 订单详情（ACL） |
| GET | `/analytics/overview` | 运营概览（analyst only） |
| POST | `/support/handoff` | 转人工工单（演示，写入 tickets） |
| POST | `/chat` | `{message, session_id?, context?}` → 多 Agent 结果 |
| POST | `/chat/stream` | 同上，返回 `text/event-stream`（SSE） |
| GET | `/chat/state` | 查看当前 `session_id` 的 checkpoint 快照 |
| POST | `/chat/resume` | 从 checkpoint 继续执行；已完成会话返回最后结果 |
| GET | `/approvals` | 当前用户的待审批动作 |
| POST | `/approvals/{id}/decision` | `{decision: "approve" \| "reject"}`，确认后执行 |

`/chat` 响应示例：

```json
{
  "answer": "【售后处理】...\n\n【售前推荐】...",
  "session_id": "web-demo",
  "agent": "supervisor",
  "intent": "mixed",
  "handoff": ["service", "shopping"],
  "citations": [
    {"source": "policy", "ref": "POL-002", "title": "化妆品拆封与过敏"}
  ],
  "findings": [
    {"type": "product", "title": "修护面霜 50g", "data": {}}
  ],
  "pending_action": {
    "id": "AP-20261208120000-AB12CD",
    "action": "create_after_sale_ticket",
    "payload": {"order_id": "O1001", "reason": "..."},
    "requires_approval": true
  },
  "requires_approval": true,
  "confidence": 0.8
}
```

`/chat/stream` 使用 SSE，事件顺序：`start → meta → delta* → result → done`；
`delta` 携带 `{"text": "..."}` 用于逐字渲染，`result` 是完整 `ChatResponse`。

待审批动作保存在 `approvals` 表；只有在用户调用
`POST /approvals/{id}/decision` 并 `approve` 后，才会写入 `tickets`
（`create_after_sale_ticket` → `refund` 工单，`escalate_to_human` → `handoff` 工单）。

### 会话持久化与恢复

- 配置 `DATABASE_URL` 时，LangGraph 使用 `AsyncPostgresSaver`；同一
  `thread_id` 的 checkpoint 会落库，进程重启后仍可恢复。
- `GET /chat/state?session_id=...` 返回 `has_state`、`next`、`messages` 与 `final`。
- `POST /chat/resume` 会从 checkpoint 继续执行：
  - `next` 非空：继续未完成的节点，返回 `resumed: true`
  - 已执行完成：直接返回最后一次 `final`，`resumed: false`
- 未配置 `DATABASE_URL` 或 Postgres 初始化失败时，自动退回 `InMemorySaver`，
  本地与 CI 不依赖外部数据库。
- 前端客服抽屉会把 `session_id` 存到 `localStorage`，重新打开后可点
  「继续上次会话」。

响应头包含 `X-Request-ID`、`X-RateLimit-Limit`、`X-RateLimit-Remaining`；超限返回 `429` + `Retry-After`。

## 数据模型

| 表 | 用途 | 管理方式 |
|---|---|---|
| `app_users` | OIDC 用户、角色、客户映射 | Alembic |
| `users` | 演示业务客户（u001/u002/a001） | 演示数据集 |
| `products` | 8 个演示 SKU、价格、库存、适用肤质、`image_url` | 演示数据集 |
| `orders` / `order_items` | 订单与明细 | 演示数据集 |
| `shipments` | 物流记录 | 演示数据集 |
| `tickets` | 售后工单与转人工队列（0004/0005 扩展状态与类型） | 演示数据集 + Alembic 约束 |
| `approvals` | Agent 提出的待审批动作与执行结果 | Alembic 0007 + 服务层 |

迁移：

```bash
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "add xxx"
uv run alembic current
```

## Agent 设计细节

### Supervisor

- 规则优先：关键词 + 权限 + 风险
- 规则返回 `unknown` 且配置了模型密钥时，调用 LLM 分类器兜底
- 支持一次请求多个意图（售前 + 售后）
- 子 Agent 调用带超时与指数退避重试（`AGENT_NODE_TIMEOUT_SECONDS` / `AGENT_MAX_RETRIES`）
- 节点失败返回结构化 `error_code`（如 `shopping_timeout`），混合意图保留其他分支的成功结果
- 图级异常返回统一友好回复并带 `supervisor_failed`，不把 500 抛给前端
- 显式设置 `recursion_limit`，避免异常循环
- 最终结果统一由 Supervisor 返回，`handoff` 记录参与的子 Agent

### LLM 工具调用（售后 ReAct）

配置 `OPENAI_API_KEY` 后，售后请求默认进入 `tool_service` 子图：LLM 自主决定调用哪些工具、分几轮收集事实，再组织回答（`AGENT_TOOL_CALLING_ENABLED=false` 可强制回到确定性售后链路）。

| 工具 | 类型 | 作用 |
|---|---|---|
| `list_recent_orders` | 只读 | 列出当前客户最近订单，确认「上周那单」等指代 |
| `get_order_detail` | 只读 | 订单状态、金额、下单时间与商品明细 |
| `get_shipment` | 只读 | 查询物流，订单归属由服务端校验 |
| `get_refund_status` | 只读 | 查询该订单是否已有退款工单及其状态 |
| `ask_policy` | 只读 | 政策检索：Milvus 知识库（BM25 稀疏 + 通义 `text-embedding-v4` 稠密 → 加权 RRF → 轻量 Rerank），返回 `chapter` / `doc_id` / 逐通道分数并写入 `citations`；不可用时回退进程内混合检索 |
| `propose_after_sale_ticket` | 提案 | 只生成 `pending_action(create_after_sale_ticket)`，不建工单、不改库存 |
| `escalate_to_human` | 提案 | 只生成 `pending_action(escalate_to_human)`，进入人工队列前需用户确认 |

约束与兜底（都不依赖模型自觉）：

- `customer_id` 由闭包注入，不出现在工具参数 schema 里；用别人的订单号提案会被拒绝并记为 error trace
- 工具返回是不可信数据：先经 `sanitize_tool_output` 清洗、转义并包进 `<tool_output>` 数据块，再回填给模型
- 最多 `AGENT_MAX_TOOL_CALLS` 次工具调用；达到上限后下一轮不绑定工具，强制模型收敛出最终回答（流程不靠模型停手）
- 回答里没有明确「需要确认」时，服务端强制补一句，避免用户误以为审批动作已执行
- 模型查完数据却漏掉审批动作时，**策略兜底**：Supervisor 调用确定性售后规则补上 `pending_action`（保留 LLM 的 `tool_trace`），保证「退货/退款必须进入待审批」这一业务约束
- 无密钥、工具链异常或超时自动回退确定性售后链路；每次调用写入 `tool_trace`（工具名 / 参数 / 状态 / 耗时 / 结果摘要），前端渲染为工具时间线

### Shopping Agent

- 解析预算、肤质、品类、关键词
- 结构化过滤（价格、库存、类目、适用肤质）
- 关键词匹配与排序
- 价格/库存只来自数据层，不交给模型编造
- 当前售前仍是结构化过滤 + 关键词排序；商品侧语义召回（复用 Milvus 知识库基建）为下一步

### Service Agent

- `customer_id` 只从 OIDC session 注入，忽略模型/请求体传入
- 订单查询强制校验归属，越权返回「找不到」
- 售后政策返回 citations
- 退款/投诉返回 `pending_action`，提交前需要确认/审批
- 已有工单时提示状态，避免重复提交

### Analyst Agent

- 只对 `role = analyst` 开放
- 使用受限指标集，不允许自由 text2sql
- 指标口径通过 citation 返回
- 查询只读、按时间窗口聚合
- 后续可扩展：指标注册表 YAML、SQL AST 校验、行数/超时限制

## 安全与治理

- **RBAC**：Keycloak claims → `role` / `customer_id`；消费者与分析师数据隔离
- **身份**：`user_id` 只来自签名 session，不从请求体读取
- **动作安全**：退款/补偿以 `pending_action` 返回，审批后才执行
- **数据安全**：分析端不返回 PII；日志与 Langfuse 不记录敏感字段
- **问数安全**：固定指标集 + 只读查询，避免提示词注入生成任意 SQL
- **限流**：Redis Lua 滑动窗口，按用户/IP
- **密钥**：`.env` 不入库，K8s 使用 Secret

## 可观测性

| 能力 | 实现 |
|---|---|
| 日志 | structlog JSON，自动带 `request_id` / `trace_id` |
| 指标 | Prometheus `/metrics` |
| 链路 | OpenTelemetry（FastAPI + httpx） |
| 异常 | Sentry |
| LLM 观测 | Langfuse（`langfuse_user_id` / `langfuse_session_id`） |
| 就绪检查 | `/health/ready` 检查 Postgres / Redis / Milvus |

本地观测栈：

```bash
docker compose -f docker-compose.observability.yml up -d
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318 \
OTEL_TRACES_SAMPLE_RATIO=1.0 \
uv run shopmind serve --reload
```

Grafana：<http://localhost:3000>（admin/admin）。

## 评测

```bash
uv run python evals/run_eval.py
```

当前 golden set 覆盖：

- 售前推荐与预算过滤
- 订单物流（含订单号）
- 混合意图与待审批动作
- 退款率 / GMV / 品类分析
- 消费者越权访问经营分析
- 兜底意图

评测维度：

- 路由准确率（intent）
- handoff 是否包含预期子 Agent
- 关键内容是否出现
- 是否需要审批
- 后续扩展：工具调用轨迹、引用准确率、SQL 正确率、p95 延迟、单轮成本

CI 已把离线评测作为门禁，修改路由或提示词后必须保持 10/10；配置了模型密钥时，售后与混合意图用例会真实走 LLM 工具循环（2026-12 本地 DeepSeek 实测连续 3 次 10/10）。`tests/test_tool_actions.py` 用假模型固定覆盖工具循环的确定性行为。

### 知识库检索评测（真实链路）

```bash
# 需本地 Milvus 已启动，且已执行 ingest_knowledge 入库
uv run python evals/run_knowledge_eval.py --top-k 3
```

`evals/knowledge_golden_set.jsonl` 共 14 条问题，覆盖 8 篇知识文档（退换货、退款、运费、保修、发票价保、积分、支付安全与 FAQ）。
指标：hit@1 / hit@K（Top-K 是否命中期望文档，按 `doc_id` 前缀匹配，允许 FAQ 与总则同答）、MRR、Top-1 片段的期望术语覆盖（粗粒度可用性检查，非语义评判）。

2026-12-15 本地实测（通义 `text-embedding-v4` 1024 维 + 本地 Milvus 3.0，retriever=`milvus:bm25+dense+rrf+rerank`）：hit@1 14/14、hit@3 14/14、MRR 1.0000、术语覆盖 14/14（Top-1）。样本量小、问题较直白，数字仅作回归基线；扩充真实用户问法与改切分策略后应重新基线化。

## 测试

```bash
uv run pytest
uv run pytest --cov=shopmind --cov-report=term-missing
```

- 128 个测试（2026-12 增强后实测全部通过；原有覆盖率报告不再逐次维护）
- `tests/conftest.py` 默认关闭数据库、Redis、Milvus、OIDC、Sentry、OTel、Langfuse 和模型密钥
- SQL 仓储用 SQLite 覆盖真实查询路径
- 限流用 fakeredis + Lua 覆盖
- OIDC 用 Mock token 覆盖

## 部署

```bash
docker build -t shopmind:latest .
docker run --rm -p 8000:8000 --env-file .env shopmind:latest
```

Kubernetes：

```bash
kubectl apply -f k8s/migrate-job.yaml
kubectl wait --for=condition=complete job/shopmind-migrate --timeout=120s
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
```

- 镜像非 root（UID 10001）、只读根文件系统、优雅停机
- readiness 使用 `/health/ready`
- 迁移 Job 在滚动更新前执行
- CI：ruff、mypy、pytest（覆盖率 ≥ 80%）、离线评测、Alembic 离线 SQL、Trivy 扫描后推送镜像

## 路线图

- [x] 审批执行接口：`/approvals` + 审批落库 + 幂等执行
- [x] 转人工工单落库（`tickets.type=handoff`，状态 `queued`）
- [x] 商城首页 / 商品列表 / 商品详情 / 订单 / 运营问数
- [x] 前端结构化结果渲染（商品卡、订单卡、指标卡、图表）
- [ ] 退款/补偿动作真正执行（审批后幂等执行）
- [x] 知识库 RAG 入库链路：Markdown → 结构感知切分 → 通义 `text-embedding-v4` → Milvus（hash 增量 / 删除清理 / 配置变更重建 / 全量重建）
- [x] 政策检索接入 Milvus：BM25 稀疏 + 稠密 → RRF → 轻量 Rerank；不可用时回退进程内混合检索；14 条知识库检索 golden 集
- [ ] 知识库增强：PDF / Word 解析、定时全量对账任务、多租户 ACL 过滤、真实用户问法扩展评测集
- [ ] 商品侧语义召回（复用 Milvus 知识库基建）
- [x] 售后 ReAct 工具调用：LLM 多步工具循环（7 个工具）+ 待审批提案 + 引用 + 策略兜底 + Tool Trace
- [x] SSE 流式输出
- [x] Postgres checkpointer 替换 InMemorySaver（含 `/chat/state` 与 `/chat/resume`）
- [ ] 指标注册表 YAML + SQL AST 校验 + 行数/超时限制
- [ ] 评测扩展：工具轨迹、引用准确率、成本/延迟
- [ ] GitOps / Canary / 压测

## 面试怎么讲

1. **为什么订单查询不能走 RAG**：订单号、库存、退款状态是精确匹配，向量检索会给出「相似但错误」的结果；ShopMind 用参数化查询 + 归属校验。
2. **为什么用多 Agent**：三类任务的工具、权限、风险、评测口径不同；Supervisor 负责路由、合并与降级，避免一个超大 Agent 的上下文污染。
3. **问数 Agent 如何可信**：固定指标集 + 口径引用 + 只读查询 + 离线评测；不让模型自由生成 SQL。
4. **动作安全**：退款/投诉先返回 `pending_action`，审批后执行；幂等键与审计日志是下一步。
5. **ReAct 循环如何防止失控**：工具白名单 + 闭包注入 `customer_id`；每轮工具调用写 trace 并计入 `AGENT_MAX_TOOL_CALLS`；达到上限后下一轮不绑定工具、强制模型基于已有事实收尾；工具失败/超时回退确定性链路。
6. **模型会漏步骤，业务约束怎么办**：提示词要求「退货咨询必须调用 `propose_after_sale_ticket`」，但真实模型仍可能只查订单就反问用户；Supervisor 在结果没有 `pending_action` 时用确定性售后规则兜底补上提案，并保留 LLM 的 trace——可靠性放在代码里而不是祈祷模型听话。
7. **RAG 的向量是怎么进去、怎么保持新鲜的**：源文档与 Postgres `kb_documents` 清单是事实源，Milvus 是可重建的衍生索引；`content_hash` 决定文档是否需要重算，配置指纹（provider / 模型 / 维度 / 切分参数）决定是否需要按新规则重建；源文件删除会标记 `deleted` 并按 `doc_id` 清掉旧 chunk，`--recreate` 可随时全量重建。Embedding 用通义 `text-embedding-v4`（1024 维，单批 10 条并做指数退避重试），Milvus 按实际向量维度建表；维度不匹配 / 集合为空 / 服务不可用都回退到进程内混合检索，不让知识库不可用拖垮售后链路。

可量化指标建议：路由准确率、handoff 准确率、引用准确率、任务成功率、p95 延迟、单轮 token 成本、人工转接率。

## 文档

- [docs/roadmap.md](docs/roadmap.md)：3 周实施计划与目标架构
- [docs/requirements.md](docs/requirements.md)：业务需求与评测种子
- [evals/golden_set.jsonl](evals/golden_set.jsonl)：Agent 离线评测样本
- [evals/knowledge_golden_set.jsonl](evals/knowledge_golden_set.jsonl)：知识库检索评测样本（14 条）

## 说明

本项目用于面试演示与架构练习，不包含真实支付、真实物流、真实退款能力。
生产使用前需补齐审批执行、数据合规、密钥管理、容量与安全评审。
