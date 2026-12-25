# 性能与缓存

> **状态**：活动  
> **审阅日期**：2026-12-25  
> **当前运行时**：默认 JSON 主数据 + 进程内 Memory LRU；Redis 为可选层；PostgreSQL 路径尚未对齐统一时态。当前基线见 [status.md](status.md)。本文中的数字为设计目标或历史测量，具体实现以代码为准。  
> **一句话**：记录性能目标、前端请求节流/ETag、后端缓存层级、key/TTL 与 HTTP 缓存现状。  
> **适用场景**：优化快照接口/时间轴交互、核对缓存头与失效语义、规划性能回归。  
> **不适用/边界**：当前为 JSON 运行时代表性只读路径基线；CPU/浏览器 LCP 等真机指标仍需独立测量；旧 SQL 物化表为设计提案，未实现。  
> **相关文档**：[architecture.md](architecture.md)、[api.md](api.md)、[deployment.md](deployment.md)。

## 1. 目标与负载假设

| 指标 | 目标 |
| --- | --- |
| 快照接口（缓存命中） | p95 < 50ms |
| 快照接口（回源主数据） | p95 < 300ms |
| 首屏可交互（4G） | < 2.5s |
| 时间轴拖拽 | 55–60fps，无长任务 > 50ms |
| 连续拖动请求数 | ≤ 3 次/秒/用户 |
| 单日快照体积 | ~120KB JSON，gzip 后 ~25KB |

规模假设：31 省 × 4 套班子 ≈ 120 条正职在任记录；当前全库 1,643 段任职（见 [status.md](status.md)）。地市/县级扩展会显著增加数据量，属于后续评估项。

## 2. 前端：把“每帧”与“每次请求”解耦

### 2.1 拖拽链路

```text
pointermove (60–120Hz)
  → timeline.setDate()            纯内存
  → CSS transform / left 更新     合成层，不触发布局
  → debounce 180ms / maxWait 420ms
  → map.loadSnapshot()            每 420ms 最多一次
  → AbortController.abort()       取消上一请求
  → ETag → 304 或 120KB JSON
  → chart.setOption({series:[{data}]})  只更新数据
```

`useSnapshotSync` 使用 debounce + `maxWait=420ms`：

- 不是为了固定频率轮询，而是停顿后尽快得到最终日期，同时长拖动时不至于长时间不刷新。
- `currentDate` 是字符串，浅监听即可，不对 snapshot 大对象做深监听。
- 地图只监听 `map.snapshot`，避免每帧 `setOption`。

### 2.2 请求层

- **AbortController + 请求序号**：每次请求前取消上一个，并丢弃乱序响应，防止旧日期覆盖新日期。
- **ETag 缓存**：前端 `api/client.ts` 的 `snapshotCache` 按日期缓存 `{data, etag}`，容量上限 `MAX_CACHED_SNAPSHOTS = 48`；超过上限删除最早插入的条目（按插入顺序淘汰，不是严格 LRU）。重复访问同一日期携带 `If-None-Match` 并可复用 304；`force` 时跳过条件请求。
- **错误不打断交互**：保留旧 snapshot，顶部显示细进度条；错误状态可重试。
- **范围校验**：日期越界或超出覆盖范围时按 API 语义提示，不清空当前可视化。

### 2.3 ECharts 与渲染

- 按需引入图表组件，避免整包引入 ECharts。
- 首次 `setOption` 全量；后续只更新数据系列与 markPoint。
- 更新动画使用约 420ms 缓动，避免 31 省同时剧烈过渡。
- 缩放/平移由 ECharts `roam` 内部处理，不触发 Vue 高频更新。
- 容器尺寸变化用 `ResizeObserver` + 防抖。
- 大型 GeoJSON/图表实例放 `shallowRef`，避免 Vue 深度代理。
- 面板折叠使用轻量 DOM 保留；重内容（全屏席位条带等）延迟请求。
- 所有动画尊重 `prefers-reduced-motion`。

### 2.4 首屏

- GeoJSON 置入 `frontend/public/geo/`，静态资源缓存由开发服务器/反向代理控制。
- 启动顺序：`meta` 与 GeoJSON 并行 → 首张快照 → 渲染；Boot 遮罩显示进度。
- 后续可考虑 TopoJSON 或按需加载地市边界，但当前未实现。

## 3. 后端：缓存分层与键设计

### 3.1 当前实现

```text
请求 → MemoryLRU（进程内，最多 512 项，TTL 上限 60s）
     → 可选 Redis（POLVIS_REDIS_URL，默认 900s；按端点可覆盖，另加 0–120s 抖动）
     → JsonRepository（默认）或 SqlRepository（旧路径）
```

- 默认不连接 Redis，`/api/v1/health` 返回 `cache.layer=memory`。
- Memory LRU 吸收同实例瞬时重复请求；Redis 用于跨实例共享。
- 写入 Memory LRU 时 TTL 取 `min(传入 TTL, memory_cache_ttl_seconds=60)`，因此即使是默认 900s 的 Redis 项，进程内也只保留 60s；`/directory` 与 `/coverage` 分别显式传入 30s、60s。
- Redis 连接/读写异常会记录日志并临时禁用 30 秒后自动重试，不阻塞请求。
- 缓存只存序列化响应，不是事实源；数据版本/摘要变化后缓存自然失效。

### 3.2 Key 设计

当前实现（`services/query.py` 的 `_key`）的通用 key 为：

```text
polvis:{dataset_id}:{version}:{prefix}:{scope}
meta 特例：polvis:{dataset_id}:{version}:meta:v5
```

其中 `version` 为 `repo.dataset_version`，`prefix` 是前两个参数以 `:` 拼接，`scope` 是全部参数加版本标记后的 SHA-1 前 12 位；缓存 key 随数据集版本变化自动隔离。`core/cache.py` 顶部注释中的旧示例键仅作历史参考。

| 用途 | 说明 / TTL |
| --- | --- |
| `meta` | 元信息；Memory 60s / Redis 900s（`generated_at` 命中期间不变） |
| `snap:{date}:…` | 时点快照；默认 Memory 60s / Redis 900s |
| `region-timeline:{code}:…` | 省级席位更替；scope 含起止日期 |
| `seat:{code}:…` | 单席位历史；scope 含 `seat_key` 与 `as_of` |
| `career:{id}:…` | 个人履历；scope 含起止日期 |
| `directory:{date}:…` | `/directory`；显式 TTL 30s |
| `coverage:{date}` | `/coverage`；显式 TTL 60s |

- `scope` 使用参数摘要而非拼接长参数串，降低 key 长度。
- Redis TTL 带 0–120s 抖动，减少同批 key 同时过期；Memory 不使用抖动但始终封顶 60s。

### 3.3 防击穿 / 防穿透 / 雪崩

- 当前依赖短 TTL + 进程 LRU；高并发下可补 singleflight 或 Redis 分布式锁（规划）。
- 不存在的实体返回 404，不缓存；非法参数由 API 立即 422。
- Redis 整体故障时快速降级到 Memory LRU。
- 快照体积约百 KB 量级可接受；不要用大 Hash 分解存储单条 span。

### 3.4 HTTP 缓存

- `ETag` 为响应体 SHA-1 前 20 位；`If-None-Match` 命中返回 304。
- 当前 API 返回 `Cache-Control: no-cache, max-age=0, must-revalidate`，通过 ETag 条件请求复用（与旧的 `public, max-age=60` 设计目标不同，以代码为准）。
- 静态资源（`/assets/*`、`/geo/*`）可由部署层设置长期缓存。

### 3.5 回归基线（term20 第 14 项，2026-12-25）

`scripts/perf_check.py` 使用 TestClient 对代表性只读路径做冷/热两次请求，记录耗时、响应体大小与快照 ETag 304；预算与脚本一同纳入 CI（`data-and-backend` job）。当前样本（JSON 模式，2026.10 数据集，约 1.15k 官员 / 1.65k 任职）：

| 样本 | 冷请求 | 热请求 | 响应体 | 预算 |
| --- | ---: | ---: | ---: | --- |
| `/meta` | ~6 ms | ~5 ms | 4 KB | 2.5 s / 150 KB |
| `/map/snapshot` | ~88 ms | ~11 ms | 189 KB | 5 s / 600 KB |
| `/officers/{id}/career` | ~5 ms | ~6 ms | 2 KB | 2.5 s / 100 KB |
| `/temporal/committee/evolution` | ~14 ms | ~12 ms | 220 KB | 5 s / 2.5 MB |
| `/temporal/committee/evolution`（`known_at` 历史回放） | ~32 ms | ~25 ms | 194 KB | 5 s / 2 MB |
| `/temporal/diff`（三中全会） | ~118 ms | ~24 ms | 3 KB | 5 s / 500 KB |
| `/quality/term20` | ~908 ms | ~918 ms | 1.03 MB | 5 s / 4 MB |
| `/quality?page=1&page_size=30&group=tenures` | ~130 ms | ~102 ms | 217 KB | 2.5 s / 250 KB |
| `/central/institutions/party:central_committee` | ~21 ms | ~24 ms | 243 KB | 5 s / 2 MB |
| `/directory?page=1&page_size=50` | ~585 ms | ~6 ms | 50 KB | 2.5 s / 300 KB |

说明：冷请求包含首次 JSON 加载/索引构建与缓存未命中；TestClient 为进程内调用，数值用于相对回归而非线上延迟 SLA。快照请求带 `If-None-Match` 返回 304 已验证。`/quality/term20` 仍为整包清单（约 1 MB），后续可复用 `/quality` 分页模式；当前生产构建 `index` chunk 约 124 KB / gzip 43.0 KB，ECharts 独立 chunk 约 433 KB / gzip 145.7 KB。

## 4. 数据库（旧 SQL 路径 / 设计参考）

> 当前默认运行时是 JSON，不存在每次请求的 PostgreSQL 查询。下面仅描述若恢复 SQL 运行时需要的设计；`infra/initdb/01_schema.sql` 尚未对齐统一时态模型，见 [database.md](database.md)。

### 4.1 时点查询

- 设计使用 `period daterange` 生成列 + GiST 排他/索引进行 `period @> date` 查询。
- 避免用 `start_date <= d AND (end_date IS NULL OR end_date >= d)` 导致无法稳定利用 GiST。
- 当前 JSON 运行时在内存索引上做区间判断，不依赖该 SQL。

### 4.2 热点日期物化

可对党代会/两会等高频日期离线物化快照表（设计预留，未实现）：

```sql
CREATE TABLE polvis.province_snapshots (
  as_of date NOT NULL,
  region_code varchar(12) NOT NULL,
  payload jsonb NOT NULL,
  PRIMARY KEY (as_of, region_code)
);
```

### 4.3 其他

- 连接池、只读副本、`pg_stat_statements` 为未来 SQL 部署项。
- 地市/县级扩展后再评估分区或分表。

## 5. 缓存与数据失效

1. 当前 JSON 运行时：替换 `dataset.json` 或维护发布后重建服务/刷新内部版本；响应 key 含数据版本或摘要。
2. Redis（若启用）按版本前缀自然过期；紧急清理使用 `SCAN` + `UNLINK`，禁止 `KEYS *`。
3. 维护服务发布/回滚后需重启或刷新进程内缓存，再执行回归校验。
4. 旧 SQL 设计中的 `dataset_versions` 发布失效流程尚未接入当前 JSON 运行时。

## 6. 度量与压测

```bash
# 后端健康与缓存
curl -s http://127.0.0.1:8000/api/v1/health | jq

# 压测示例（脚本不在当前仓库时需自行准备）
k6 run scripts/load-test.js
autocannon -c 50 -d 30 "http://127.0.0.1:8000/api/v1/map/snapshot?date=2017-10-25"

# 前端
pnpm build && pnpm preview
# Chrome DevTools → Performance → 拖动时间轴 10s，检查 Long Tasks / Layout Shift
```

关键指标：

- `X-Cache` HIT 比例与 `/health` 缓存命中率。
- 单次快照响应体积与 gzip 体积。
- Redis（启用时）内存、命中率与 RTT；故障降级日志。
- 浏览器 `PerformanceObserver` 的 `longtask` 与交互延迟。
- `scripts/perf_check.py` 已完成只读路径的冷/热耗时、响应体与 ETag 304 回归基线并纳入 CI；真实浏览器 LCP / 交互长任务与热重载仍需人工复测（见 [term20-execution-plan.md](term20-execution-plan.md) 第 14 项）。
