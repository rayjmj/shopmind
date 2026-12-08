-- ShopMind 业务库 DDL（PostgreSQL）
-- 用途：在没有 Alembic / Python seed 的环境里，一次建好全部表。
-- 与 Alembic 的关系：app_users 与 approvals 也可由迁移创建；本文件使用
-- IF NOT EXISTS，因此重复执行安全。schema 与 src/shopmind/db/models.py 保持一致。
--
-- 用法：
--   psql "$DATABASE_URL" -f sql/01_schema.sql
--   psql "$DATABASE_URL" -f sql/02_seed.sql

BEGIN;

-- OIDC 登录用户（Alembic 0001-0003 + 模型 UserRecord）
CREATE TABLE IF NOT EXISTS app_users (
    id            VARCHAR(255) PRIMARY KEY,
    email         VARCHAR(320),
    name          VARCHAR(255) NOT NULL,
    role          VARCHAR(32)  NOT NULL DEFAULT 'customer',
    customer_id   VARCHAR(64),
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_app_users_email ON app_users (email);

-- 演示业务客户（模型 CustomerRecord / 表名 users）
CREATE TABLE IF NOT EXISTS users (
    id         VARCHAR(64) PRIMARY KEY,
    name       VARCHAR(128) NOT NULL,
    role       VARCHAR(32)  NOT NULL,
    email      VARCHAR(320),
    created_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- 商品（含商品图 image_url）
CREATE TABLE IF NOT EXISTS products (
    id          VARCHAR(64) PRIMARY KEY,
    title       VARCHAR(255) NOT NULL,
    brand       VARCHAR(128) NOT NULL,
    category    VARCHAR(64)  NOT NULL,
    price       NUMERIC(10, 2) NOT NULL,
    stock       INTEGER NOT NULL,
    attrs       JSONB NOT NULL DEFAULT '{}'::jsonb,
    description TEXT NOT NULL DEFAULT '',
    image_url   VARCHAR(512)
);

CREATE TABLE IF NOT EXISTS orders (
    id           VARCHAR(64) PRIMARY KEY,
    user_id      VARCHAR(64) NOT NULL,
    status       VARCHAR(32) NOT NULL,
    total_amount NUMERIC(10, 2) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL,
    shipped_at   TIMESTAMPTZ,
    delivered_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_orders_user_id ON orders (user_id);

CREATE TABLE IF NOT EXISTS order_items (
    id         VARCHAR(64) PRIMARY KEY,
    order_id   VARCHAR(64) NOT NULL,
    product_id VARCHAR(64) NOT NULL,
    quantity   INTEGER NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_order_items_order_id ON order_items (order_id);

CREATE TABLE IF NOT EXISTS shipments (
    id          VARCHAR(64) PRIMARY KEY,
    order_id    VARCHAR(64) NOT NULL,
    carrier     VARCHAR(64) NOT NULL,
    tracking_no VARCHAR(64) NOT NULL,
    status      VARCHAR(32) NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_shipments_order_id ON shipments (order_id);

CREATE TABLE IF NOT EXISTS tickets (
    id         VARCHAR(64) PRIMARY KEY,
    user_id    VARCHAR(64) NOT NULL,
    order_id   VARCHAR(64),
    type       VARCHAR(32) NOT NULL,
    reason     TEXT NOT NULL,
    status     VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    decided_at TIMESTAMPTZ,
    CONSTRAINT tickets_status_check CHECK (
        status IN (
            'pending_approval', 'approved', 'rejected', 'queued',
            'in_progress', 'resolved', 'closed'
        )
    ),
    CONSTRAINT tickets_type_check CHECK (
        type IN ('refund', 'exchange', 'complaint', 'handoff')
    )
);
CREATE INDEX IF NOT EXISTS ix_tickets_user_id ON tickets (user_id);

-- Agent 提出的高风险动作：用户确认后由 /approvals/{id}/decision 执行
CREATE TABLE IF NOT EXISTS approvals (
    id         VARCHAR(64) PRIMARY KEY,
    user_id    VARCHAR(255) NOT NULL,
    session_id VARCHAR(128) NOT NULL DEFAULT 'default',
    action     VARCHAR(64) NOT NULL,
    payload    JSONB NOT NULL DEFAULT '{}'::jsonb,
    status     VARCHAR(32) NOT NULL DEFAULT 'pending',
    result     JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_approvals_user_id ON approvals (user_id);
CREATE INDEX IF NOT EXISTS ix_approvals_status ON approvals (status);

COMMIT;
