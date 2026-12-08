# Agent Portfolio · 前端

Next.js 单页聊天演示，调用后端 `POST /chat`。

## 运行

```bash
npm install
npm run dev
```

打开 <http://localhost:3000>。

## 与后端联调

`next.config.ts` 把 `/api/*` 重写到后端，浏览器不直接跨域：

- 默认后端地址：`http://127.0.0.1:8001`
- 用环境变量覆盖：`BACKEND_URL=http://127.0.0.1:8000 npm run dev`
- 后端端口以根目录 `.env` 的 `PORT` 为准，两边保持一致

请求体：`{ "message": "...", "session_id": "web-demo" }`
响应体：`{ "answer": "...", "session_id": "web-demo" }`

会话历史保存在后端进程内，刷新页面后继续用同一个 `session_id` 仍能接上上下文；
后端重启则清空。

## 登录

- 未启用 OIDC：后端返回匿名用户，页面直接可聊天。
- 启用 OIDC：点「登录」→ `/api/auth/login` → IdP → 回调 → 会话 Cookie。
- 通过前端登录时，后端 `OIDC_REDIRECT_URI` 要设为
  `http://localhost:3000/api/auth/callback`（`/api/*` 会代理到后端），并在 IdP 中登记。
