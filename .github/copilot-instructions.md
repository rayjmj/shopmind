<!--
# 全局 System Prompt（GitHub Copilot 自动加载）

## 这个文件是什么
- 仓库级全局指令。GitHub Copilot Chat / Copilot Agent 在本仓库工作时会自动读取本文件，
  把正文当作「全局 System Prompt」注入上下文，不需要每次都手动 @ 它。
- 作用范围：只影响 IDE 里的 Copilot 辅助开发，**不会**影响运行时应用的行为。

## 当前状态
- 故意留空：正文暂不写任何规则，只用这段 HTML 注释说明用途，避免空文件让人误解。
- 想启用时，删除这段注释，直接写 Markdown 正文即可；注释内容不会进入 Copilot 上下文。

## 仓库现状（ShopMind 多 Agent）
- 后端链路：FastAPI → Supervisor（LangGraph）→ Shopping / Service / Analyst 子图 → 领域服务 → 数据层。
- 已接入 OIDC + RBAC、PostgreSQL/Alembic、Redis Lua 限流、Milvus、Langfuse、OTel。
- `mcp/`、`prompts/`、`rag/`、`skills/` 已移除；需要时从 git 历史恢复
  （`git show 02fd33e:<path>`），不要凭空重建。auth/db 已按新分层重新实现。
- 业务计划见 `docs/roadmap.md`，动手前先读。

## 目录边界（重要）
`.github/` 只放**辅助开发**资产，运行时不加载：

| 路径 | 是什么 | 谁消费 |
|---|---|---|
| `.github/copilot-instructions.md` | 本文件，IDE 全局指令 | Copilot Chat / Agent |
| `.github/skills/` | 开发技能（如 `skill-creator`），按 `SKILL.md` 描述触发 | IDE 里的 AI 编程助手 |
| `.github/workflows/` | CI（后端测试/镜像、前端构建/部署） | GitHub Actions |

应用运行时用到的代码全部在 `src/shopmind/`：

| 路径 | 是什么 |
|---|---|
| `main.py` | 应用组装：`create_app()` |
| `api/` | 依赖注入、异常映射、请求上下文中间件与路由（`routers/`） |
| `services/` | 应用层用例编排（不依赖 FastAPI） |
| `repositories/` + `db/` | SQLAlchemy 模型与数据库读写 |
| `migrations/` | Alembic 迁移脚本（`uv run alembic upgrade head`） |
| `agent/` | `supervisor.py` + `classifier.py` + `subgraphs/` + `state.py` + `runtime.py` |
| `core/` | `config.py`、`checkpointer.py`、`database.py`、`exceptions.py`、`langfuse.py`、`lifespan.py`、`logging.py`、`oidc.py`、`redis.py`、`telemetry.py` |
| `schemas/` | `AgentRequest` / `AgentResult` / API 模型 |
| `evals/` | golden set 与离线评测脚本 |

两者互不替代：`.github/` 约束「怎么改这个仓库的代码」，`src/` 决定「应用怎么运行」。

## 建议填写的内容（写之前先想清楚，越具体越有效）
1. 项目概览：ShopMind，多 Agent 电商助手（售前推荐 / 售后客服 / 经营问数）。
2. 常用命令：`uv run shopmind serve --reload`、`uv run pytest`、`uv run python evals/run_eval.py`。
3. 编码约定：类型注解、pydantic 校验、`user_id`/`customer_id` 只从会话注入、禁止 text2sql、子 Agent 不互相调用。
4. 边界与禁区：不提交 `.env`、不真实支付/物流、不新增未使用依赖、改动前先读 `docs/roadmap.md`。
5. 验证要求：改完跑 `uv run pytest` 与 `get_errors`，新增行为补测试。

## 书写格式
- 纯 Markdown，无 frontmatter。
- 用短句和列表，避免大段散文；Copilot 对明确指令的遵循度更高。
- 本文件只写「长期稳定」的规则；一次性任务写进对话即可。
-->
