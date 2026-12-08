# SQL：DDL 与 DML

把建表和演示数据从 Python 代码里抽出来，便于：

- 用一个 `psql` 连接快速初始化环境；
- 在数据库客户端里 review 真实表结构；
- 面试时直接展示 schema，而不是让人读 ORM 模型。

## 文件

| 文件 | 内容 |
|---|---|
| `01_schema.sql` | 全部业务表 DDL：`app_users`、`users`、`products`（含 `image_url`）、`orders`、`order_items`、`shipments`、`tickets`、`approvals` |
| `02_seed.sql` | 与 `src/shopmind/data/demo.py` 对齐的演示数据（3 客户 / 8 商品 / 3 订单 / 4 订单项 / 2 物流 / 2 工单） |

## 用法

```bash
# 推荐：直接 psql
psql "$DATABASE_URL" -f sql/01_schema.sql
psql "$DATABASE_URL" -f sql/02_seed.sql

# 或走容器
docker compose -f docker-compose.infra.yml exec -T postgres \
  psql -U postgres -d shopmind -f - < sql/01_schema.sql
```

两个脚本都是幂等的：

- DDL 使用 `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`；
- DML 使用 `ON CONFLICT DO NOTHING`，商品只补空的 `image_url`，不覆盖已有字段。

## 与 Alembic、Python seed 的关系

- `app_users`：Alembic `0001`–`0003` 与 `01_schema.sql` 等价。
- `products.image_url`：Alembic `0006`。
- `approvals`：Alembic `0007`。
- 其余业务表同时由 `uv run python -m shopmind.scripts.seed_demo` 的
  `Base.metadata.create_all` 创建；两条路径不冲突。

日常开发仍可用：

```bash
uv run alembic upgrade head
uv run python -m shopmind.scripts.seed_demo
```

`sql/` 面向「不想跑 Python、只想用 SQL 初始化」的场景。
