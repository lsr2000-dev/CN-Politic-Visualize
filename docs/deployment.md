# 部署与运维

> **状态**：活动（部署与运维入口）  
> **审阅日期**：2026-12-25  
> **一句话**：当前推荐部署形态是「静态前端 + FastAPI + JSON 主数据 + 可选 Redis/反向代理」；PostgreSQL/Docker Compose 仍是旧路径，不能与 JSON 运行时等同。  
> **当前基线**：指标、数据量与验证结果只以 [status.md](status.md) 为准；上线前按 [launch-checklist.md](launch-checklist.md) 执行。

## 1. 推荐部署形态（当前唯一验证过的路径）

```text
浏览器
  → 反向代理（Nginx / Caddy / 平台网关）
      ├─ /           静态资源（frontend/dist）
      ├─ /api/       FastAPI（backend，POLVIS_DATA_MODE=json）
      └─ /geo/       前端随包发布的 GeoJSON
  → FastAPI
      ├─ backend/app/data/dataset.json    唯一运行时主数据
      ├─ Memory LRU（进程内，默认）
      └─ Redis（可选，设置 POLVIS_REDIS_URL 后启用）
```

要点：

- **默认后端零数据库**：`POLVIS_DATA_MODE=json` 直接读取 `backend/app/data/dataset.json`；无需 PostgreSQL。
- **Redis 可选**：不设置 `POLVIS_REDIS_URL` 时只用进程内 Memory LRU（60s、最多 512 项）；多副本共享缓存时才需要 Redis。
- **前端是构建后的静态 SPA**：`corepack pnpm build` 产物在 `frontend/dist/`，由 Nginx/静态托管；开发时由 Vite 代理 `/api`。
- **维护接口默认关闭**：维护只在非 `prod` + JSON 模式 + 默认数据路径 + 单进程本机部署时存在，且需要显式设置 `POLVIS_MAINTENANCE_TOKEN`。生产环境不要开启。
- **禁止手改 `central.json` / `docs/term20-profile-audit.md`**：它们由脚本生成，见 [README.md](README.md)「文件性质与编辑权限」。

> 本文以下命令以仓库根目录为工作目录；若环境没有全局 `python` / `pnpm`，按本地约定使用 `.venv\Scripts\python.exe` 与 `corepack pnpm`。

## 2. 环境变量

后端读取 `POLVIS_*`（见 `backend/app/core/config.py`）：

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `POLVIS_ENVIRONMENT` | `dev` | `dev` / `test` / `prod`；`prod` 会禁用本机维护服务 |
| `POLVIS_DATA_MODE` | `json` | 推荐 `json`；`postgres` 为旧路径，当前不等价 |
| `POLVIS_DATASET_PATH` | `backend/app/data/dataset.json` | JSON 主数据路径；改动后与非默认路径会禁用维护服务 |
| `POLVIS_REDIS_URL` | 空 | 可选，如 `redis://127.0.0.1:6379/0`；不设置则只用 Memory LRU |
| `POLVIS_MEMORY_CACHE_TTL_SECONDS` | `60` | Memory LRU TTL 上限 |
| `POLVIS_CACHE_TTL_SECONDS` | `900` | Redis 默认 TTL（端点可覆盖） |
| `POLVIS_CACHE_MAX_ITEMS` | `512` | Memory LRU 最大条目 |
| `POLVIS_CORS_ORIGINS` | 本地 5173/4173 白名单 | 逗号分隔的允许来源 |
| `POLVIS_MAINTENANCE_TOKEN` | 空 | 仅本机维护写入需设置；生产应保持未设置 |
| `POLVIS_DATABASE_URL` | 本地 postgres 示例值 | 仅在 `POLVIS_DATA_MODE=postgres` 时使用，当前不推荐生产 |
| `POLVIS_API_PREFIX` | `/api/v1` | API 路径前缀 |
| `POLVIS_COVERAGE_START_FALLBACK` | `2012-11-08` | 覆盖起点兜底值 |

前端开发环境变量：`POLVIS_API_TARGET`（写入 `frontend/.env.local`，覆盖 Vite `/api` 代理目标，例如 `http://127.0.0.1:8011`）。

Compose 相关变量（仅历史/开发路径使用）：`POSTGRES_PASSWORD`、`API_PORT`、`WEB_PORT`，见 `.env.example`。

## 3. 本地启动（开发）

### 3.1 后端

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --port 8000
```

若 8000 被占用，改用 `--port 8011`，并在 `frontend/.env.local` 写：

```text
POLVIS_API_TARGET=http://127.0.0.1:8011
```

Windows 下若 Uvicorn reload 后旧进程仍残留，使用：

```bash
python scripts/dev_backend.py --port 8011
```

该脚本只重启它自己启动的本地工作进程。

### 3.2 前端

```bash
cd frontend
corepack pnpm install
corepack pnpm dev
```

打开 `http://127.0.0.1:5173`；Vite 将 `/api` 代理到后端。

## 4. 构建与生产启动

### 4.1 构建前端静态资源

```bash
cd frontend
corepack pnpm install --frozen-lockfile
corepack pnpm build
```

产物：`frontend/dist/`（含 `assets/` 与 `geo/`）。

### 4.2 启动后端（生产推荐）

```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers
```

环境变量建议：

```text
POLVIS_ENVIRONMENT=prod
POLVIS_DATA_MODE=json
POLVIS_DATASET_PATH=<部署目录>/backend/app/data/dataset.json
POLVIS_CORS_ORIGINS=https://<你的域名>
# 可选：POLVIS_REDIS_URL=redis://<host>:6379/0
```

注意：

- 若反向代理与后端同机，建议后端只监听 `127.0.0.1`，由反向代理对外提供 HTTPS。
- 多实例部署时，只有读端点可横向扩展；维护服务仅支持单进程本机模式。
- 生产保持 `POLVIS_ENVIRONMENT=prod` 且不要配置 `POLVIS_MAINTENANCE_TOKEN`。

### 4.3 反向代理要点

- `/` → `frontend/dist`（SPA fallback 到 `index.html`）
- `/api/` → FastAPI（保留 `/api/v1/...` 路径）
- `/geo/` 与 `/assets/` 可设置长缓存（见 `frontend/nginx.conf` 的示例）
- 转发 `Host`、`X-Forwarded-For`、`X-Forwarded-Proto`；后端使用 `--proxy-headers`
- 建议加 `X-Content-Type-Options`、`X-Frame-Options`、`Referrer-Policy` 响应头

## 5. 健康检查与验证

| 检查 | 期望 |
| --- | --- |
| `GET /healthz` | `{"status":"ok"}`（轻量存活检查，不暴露内部信息） |
| `GET /api/v1/health` | `status=ok`，`repository.backend=json`，`cache.layer=memory` 或 `memory+redis` |
| `GET /api/v1/meta` | 返回数据集 id 与覆盖范围 |
| `GET /` | 返回应用名、`docs`、`api`、`mode` |

上线后建议检查：

```bash
curl -fsS http://127.0.0.1:8000/healthz
curl -fsS http://127.0.0.1:8000/api/v1/health
curl -fsS "http://127.0.0.1:8000/api/v1/map/snapshot?date=2026-12-24" | head -c 200
```

运行版本核对（开发/验收）：

```bash
python scripts/check_term20.py docs/term20-current.json --live 8000 --live 8080
```

## 6. 数据更新与发布流程

当前 JSON 运行时的标准变更流程：

1. **准备与复核**：按 [data-write-rules.md](data-write-rules.md) 与 [data-governance.md](data-governance.md) 修改数据源/种子/受控脚本；不手改生成物。
2. **本地校验**：
   ```bash
   python scripts/validate_all.py
   python scripts/check_term20.py docs/term20-current.json
   python scripts/apply_term20_profiles.py
   cd backend && pytest -q
   cd ../frontend && pnpm test && pnpm build
   ```
3. **原子发布数据**：通过受控脚本或维护流程原子替换 `dataset.json`（临时文件 → fsync → `os.replace`）；JSON 文件 `mtime` 变化后服务会重新加载，缓存 key 含数据版本自然失效。
4. **通知/重启（如需要）**：若部署层做了额外进程缓存或静态预渲染，按部署方式重启或滚动刷新。
5. **发布后验证**：`/api/v1/health`、`/api/v1/meta`、关键快照与上线清单检查项。
6. **记录**：更新 `CHANGELOG.md`、必要的数据集版本号；如改变当前事实，同步 [status.md](status.md)。

维护接口（仅本机开发/测试用）：

- 入口见 [term20-maintenance.md](term20-maintenance.md)；
- 生产不提供；不要对外暴露 `/api/v1/maintenance/*`。

## 7. 回滚与备份

- **数据备份**：发布前备份 `backend/app/data/dataset.json`（及本机维护凭据目录 `.scrape/term20-history/`，如使用）。历史检查基线保存在 `docs/archive/baselines/` 与 `docs/term20-current.json`。
- **代码/静态资源回滚**：回退到上一个已验证构建与后端版本，再恢复对应 `dataset.json`。
- **维护回滚**：本机维护服务支持 `rollback`，但生产应通过离线发布/版本回退完成。
- **Redis**：缓存不是事实源；清空或按版本前缀 `SCAN` + `UNLINK` 即可重建，禁止 `KEYS *`。
- **回滚后验证**：重新执行健康检查与 [launch-checklist.md](launch-checklist.md) 的关键项。

## 8. 监控、日志与故障处理

- **日志**：后端使用标准 logging 输出到进程 stdout/stderr，交由部署平台采集；至少保留启动、请求错误、维护操作与 Redis 降级日志。
- **关键监控**：
  - `/healthz` 存活与 `/api/v1/health` 状态；
  - HTTP 5xx 比例与 `/api/v1/map/snapshot` 延迟；
  - `X-Cache` 命中情况（Memory/Redis）；
  - Redis 连接与降级日志；
  - 进程内存与 `dataset.json` 版本变化。
- **常见故障**：

| 现象 | 处理 |
| --- | --- |
| Redis 不可用 | 自动降级到 Memory LRU；检查 `POLVIS_REDIS_URL` 与网络，告警即可 |
| `POLVIS_DATA_MODE=postgres` 启动失败 | 当前 PostgreSQL 路径非推荐生产路径；改回 `json` 或先完成 SQL 对齐 |
| 维护接口 404/403 | 生产禁用属预期；确认环境/模式/路径/token 是否符合本机维护条件 |
| 日期越界 422 | 按 API 约定使用覆盖范围内日期；前端会提示/clamp |
| 数据更新后未生效 | 确认 `dataset.json` 已原子替换且 mtime 变化；必要时重启后端并清缓存 |
| 静态资源 404 | 确认 `frontend/dist` 内容与反向代理根目录、SPA fallback 配置 |

## 9. 明确不推荐的路径

### 9.1 PostgreSQL / SQL 运行时（当前）

- `infra/initdb/` 仍是旧省级表结构，未覆盖统一时态、中央机构、质量中心、维护与关系能力；
- `SqlRepository` 与当前服务契约不兼容，`docker-compose.yml` 的 `POLVIS_DATA_MODE=postgres` 不能视为等价部署；
- 若未来恢复 SQL 路径，先完成 [database.md](database.md)「边界与后续」的对齐与双读测试。

### 9.2 Docker Compose（历史/开发用）

```bash
cp .env.example .env
docker compose up --build
```

- 仅用于历史/开发演示（PostGIS + Redis + API + Nginx）；
- 当前 Compose 设置 `POLVIS_DATA_MODE=postgres`，**不要直接作为生产上线方案**；
- 若只是为了本地零依赖运行，使用 §3 的 JSON 方式即可。

## 10. 安全与合规

- 只读 API 为默认能力；不要在生产暴露维护写接口。
- 通过 HTTPS 反向代理对外提供服务；CORS 仅白名单允许来源。
- 不采集、不展示非公开个人信息；页面常驻演示/免责声明（见根 [README.md](../README.md)）。
- 备份与日志注意不要泄露 `.env`、`POLVIS_DATABASE_URL`、`POLVIS_MAINTENANCE_TOKEN`。
- 密钥只通过环境变量/部署平台注入，不写入仓库。

## 11. 相关文档

- [上线检查清单](launch-checklist.md)
- [当前状态与基线](status.md)
- [系统架构](architecture.md)
- [API 规范](api.md)
- [性能与缓存](performance.md)
- [数据库设计与旧 SQL 路径](database.md)
- [二十届本机维护说明](term20-maintenance.md)
- [术语表](glossary.md)
