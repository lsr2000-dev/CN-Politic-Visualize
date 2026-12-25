# 上线检查清单

> **状态**：活动（发布前检查）  
> **审阅日期**：2026-12-25  
> **使用方式**：发布前逐项勾选；标「阻断」项未满足时不得上线。当前数据/覆盖率/质量数字见 [status.md](status.md)，不要在本清单复制具体数值。  
> **相关文档**：[deployment.md](deployment.md)、[status.md](status.md)、[roadmap.md](roadmap.md)、[data-write-rules.md](data-write-rules.md)。

## 1. 必须阻断上线（Blocker）

### 1.1 校验与测试

- [ ] `python scripts/validate_all.py` 通过（schema / dataset / central 均 0 问题）
- [ ] `python scripts/check_term20.py docs/term20-current.json` 通过
- [ ] `python scripts/apply_term20_profiles.py` 通过（`BIO-20 profile references checked`）
- [ ] `python scripts/check_docs.py` 通过（无断链、状态头/横幅齐全）
- [ ] `cd backend && pytest -q` 全通过
- [ ] `cd frontend && pnpm test && pnpm build` 通过
- [ ] 未手改生成物：`backend/app/data/central.json`、`docs/term20-profile-audit.md`、`docs/archive/baselines/*`

### 1.2 数据与主数据边界

- [ ] `backend/app/data/dataset.json` 是唯一运行时主数据；未出现第二套手工副本
- [ ] `central.json` 由 `scripts/build_central.py` 生成；若本轮改中央数据，已执行 build + import 并重跑校验
- [ ] 已发布的 `position_uid`、`officer.id` 未被修改或复用
- [ ] 所有 `tenures` 的 `verified=true` 均有官方/官方媒体来源与定位（由校验脚本保证）
- [ ] 未出现无 `source_id` 的任职、无来源的 `verified=true`、按姓名合并或编造日期/人员
- [ ] 隐藏/测试数据未混入生产 `dataset.json`

### 1.3 运行时与配置

- [ ] `POLVIS_ENVIRONMENT=prod`
- [ ] `POLVIS_DATA_MODE=json`（默认且当前唯一验证过的路径）
- [ ] `POLVIS_DATASET_PATH` 指向生产 `dataset.json`，文件可读且版本正确
- [ ] 未启用本机维护写能力：`POLVIS_MAINTENANCE_TOKEN` 未设置，`/api/v1/maintenance/*` 不对外可用
- [ ] `POLVIS_CORS_ORIGINS` 仅包含实际域名；未使用 `*`
- [ ] 若启用 Redis：`POLVIS_REDIS_URL` 可用，或已确认故障可自动降级到 Memory LRU
- [ ] 若未启用 Redis：确认 `/api/v1/health` 返回 `cache.layer=memory` 符合预期
- [ ] **未**将 `POLVIS_DATA_MODE=postgres` / `docker-compose.yml` 的 PostgreSQL 路径当作生产等价方案（当前未对齐统一时态与中央/质量能力）

### 1.4 构建与部署

- [ ] 前端 `frontend/dist/` 来自当前提交的 `pnpm build` 产物
- [ ] 反向代理配置：`/` 指向静态资源并 SPA fallback；`/api/` 反代到后端；`/geo/` 可访问
- [ ] 后端仅监听预期地址（同机反代时建议 `127.0.0.1`），HTTPS 终止在反代
- [ ] 已设置 `X-Content-Type-Options`、`X-Frame-Options`、`Referrer-Policy`（或平台等价安全头）
- [ ] 进程随部署方式可自动重启（systemd/容器/平台进程管理）
- [ ] 发布前已备份 `dataset.json` 与上一版构建/配置

### 1.5 上线后可立即验证

- [ ] `GET /healthz` 返回 `{"status":"ok"}`
- [ ] `GET /api/v1/health`：`status=ok`，`repository.backend=json`，缓存层符合预期
- [ ] `GET /api/v1/meta` 返回预期数据集 id 与覆盖范围
- [ ] `GET /api/v1/map/snapshot?date=<覆盖内日期>` 返回 200，字段完整
- [ ] `GET /api/v1/coverage`、`GET /api/v1/quality`、`GET /api/v1/quality/term20` 可访问
- [ ] 首页能加载地图、时间轴、GeoJSON；关键视图（省详情、官员档案、中央机构/委员会、质量中心）可打开
- [ ] 页面可见数据截止日、演示/非权威声明与纠错入口
- [ ] 回滚演练：确认上一版静态资源与数据可恢复（至少明确操作人/步骤）

## 2. 上线前应确认但不阻断（按发布范围）

- [ ] 已阅读 [status.md](status.md) 的「已知限制」，并确认不会对用户造成误导
- [ ] 当前 `status=demo` 的数据性质已对目标用户说明（生产替换/逐条复核要求见 [data-governance.md](data-governance.md)）
- [ ] 已知数据缺口（如缺简历、未核验任职、机构正职待补）在页面或说明中不构成错误结论
- [ ] 若本次发布涉及 API/前端变更：`docs/api.md`、`docs/architecture.md` 已同步
- [ ] 若本次发布涉及数据更新：`docs/status.md`、`CHANGELOG.md`、必要时 `docs/term20-current.json` 已同步
- [ ] 若本次发布涉及中央机构：已按 `scripts/central_seed.py` 流程重建，未手改 `central.json`
- [ ] 若本次发布涉及文档：`docs/README.md` 索引与链接已同步
- [ ] 页面默认指标、术语与数据口径与 [frontend-exploration-plan.md](frontend-exploration-plan.md) / [roadmap.md](roadmap.md) 中的未完成项一致（未完成项不宣称已完成）
- [ ] 响应/页面展示来源与证据入口可用（至少关键页面可追溯）

## 3. 上线首日观察项

- [ ] 访问日志正常，5xx 比例无异常上升
- [ ] `/api/v1/health` 持续正常；Redis 无反复降级日志
- [ ] `/api/v1/map/snapshot`、`/api/v1/officers/{id}` 等热点接口延迟与体积在可接受范围
- [ ] `X-Data-Version` 在数据更新后变化，页面可拿到新数据
- [ ] 纠错/反馈入口信息可收集
- [ ] 若发现数据错误：按 [data-governance.md](data-governance.md) 的纠错流程留痕，不直接手改生产数据

## 4. 上线后治理（不阻断本次发布）

- [ ] 按 [roadmap.md](roadmap.md) 继续 P0/P1 事项（BIO-20 缺失资料、M3–M5 资料与简历、质量 priority 1 剩余 5 项、前端 UI-10 真机与首次使用者验证）
- [ ] 补齐长期数据治理项：网页存档、完整履历、退休/病逝事件、外部事实复核
- [ ] 完善真实浏览器性能监控与告警（只读路径性能回归基线已由 `scripts/perf_check.py` 纳入 CI）
- [ ] 评估 SQL 运行时/地市县级扩展前，先完成 [database.md](database.md) 与 [unified-data-model.md](unified-data-model.md) 的对齐设计

## 5. 发布记录

每次上线建议记录：

- 发布版本/提交、日期、操作人；
- 数据集 id 与 `dataset.json` 摘要/版本；
- 本次执行的校验结果（链接 `status.md` 或 CI 记录）；
- 已知未闭环项与回滚方式；
- 上线后观察结论。
