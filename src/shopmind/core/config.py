"""集中配置：环境变量与 .env 归一到 Settings，导入时校验一次。

字段名自动映射同名大写环境变量，例如 openai_api_key ← OPENAI_API_KEY。
"""

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SESSION_SECRET = "dev-only-change-me"


def _secret_value(value: SecretStr | None) -> str | None:
    """空字符串统一当作未配置，避免把 SecretStr("") 当成有效值。"""
    if value is None:
        return None
    return value.get_secret_value().strip() or None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # 运行环境：local / staging / production，用于日志与追踪资源标签
    environment: str = "local"
    log_level: str = "INFO"

    # 对话模型：任何 OpenAI 兼容接口（DeepSeek / 通义千问 / OpenAI）都能用
    openai_api_key: SecretStr = SecretStr("")
    openai_base_url: str = "https://api.deepseek.com/v1"
    chat_model: str = "deepseek-chat"

    # 模型服务：openai / deepseek（云端 OpenAI 兼容）或 vllm / ollama（本地推理服务）
    llm_provider: str = "openai"
    vllm_base_url: str = "http://127.0.0.1:8000/v1"
    vllm_model: str = "Qwen/Qwen2.5-7B-Instruct"
    ollama_base_url: str = "http://127.0.0.1:11434/v1"
    ollama_model: str = "qwen2.5:7b"

    # Embedding：auto/hash=离线哈希向量（不调外部接口，聊天网关通常没有 /embeddings）；
    # 只有显式 openai 才走 OpenAI 兼容的 /embeddings（需支持该端点的网关或 vLLM/Ollama）
    embedding_provider: str = "auto"
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = Field(default=64, ge=8, le=4096)

    # 阿里云百炼（通义）Embedding：OpenAI 兼容 /embeddings，text-embedding-v4
    # embedding_provider=tongyi（别名 dashscope/qwen）时使用；DASHSCOPE_API_KEY 缺失则回退哈希向量
    dashscope_api_key: SecretStr | None = None
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    dashscope_embedding_model: str = "text-embedding-v4"
    tongyi_embedding_dim: int = Field(default=1024, ge=64, le=2048)
    embedding_batch_size: int = Field(default=10, ge=1, le=64)

    # RAG 知识库：docs/knowledge/*.md → 结构感知切分 → Embedding → Milvus
    knowledge_dir: str = "docs/knowledge"
    knowledge_max_chars: int = Field(default=400, ge=80, le=2000)
    knowledge_overlap_chars: int = Field(default=60, ge=0, le=500)
    # 检索优先走 Milvus 知识集合；关闭后回退进程内混合检索（演示政策 4 条）
    rag_milvus_enabled: bool = True

    # 混合检索（BM25 + 稠密向量 + RRF + 轻量 Rerank）
    retrieval_top_k: int = Field(default=3, ge=1, le=10)

    # 护栏：输入注入检测 / 输出泄露与 PII 脱敏
    guardrails_enabled: bool = True
    guardrail_max_input_chars: int = Field(default=2000, ge=50, le=20000)

    # 记忆：短期=checkpoint 历史（按上下文预算裁剪）；长期=按用户的偏好存储
    memory_enabled: bool = True
    memory_max_items: int = Field(default=5, ge=1, le=20)
    history_max_messages: int = Field(default=12, ge=1, le=100)
    history_max_chars: int = Field(default=4000, ge=100, le=100000)

    # 成本：同一问题的 LLM 分类结果缓存（秒），0 表示不缓存
    llm_cache_ttl_seconds: int = Field(default=300, ge=0)

    # 可观测性：留空即关闭，不产生外部连接
    sentry_dsn: SecretStr | None = None
    otel_exporter_otlp_endpoint: str | None = None
    otel_service_name: str = "shopmind"
    otel_traces_sample_ratio: float = Field(default=0.1, ge=0.0, le=1.0)

    # 服务
    host: str = "127.0.0.1"
    port: int = 8000
    shutdown_timeout_seconds: int = 30

    # Agent 执行控制：节点超时、重试与图递归上限
    agent_node_timeout_seconds: float = Field(default=15.0, gt=0)
    agent_max_retries: int = Field(default=1, ge=0, le=5)
    agent_retry_backoff_seconds: float = Field(default=0.2, ge=0)
    agent_retry_max_backoff_seconds: float = Field(default=5.0, ge=0)
    agent_recursion_limit: int = Field(default=20, ge=1, le=100)

    # LLM 工具调用：默认开启（配置了模型密钥即生效）；无密钥或模型失败时自动回退确定性链路
    agent_tool_calling_enabled: bool = True
    agent_max_tool_calls: int = Field(default=6, ge=1, le=10)

    # 认证 / OIDC
    session_secret: SecretStr = SecretStr(DEV_SESSION_SECRET)
    cookie_secure: bool = False
    auth_required: bool | None = None
    oidc_issuer: str | None = None
    oidc_client_id: str | None = None
    oidc_client_secret: SecretStr | None = None
    oidc_scopes: str = "openid email profile"
    oidc_redirect_uri: str = "http://127.0.0.1:8000/auth/callback"
    frontend_url: str = "http://localhost:3000"
    post_login_path: str = "/auth/continue"

    # PostgreSQL（业务数据 + Alembic）；留空则不启用
    database_url: SecretStr | None = None

    # Milvus 向量库；留空则不启用
    milvus_uri: str | None = None
    milvus_token: SecretStr | None = None
    milvus_collection: str = "knowledge"

    # Redis / 限流；留空则不做限流
    redis_url: str | None = None
    rate_limit_requests: int = 30
    rate_limit_window_seconds: int = 60

    # Langfuse（LLM 观测）；public/secret 必须成对出现
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_host: str = "https://cloud.langfuse.com"

    @property
    def has_dashscope_key(self) -> bool:
        return bool(
            self.dashscope_api_key
            and self.dashscope_api_key.get_secret_value().strip()
        )

    @property
    def has_api_key(self) -> bool:
        """密钥留空时仍可导入应用（方便跑测试），真正调用模型前再报错。"""
        return _secret_value(self.openai_api_key) is not None

    @property
    def has_llm(self) -> bool:
        """云端模型需要密钥；本地 vLLM / Ollama 无需密钥即可调用。"""
        local = (self.llm_provider or "").strip().lower() in {"vllm", "ollama"}
        return self.has_api_key or local

    @property
    def oidc_enabled(self) -> bool:
        return bool(
            self.oidc_issuer
            and self.oidc_client_id
            and _secret_value(self.oidc_client_secret)
        )

    @property
    def effective_auth_required(self) -> bool:
        """未显式配置时，启用 OIDC 即默认要求登录。"""
        return self.oidc_enabled if self.auth_required is None else self.auth_required

    @property
    def database_dsn(self) -> str | None:
        """统一转换成 asyncpg 驱动，兼容常见的 postgresql:// 写法。"""
        dsn = _secret_value(self.database_url)
        if dsn is None:
            return None
        for prefix in ("postgresql://", "postgres://"):
            if dsn.startswith(prefix):
                return "postgresql+asyncpg://" + dsn.removeprefix(prefix)
        return dsn

    @property
    def checkpoint_dsn(self) -> str | None:
        """LangGraph 的 PostgresSaver 走 psycopg，需要 libpq 风格 DSN。"""
        dsn = _secret_value(self.database_url)
        if dsn is None:
            return None
        if dsn.startswith("postgresql+asyncpg://"):
            return "postgresql://" + dsn.removeprefix("postgresql+asyncpg://")
        if dsn.startswith("postgres://"):
            return "postgresql://" + dsn.removeprefix("postgres://")
        return dsn

    @property
    def milvus_enabled(self) -> bool:
        return bool(self.milvus_uri)

    @property
    def langfuse_enabled(self) -> bool:
        return bool(
            _secret_value(self.langfuse_public_key)
            and _secret_value(self.langfuse_secret_key)
        )

    @model_validator(mode="after")
    def _check_auth_and_secrets(self) -> "Settings":
        if self.oidc_enabled and (
            self.session_secret.get_secret_value() == DEV_SESSION_SECRET
        ):
            raise ValueError("启用 OIDC 时必须配置 SESSION_SECRET，不能使用开发默认值")
        if self.auth_required and not self.oidc_enabled:
            raise ValueError("AUTH_REQUIRED=true 需要同时配置 OIDC_ISSUER/CLIENT_ID/CLIENT_SECRET")
        if bool(_secret_value(self.langfuse_public_key)) != bool(
            _secret_value(self.langfuse_secret_key)
        ):
            raise ValueError("LANGFUSE_PUBLIC_KEY 与 LANGFUSE_SECRET_KEY 必须同时配置")
        return self


settings = Settings()
