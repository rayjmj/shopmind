# Kubernetes 部署示例

这些清单是**演示用最小配置**，上线前请按实际环境补全镜像仓库、资源限制、Ingress 等。

```bash
# 1. 准备镜像
#    main 分支推送后，backend-ci.yml 会自动发布 ghcr.io/<owner>/<repo>:latest
#    也可以本地构建并推送：
docker build -t ghcr.io/<owner>/<repo>:latest .
docker push ghcr.io/<owner>/<repo>:latest

# 2. 创建密钥（键名与 .env 一致）
kubectl create secret generic agent-portfolio-secrets \
  --from-literal=OPENAI_API_KEY=sk-xxx \
  --from-literal=OPENAI_BASE_URL=https://api.deepseek.com/v1 \
  --from-literal=CHAT_MODEL=deepseek-chat \
  --from-literal=SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')" \
  --from-literal=DATABASE_URL=postgresql://user:pass@postgres:5432/agent_portfolio \
  --from-literal=REDIS_URL=redis://redis:6379/0 \
  --from-literal=MILVUS_URI=http://milvus:19530 \
  --from-literal=MILVUS_COLLECTION=knowledge \
  --from-literal=OIDC_ISSUER=https://idp.example.com/realms/agent-portfolio \
  --from-literal=OIDC_CLIENT_ID=agent-portfolio \
  --from-literal=OIDC_CLIENT_SECRET=xxx \
  --from-literal=OIDC_REDIRECT_URI=https://api.example.com/auth/callback \
  --from-literal=SENTRY_DSN= \
  --from-literal=OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability:4318 \
  --from-literal=LANGFUSE_PUBLIC_KEY= \
  --from-literal=LANGFUSE_SECRET_KEY=

# 3. 先跑迁移，再部署应用
kubectl apply -f k8s/migrate-job.yaml
kubectl wait --for=condition=complete job/agent-portfolio-migrate --timeout=120s
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
```

说明：

- `deployment.yaml` 与 `migrate-job.yaml` 里的 `image` 默认是 `ghcr.io/owner/agent-portfolio:latest`，记得改成实际地址。
- 如果 GHCR 包是私有的，需要创建 `imagePullSecrets` 并在 Pod 中引用。
- `COOKIE_SECURE=true` 要求外部通过 HTTPS 访问；OIDC 的 redirect URI 必须与 Ingress 域名一致。
- 每次发布前执行 `migrate-job.yaml`；Job 成功后才会滚动更新应用。
- 镜像以非 root（UID 10001）运行；容器使用只读根文件系统，`/tmp` 挂载为 `emptyDir`。
  `resources` 只是起始值，请按压测结果调整。
- `preStop` 等待 5s 摘流量，`terminationGracePeriodSeconds: 40` 给 uvicorn 的 30s
  优雅停机留出余量。
- 当前会话记忆是进程内 `InMemorySaver`，多副本之间不共享；
  扩展副本前先把 `core/checkpointer.py` 换成 Postgres 等共享存储。
- liveness 使用 `GET /health`（不依赖外部服务）；readiness 使用 `GET /health/ready`，
  会检查 Postgres / Redis / Milvus，任一已配置依赖不可用则 Pod 不接流量。
  `/metrics` 供 Prometheus 抓取，Ingress 不要暴露 `/metrics`，只允许集群内访问。
- 可观测性：把 `OTEL_EXPORTER_OTLP_ENDPOINT` 指向集群内的 OTel Collector，
  Collector 再转发到 Tempo / Prometheus / Loki；`SENTRY_DSN` 留空即关闭异常上报。
