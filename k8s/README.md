# Kubernetes 部署示例

这些清单是**演示用最小配置**，上线前请按实际环境补全镜像仓库、资源限制、Ingress 等。

## 整体流程

```text
git push → GitHub Actions（测试 + 构建 + Trivy 扫描）→ docker.io/<user>/shopmind:latest
                                                            │
                                          kubectl apply（手动）→ k3s 拉取镜像 → Pod
```

CI 只产出镜像，**不碰集群**。集群侧由你手动执行 apply，和云服务器上报
（push 镜像 → 在目标环境 pull 并滚动更新）的流程一致。

### 1. 准备 Docker Hub 凭据

在仓库的 Settings → Secrets and variables → Actions 中添加：

| Secret | 说明 |
|---|---|
| `DOCKERHUB_USERNAME` | Docker Hub 用户名 |
| `DOCKERHUB_TOKEN` | Docker Hub Access Token（Read & Write） |

`backend-ci.yml` 的 `docker` job 会用它们登录并推送：

```text
docker.io/<DOCKERHUB_USERNAME>/shopmind:latest
docker.io/<DOCKERHUB_USERNAME>/shopmind:sha-<commit>
```

同时构建 `linux/amd64` 与 `linux/arm64` 两种架构，arm64 用于本机 k3s（Apple Silicon）。

### 2. 修改清单里的镜像地址

`deployment.yaml` 与 `migrate-job.yaml` 中的 `image` 默认写的是
`docker.io/raycheung991/shopmind:latest`，如果你的 Docker Hub 用户名不是 `raycheung991`，
记得一起改掉（`sed -i '' 's|raycheung991|<你的用户名>|g' k8s/*.yaml`）。

私有仓库需要额外创建拉取凭据，并在两个清单里取消 `imagePullSecrets` 的注释：

```bash
kubectl -n shopmind create secret docker-registry dockerhub-pull \
  --docker-server=docker.io \
  --docker-username=<user> \
  --docker-password=<token>
```

公开仓库可以跳过这一步。

### 3. 首次部署

```bash
kubectl apply -f k8s/namespace.yaml
# 创建密钥（键名与 .env 一致）
kubectl create secret generic shopmind-secrets \
  --from-literal=OPENAI_API_KEY=sk-xxx \
  --from-literal=OPENAI_BASE_URL=https://api.deepseek.com/v1 \
  --from-literal=CHAT_MODEL=deepseek-chat \
  --from-literal=SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')" \
  --from-literal=DATABASE_URL=postgresql://user:pass@postgres:5432/shopmind \
  --from-literal=REDIS_URL=redis://redis:6379/0 \
  --from-literal=MILVUS_URI=http://milvus:19530 \
  --from-literal=MILVUS_COLLECTION=knowledge \
  --from-literal=OIDC_ISSUER=https://idp.example.com/realms/shopmind \
  --from-literal=OIDC_CLIENT_ID=shopmind \
  --from-literal=OIDC_CLIENT_SECRET=xxx \
  --from-literal=OIDC_REDIRECT_URI=https://api.example.com/auth/callback \
  --from-literal=SENTRY_DSN= \
  --from-literal=OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability:4318 \
  --from-literal=LANGFUSE_PUBLIC_KEY= \
  --from-literal=LANGFUSE_SECRET_KEY=

# 先跑迁移，再部署应用
kubectl apply -f k8s/migrate-job.yaml
kubectl wait --for=condition=complete job/shopmind-migrate --timeout=120s
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
```

### 4. 日常发布（CI 推送新镜像后）

```bash
# 用具体 commit tag 更安全，便于回滚；也可以继续用 latest
TAG=sha-1a2b3c4

kubectl -n shopmind delete job shopmind-migrate --ignore-not-found
sed "s|shopmind:latest|shopmind:$TAG|" k8s/migrate-job.yaml \
  | kubectl -n shopmind apply -f -
kubectl -n shopmind wait --for=condition=complete job/shopmind-migrate --timeout=180s

sed "s|shopmind:latest|shopmind:$TAG|" k8s/deployment.yaml \
  | kubectl -n shopmind apply -f -
kubectl -n shopmind rollout status deploy/shopmind-api --timeout=180s
```

回滚就是再 `apply` 一次旧 tag。

### 5. 镜像拉取太慢？配镜像加速

直连 Docker Hub 实测约 **78 KB/s**，287MB 的镜像要 40 分钟。配置镜像站后约 **1 分钟**。

```bash
# 节点上执行（k3s 单节点就是这台机器 / k3s 容器内）
sudo cp k8s/registries.yaml /etc/rancher/k3s/registries.yaml
sudo systemctl restart k3s      # 容器化 k3s: docker restart k3s
```

生效验证：

```bash
cat /var/lib/rancher/k3s/agent/etc/containerd/certs.d/docker.io/hosts.toml
```

能看到 `[host."https://docker.m.daocloud.io/v2"]` 等条目就说明生效了。

备选方案（不改集群配置，只解决当前这一次）：

```bash
docker pull raycheung991/shopmind:<tag>
docker save raycheung991/shopmind:<tag> | docker exec -i k3s ctr -n k8s.io images import -
```

`imagePullPolicy: IfNotPresent` 会直接命中本地缓存。

说明：

- 镜像地址默认 `docker.io/raycheung991/shopmind:latest`，用户名不同的话两处一起改。
- Docker Hub 仓库为私有的话，需要创建 `dockerhub-pull` 拉取凭据并取消 `imagePullSecrets` 注释。
- `COOKIE_SECURE=true` 要求外部通过 HTTPS 访问；OIDC 的 redirect URI 必须与 Ingress 域名一致。
- 每次发布前执行 `migrate-job.yaml`；Job 成功后才会滚动更新应用。
- 镜像以非 root（UID 10001）运行；容器使用只读根文件系统，`/tmp` 挂载为 `emptyDir`。
  `resources` 只是起始值，请按压测结果调整。
- `preStop` 等待 5s 摘流量，`terminationGracePeriodSeconds: 40` 给 uvicorn 的 30s
  优雅停机留出余量。
- 配置 `DATABASE_URL` 时会话记忆使用 Postgres checkpointer，多副本共享；
  未配置时退回进程内 `InMemorySaver`，多副本之间不共享。
- liveness 使用 `GET /health`（不依赖外部服务）；readiness 使用 `GET /health/ready`，
  会检查 Postgres / Redis / Milvus，任一已配置依赖不可用则 Pod 不接流量。
  `/metrics` 供 Prometheus 抓取，Ingress 不要暴露 `/metrics`，只允许集群内访问。
- 可观测性：把 `OTEL_EXPORTER_OTLP_ENDPOINT` 指向集群内的 OTel Collector，
  Collector 再转发到 Tempo / Prometheus / Loki；`SENTRY_DSN` 留空即关闭异常上报。
