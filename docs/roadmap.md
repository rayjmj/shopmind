# 电商智能客服 Agent · 3 周冲刺路线图

> 注：本文件是最初的三周冲刺计划，部分「不做」已被后续实现覆盖。
> 当前实现为 **ShopMind 多 Agent 架构**（Supervisor + 售前/售后/问数子图），
> 前端已扩展为商城 + 智能客服抽屉 + 运营问数工作台；细节以 [README](../README.md) 为准。

> 目标：做一个**面试可讲、指标可证**的电商客服 Agent。
> 侧重：Agent 应用工程（架构 / 工具 / 工程化），而非模型训练。
> 投入：约 60 小时（每周 20h）。

---

## 0. 一页摘要

| 项 | 内容 |
|---|---|
| 业务场景 | 电商客服：售前咨询、订单物流、退换货、投诉、兜底转人工 |
| 核心能力 | 意图路由 + 5 个业务工具 + 政策 RAG + 多轮记忆 + 高风险动作人工审批 |
| 技术栈 | FastAPI + LangGraph + DeepSeek(chat) + 百炼 Embedding + Milvus + PostgreSQL |
| 验收标准 | 见 [§3 各周 DoD](#3-三周日程) 与 [§4 指标](#4-验收指标) |
| 交付物 | 可运行服务 + Next.js 聊天页 + 评测报告 + 架构图 + README + 3 段面试故事 |

### 明确「不做」（避免 3 周做不完）

- ❌ 真实支付 / 真实物流 API / 真实短信
- ❌ 多租户、多语言、语音
- ❌ 自研 reranker、微调模型
- ❌ 多 agent 协作（子图足够，见 §7 坑位）
- ❌ 复杂前端设计（复用现有 Next.js，只加聊天页 + trace 面板）

---

## 1. 目标架构

```
                    ┌──────────────────────────────────────────────────────┐
用户 (Next.js) ─SSE─►│ /auth/login → 签名Cookie   /chat  /approvals  /health │
                    └───────────────────┬──────────────────────────────────┘
                                        │ current_user + require_role
                                        │ thread_id = user:模块:session
                                        │
                    ┌───────────────────▼────────────────────┐
                    │ LangGraph 主图                          │
                    │  START → router(意图) → 子图 → 汇总 → END│
                    │   checkpointer: 短期记忆 (thread_id)    │
                    │   store:        长期画像 (user_id)      │
                    └───┬──────────┬──────────┬──────────────┘
                        │          │          │
              ┌─────────▼──┐ ┌─────▼──────┐ ┌─▼──────────────────┐
              │ Milvus     │ │ Postgres   │ │ Postgres           │
              │ products   │ │ products   │ │ checkpoints        │
              │ policies   │ │ orders     │ │ store              │
              │            │ │ tickets    │ │                    │
              └────────────┘ └────────────┘ └────────────────────┘
```

**核心边界（面试必讲）**

| 数据类型 | 走哪条路 | 原因 |
|---|---|---|
| 订单号、库存、价格、退款状态 | **参数化工具 → SQL** | 精确匹配，向量检索只会给出「看起来像」的错误订单 |
| 退换货政策、发票规则 | **RAG（按条切块 + 版本化 metadata）** | 非结构化、会随版本变更 |
| 商品推荐（"适合油皮的洗面奶"） | **结构化过滤 + 向量召回** | 类目/价格是硬条件，语义偏好是软条件 |

---

## 2. 当前目录结构（脚手架）

> 当前仓库只保留「HTTP → LangGraph → 模型」的最小链路，先跑通再逐步加业务。
> 目标架构见 §1；下面✅表示已落地，⏳表示按 Week 1-3 计划补回。

```
shopmind/
├── .github/workflows/
│   ├── backend-ci.yml          ← ✅ 后端测试 + Docker 构建推送
│   └── frontend-ci.yml         ← ✅ 前端 lint/build + Vercel 部署
├── frontend/                   ← ✅ Next.js 聊天页（/api/* 代理到后端）
├── src/shopmind/
│   ├── main.py                 ← ✅ create_app()：组装路由与异常处理
│   ├── cli.py                  ← ✅ uv run shopmind serve
│   ├── api/
│   │   ├── deps.py             ← ✅ 用户 / DB / 限流 / 服务依赖
│   │   ├── errors.py           ← ✅ 异常 → HTTP 状态码
│   │   ├── middleware.py       ← ✅ request_id + 访问日志
│   │   └── routers/
│   │       ├── __init__.py     ← ✅ api_router 聚合
│   │       ├── auth.py         ← ✅ OIDC 登录 / 回调 / 登出 / me
│   │       ├── chat.py         ← ✅ POST /chat
│   │       └── health.py       ← ✅ GET /health
│   ├── services/
│   │   ├── auth.py             ← ✅ claims → UserInfo
│   │   ├── chat.py             ← ✅ 一轮对话 + Langfuse 元数据
│   │   └── rate_limit.py       ← ✅ Redis Lua 滑动窗口
│   ├── agent/
│   │   ├── state.py            ← ✅ ChatState（messages + add_messages）
│   │   ├── prompts.py          ← ✅ System Message 构造
│   │   ├── nodes/chat.py       ← ✅ 模型节点
│   │   ├── graphs/chat.py      ← ✅ START → chat → END
│   │   ├── tools/              ← ⏳ 工具注册表（当前为空）
│   │   └── runtime.py          ← ✅ 进程内 checkpointer 兜底
│   ├── core/
│   │   ├── config.py           ← ✅ 环境变量 / .env
│   │   ├── checkpointer.py     ← ✅ 会话记忆（当前 InMemorySaver）
│   │   ├── database.py         ← ✅ async engine / session factory
│   │   ├── exceptions.py       ← ✅ AppError / ConfigurationError / AuthenticationError
│   │   ├── langfuse.py         ← ✅ LLM 追踪 client + callback
│   │   ├── lifespan.py         ← ✅ 资源创建与释放
│   │   ├── logging.py          ← ✅ structlog JSON + trace_id
│   │   ├── oidc.py             ← ✅ Authlib OIDC 客户端
│   │   ├── redis.py            ← ✅ Redis 客户端
│   │   └── telemetry.py        ← ✅ OTel 链路 + Sentry
│   ├── repositories/
│   │   └── users.py            ← ✅ 用户幂等 upsert
│   ├── db/
│   │   └── models.py           ← ✅ SQLAlchemy UserRecord
│   └── schemas/
│       ├── __init__.py         ← ✅ 统一导出
│       └── chat.py             ← ✅ ChatRequest / ChatResponse
├── tests/                      ← ✅ auth / chat / db / rate_limit / langfuse
├── k8s/                        ← ✅ Deployment / Service / 迁移 Job
├── migrations/ + alembic.ini   ← ✅ Alembic 迁移
├── docker-compose.infra.yml    ← ✅ Postgres + Redis + Keycloak
├── docker-compose.observability.yml ← ✅ 本地 Grafana LGTM
├── Dockerfile                  ← ✅ 非 root + 健康检查 + 优雅停机
└── pyproject.toml              ← ✅ uv 依赖 + pytest 配置
```

**已移除、需要时从 git 历史恢复的模块**（`git show 02fd33e:<path>`）：

| 模块 | 原来负责 |
|---|---|
| `mcp/` | `.mcp.json` / `MCP_SERVERS` → LangChain 工具 |
| `prompts/` | 运行时 Markdown 提示词与模板渲染 |
| `rag/` | Embedding、Milvus 存取与 ingest |
| `skills/` | `@tool` 技能注册表 |

> `auth/` 与 `db/` 已按新分层重新实现：OIDC 登录 + SQLAlchemy/Alembic。

**为什么不一次做完**：先把分层（api / agent / core / schemas）固定下来，
之后每加一个模块只改对应层；早期堆功能容易把边界做乱。

---

## 3. 三周日程

> 每天约 3 小时；每周留 3~4 小时缓冲用于修 bug。
> 每项后面的 `[ ]` 可直接当 todo 勾。

### Week 1（20h）· 数据与工具 —— "能查到真东西"

| 天 | 任务 | 产出 |
|---|---|---|
| D1（3h） | ✅ **已完成**：20 条真实问法 + 5 类意图 + 边界清单 | `docs/requirements.md` |
| D2（4h） | ✅ **曾完成，现以 `app_users` 表 + Alembic 重新落地**：6 张业务表 + 确定性造数（3 用户 / 30 SKU / 20 订单 / 40 订单项 / 17 物流 / 3 工单），可重复执行 | `shopmind seed`；`db/{schema,connection,seed}.py` |
| D3（3h） | Milvus 多集合：`products_text`、`policies`；政策按**条**切块，metadata 带 `doc_id / effective_from / category` | `ingest_products()` / `ingest_policies()` 跑通 |
| D4（4h） | 工具 1~3：`search_products`（结构化过滤 + 向量召回）、`get_orders`、`get_refund_status` | 工具层 + pydantic 参数校验 |
| D5（3h） | 工具 4~5：`ask_policy`（返回 citations）、`create_after_sale_ticket`（幂等键） | 全部 5 个工具可用 |
| D6（3h） | **越权防护**：`user_id` 只从会话状态注入，忽略模型传参；结构化错误码；pytest 工具单测 | 越权用例 100% 拦截 |

**Week 1 DoD（Definition of Done）**

- [ ] `pytest tests/tools` 全绿，含「模型伪造 user_id」被拒绝的用例
- [ ] 命令行能直接调 5 个工具拿到真实数据（不经过 LLM）
- [ ] 政策问题能返回带 `citations` 的答案

**面试可讲**：为什么订单查询不能走 RAG；为什么要忽略模型传的 `user_id`；chunk 为什么按条切。

---

### Week 2（20h）· 编排与协同 —— "能按流程办事"

| 天 | 任务 | 产出 |
|---|---|---|
| D7（已完成，脚手架阶段已移除） | ✅ **身份与角色**：签名 Cookie 登录、`users.role`、`require_role` 依赖、`thread_id = user:模块:session` | `/auth/login`、`/auth/me`、7 条回归测试 |
| D8（4h） | `State` 扩展（`user_id / intent / resolved`）+ `router` 意图分类（先规则 + 小模型，别用大模型） | 5 类意图准确率初测 |
| D9（4h） | 三个子图：`pre_sales` / `order_service` / `after_sales`；主图条件边 | 各意图只挂自己需要的工具 |
| D10（3h） | 循环与失败控制：`recursion_limit`、同工具连续失败 2 次即降级、工具超时 | 不会死循环 |
| D11（4h） | **HITL**：`interrupt_before=["create_ticket"]` + `/approvals` 接口 + 前端确认按钮 | 高风险动作必须人工点确认 |
| D12（3h） | 记忆：短期（已有 checkpointer）+ 长期 `Store` 存用户画像（尺码/偏好/上次工单） | 跨会话能记住用户 |
| D13（2h） | 上下文控制：超过 N 轮摘要旧消息 | token 不爆炸 |

**Week 2 DoD**

- [ ] 一条完整对话能跨子图流转：售前问 → 查订单 → 申请退货 → 等审批
- [ ] 断点恢复：进程重启后，同一 `thread_id` 仍能继续
- [ ] 审批未通过时，工单不得落库
- [ ] 分析师账号访问客服接口返回 403（已通过测试覆盖）
- [ ] 不同用户、不同模块的 `thread_id` 互不串台

**面试可讲**：为什么不用 multi-agent；HITL 为什么放在图里而不是 UI 里；状态机怎么设计。

---

### Week 3（20h）· 评测与工程化 —— "能证明有效、能交付"

| 天 | 任务 | 产出 |
|---|---|---|
| D15（4h） | `golden_set.jsonl` 40 条 + `run_eval.py`：recall@5、tool_success、task_success、P95 延迟、单次成本 | 第一份基线报告 |
| D16（3h） | SSE 流式 `/chat` + Next.js 聊天页（只管能用） | 逐字输出 + 多轮 |
| D17（3h） | trace 落库（节点/工具/耗时/token）+ 前端 Trace 面板 | 可回放一次请求 |
| D18（3h） | `docker compose`（api + milvus + postgres）+ CI（ruff + pytest + 评测门禁） | `docker compose up` 一键起 |
| D19（3h） | 按评测结果优化一轮（改 chunk / top_k / prompt），记录前后对比 | 改进有数据支撑 |
| D20（4h） | `architecture.md` + `eval-report.md` + README（含架构图、指标表、踩坑记录）+ 3 段面试故事 | 可直接演示的仓库 |

**Week 3 DoD**

- [ ] `docs/eval-report.md` 有「优化前 vs 优化后」对照表
- [ ] `docker compose up` 后前端能聊完整流程
- [ ] README 5 分钟能让人看懂架构与指标

**面试可讲**：怎么定评测集；改 chunk 策略是变好还是变坏（拿数据）；成本与延迟取舍。

---

## 4. 验收指标

| 维度 | 指标 | 目标值（写进 README） |
|---|---|---|
| 意图路由 | 5 类意图准确率 | ≥ 90% |
| 检索 | 政策问答 recall@5 | ≥ 0.85 |
| 检索 | 商品语义召回命中率 | ≥ 0.80 |
| 工具 | 工具调用成功率（参数合法 + 有结果） | ≥ 95% |
| 安全 | 越权查询拦截率 | **100%** |
| 任务 | 端到端解决率（golden set） | ≥ 70% |
| 性能 | P95 首字节延迟 | ≤ 2s |
| 成本 | 单次对话平均 token 成本 | 记录基线即可 |

> 允许目标值先低后高，但**必须记录初始值**——面试问的是"你怎么衡量改进"。

---

## 5. 砍功能优先级（时间不够时按此顺序砍）

| 级别 | 内容 |
|---|---|
| **P0 必须有** | 5 个工具 + 越权防护 + 意图路由 + 政策 RAG + 短期记忆 + 评测脚本 + README |
| **P1 有时间做** | HITL 审批、长期记忆、SSE 流式、trace 面板、docker compose |
| **P2 直接砍** | rerank、混合检索 BM25、guardrails、多语言、前端美化 |

Week 3 结束若 P1 未完成，把时间全给「评测报告 + README」，因为**可讲性 > 功能量**。

---

## 6. 复用现有代码的映射

| 现有文件 | 改造方式 |
|---|---|
| `agent/graph.py` | 保留 checkpointer 逻辑，加 router + 子图 |
| `agent/tools.py` | 已迁移到 `skills/`（`@tool` + function calling；注册表 `ALL_SKILLS`）。`search_knowledge_base` → `policy.ask_policy`；`calculator` → 安全 AST（价格计算） |
| `rag/store.py` | 扩成多 collection，`search()` 加 `metadata_filter` 参数 |
| `rag/ingest.py` | 拆成 `ingest_products()` / `ingest_policies()` |
| `config.py` | 加 `rerank_model / top_k / max_turns / require_approval` 等字段 |
| `api/main.py` | 保留 `/run`（调试用），新增 `/chat`(SSE)、`/approvals` |
| `cli.py` | 加 `seed / ingest / eval` 子命令 |
| Postgres 4 张记忆表 | 直接复用，业务表新建 |
| `frontend/app/page.tsx` | 改造成聊天页（现在已支持 markdown） |

**预计新增依赖**：`sse-starlette`、`pytest-asyncio`（评测）、`faker`（造数，可选）。

---

## 7. 已知坑位（提前避）

1. **multi-agent 陷阱**：3 类意图 + 子图足够。多 agent 会让路由误差相乘、成本翻倍、调试困难。
2. **text2sql 陷阱**：不让模型生成 SQL。5 个固定查询工具更安全，且能讲清"为什么不信模型"。
3. **RAG 查订单**：订单是精确匹配，向量检索会给出相似但错误的订单号。
4. **工具返回过长**：20 个 SKU 的完整 JSON 会撑爆上下文，只回 top-5 关键字段。
5. **先做功能后做评测**：没有基线，后面所有"优化"都无法证明。
6. **HITL 只做在 UI**：刷新页面状态就丢，必须落在图里（`interrupt_before`）。
7. **忽略 token 成本**：每轮都塞完整历史，一周就能把免费额度烧完；要早做摘要策略。

---

## 8. 面试素材（Week 3 整理）

### 故事 1：工具调用的安全性
- 问题：模型可以伪造 `user_id` 查别人订单
- 方案：`user_id` 只从 checkpointer 的会话状态注入，模型参数一律忽略 + pydantic 校验 + 越权用例单测
- 结果：拦截率 100%，写进 CI 门禁

### 故事 2：检索策略分层
- 问题：政策问答 recall@5 只有 0.62
- 方案：按条切块（避免半句）→ metadata 前置过滤（`effective_from`）→ top_k 调整
- 结果：recall@5 提升到 0.89（附前后对比表）

### 故事 3：高风险动作的人机协同
- 问题：退款/建工单不能全自动
- 方案：`interrupt_before` + 审批接口 + 幂等键
- 结果：审批未通过不落库；重启后可恢复执行

### 故事 4：同一系统里的两种取数策略
- 背景：客服要给外部用户查订单，分析师要聚合全量数据
- 方案：客服走**固定工具 + 参数化查询**（写操作、强 SLA、要审计）；分析师走**text2sql + 语义层 + 只读账号 + AST 白名单**（只读、有人复核、可容错）
- 结论：技术选型取决于「谁在用 + 能不能出错 + 错了能不能发现」，而不是「哪个更先进」

### 演示脚本（3 分钟）
1. 售前："300 以内油皮防晒推荐" → 展示结构化过滤 + 语义召回
2. 售中："上周买的洗面奶到哪了" → 展示工具调用 + user_id 注入（并演示拒绝伪造）
3. 售后："拆封了能退吗" → 展示政策 RAG + citations + 触发审批
4. 打开 Trace 面板 → 展示节点、工具、耗时、token

---

## 9. Phase 2（Week 4+）· 分析师问数模块

> 客服模块（1~3 周）跑通后，复用同一套基础设施做第二个业务模块，**证明架构可扩展**。
> 这是面试里"你只做了一个 Demo 吗"的最强回应。

### 9.1 共用与分离

| 层 | 共用 ✅ | 分离 ❌ |
|---|---|---|
| 身份与鉴权 | `users.role`、`current_user`、`require_role` | — |
| 基础设施 | Postgres、Milvus、Embedding、`config.py`、LLM client | — |
| 观测与评测 | trace 落库、`metrics.py`（recall/MRR/P95 通用） | 各自的 golden set |
| LangGraph | checkpointer | **各自独立的图**（`agents/customer` vs `agents/analyst`） |
| 工具 | 政策 RAG（两边都可能用到） | 各自工具集（客服查订单，分析查聚合） |
| 前端 | 登录、布局、Trace 面板 | 两个工作台页面 |

**不要做**：把两个模块塞进同一张图用 `if role == "analyst"` 分支——工具全暴露、提示词互相污染、评测无法分离。

### 9.2 为什么问数模块应该用 text2sql

| | 客服模块 | 问数模块 |
|---|---|---|
| 用户 | 外部消费者 | 内部分析师 |
| 操作 | 读 + **写**（工单/退款） | **纯只读** |
| 结果核对 | 用户直接采信 | 分析师会看 SQL 和图表 |
| 错误代价 | 查错订单、退错钱 | 报表看错，可复核 |
| SLA | 2 秒 | 分钟级可接受 |
| **技术选择** | 固定工具 + 参数化查询 | **text2sql + 语义层** |

### 9.3 安全底线（缺一不可）

```
1. 语义层先行：先定义指标（GMV / 客单价 / 退款率）与同义词，不让模型自由发挥
2. 只读 DB 账号：只有 SELECT 权限，且仅白名单表
3. sqlglot AST 校验：只允许 SELECT，拒绝 DDL / 多语句
4. 强制 LIMIT 1000 + statement_timeout = 10s + 行数上限
5. SQL 原样回显给分析师（可复核、可纠正）
6. 全量留痕：SQL + schema 快照 + 耗时 + 行数
7. 结果脱敏：手机号 / 地址打码
8. 评测集：50~100 条 (问题, 期望结果)，每次改 prompt 跑回归
```

### 9.4 里程碑

| 阶段 | 内容 | 产出 |
|---|---|---|
| P2-1 | `agents/analyst/` 图骨架 + `/analyst/query`（`require_role("analyst")`） | 能对固定问题返回 SQL |
| P2-2 | 语义层 + SQL 生成 + AST 校验 + 只读执行 | 能回答 10 类指标问题 |
| P2-3 | 前端分析师工作台（SQL 回显 + 表格 + 图表） | 可视化结果 |
| P2-4 | 评测集 + 执行准确率报告 | `eval-report-analyst.md` |

### 9.5 权限演进路线

| 阶段 | 权限模型 | 说明 |
|---|---|---|
| 现在 | `users.role` 二值 | 已落地，10 行代码 |
| Phase 2 | role + 数据范围（`scope`） | 分析师看全量，客服只看自己 |
| 将来 | RBAC/ABAC 权限表 | 角色 → 权限点映射，前端菜单由后端下发 |

**现在不要做**：权限管理后台、SSO、多租户、字段级权限——冲刺阶段都是负收益。

---

## 10. 每周复盘问题（自己问自己）

- 本周哪个决策有数据支撑？哪个是拍脑袋？
- 如果明天面试，我能讲清的三个技术点是什么？
- 有没有为了"看起来复杂"而引入的东西？能不能删？

---

*最后更新：2026-11-29*