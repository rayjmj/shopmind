# ShopMind · 前端

Next.js 16 App Router 商城 + 运营问数工作台，调用 FastAPI 后端。

## 页面

| 路径 | 说明 |
|---|---|
| `/` | 商城首页：分类、上新、热销 |
| `/products` | 商品列表：关键词、分类、价格、肤质、排序 |
| `/products/[id]` | 商品详情；可带 `product_id` 打开 AI 导购 |
| `/orders`、`/orders/[id]` | 我的订单与物流；按登录客户隔离 |
| `/ops` | 运营智能问数，仅 `analyst` 可进入 |
| `/login` | Keycloak 登录入口 |
| `/auth/continue` | 登录后按角色跳转商城或 `/ops` |

右下角悬浮球是全站智能客服：商品/订单页会带上下文，支持商品卡、订单卡、引用和“转人工”演示入口。

## 运行

```bash
npm install
npm run dev
```

打开 <http://localhost:3000>。演示账号：

- 消费者：`demo / demo` → 商城
- 运营：`analyst / analyst` → `/ops`

## 与后端联调

`next.config.ts` 把 `/api/*` 重写到后端，浏览器不直接跨域：

- 默认后端地址：`http://127.0.0.1:8001`
- 用环境变量覆盖：`BACKEND_URL=http://127.0.0.1:8000 npm run dev`
- 后端端口以根目录 `.env` 的 `PORT` 为准，两边保持一致

浏览器请求统一走 `/api` 代理；Server Component 通过 `lib/server-api.ts` 直接访问后端，
并手动转发会话 Cookie。

聊天请求体：

```json
{
  "message": "这款适合油皮吗",
  "session_id": "uuid",
  "context": { "page": "product", "product_id": "P001" }
}
```

响应包含 `answer`、`agent`、`intent`、`findings`、`citations`、`pending_action`、
`requires_approval`、`handoff`、`confidence`。

## 登录

- 启用 OIDC：点「登录」→ `/api/auth/login` → IdP → 回调 → 会话 Cookie →
  `/auth/continue` 按角色分流。
- 通过前端登录时，后端 `OIDC_REDIRECT_URI` 要设为
  `http://localhost:3000/api/auth/callback`（`/api/*` 会代理到后端），并在 IdP 中登记。
- 未启用 OIDC 时可通过 `/` 浏览商城；`/ops` 需要分析师账号。
