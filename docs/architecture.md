# 系统架构

> **状态**：活动  
> **审阅日期**：2026-12-26  
> **当前基线**：见 [status.md](status.md)。接口清单见 [api.md](api.md)，数据规则见 [data-write-rules.md](data-write-rules.md)。  
> **一句话**：说明当前 JSON 运行时下的前后端分层、数据流、缓存、关键决策与部署限制。  
> **适用场景**：开发后端/前端、理解读路径与维护写入边界、评估扩展点。  
> **不适用/边界**：旧 SQL/PostgreSQL 结构见 [database.md](database.md)，内容不是当前已验证路径；上线步骤见 [deployment.md](deployment.md)。  
> **相关文档**：[api.md](api.md)、[performance.md](performance.md)、[institution-detail-contract.md](institution-detail-contract.md)、[deployment.md](deployment.md)。

## 1. 目标与约束

**目标**：给定任意 `as_of` 日期（`2012-11-08` 起），以稳定 ID 返回省级四套班子、中央机构、委员会资格、机构关系与人员履历；支持从地图 → 省/席位 → 人物 → 跨省履历与证据的逐层穿透。

**当前范围**：

- 省级 31 个行政区四套班子正职与相关任职（覆盖至当前数据截止日）；
- 中央机构、二十届中央委员会统一时态、机构沿革与权责关系、质量中心与本机维护；
- 统一时态名册已覆盖 `cc:18`/`cc:19`/`cc:20`（`/temporal` 接口支持三届；旧 `/central` 历史日期保留 legacy 兼容投影），M3–M5 资料/简历待推进，见 [term18-19-execution-plan.md](term18-19-execution-plan.md)；
- 首页独立「会议资料」只读弹窗：读取 `frontend/public/data/party-meetings.json`（260 场、7 种会议类型，由 `scripts/build_party_meetings.py` 从 Reference 资料生成），不参与主数据、时间轴、API 或统计计算。

**非目标（当前版本）**：地级市/县级全量数据、中央部委全量履历、实时新闻抓取、用户账号体系、生产可用的 SQL 时态后端。

**硬约束**：

1. 政治类数据必须可追溯、可修订、可回滚，不能“猜测补全”。
2. 时间语义必须唯一：一次查询只对应一个明确范围；代理/兼任不能被折叠成普通任职。
3. 交互必须流畅：拖动时间轴时不能每个 `pointermove` 都发请求或重绘地图。
4. 前端只消费后端给出的稳定 ID 与标签，不按标题/姓名合并，不自判政治层级。

## 2. 总体架构

```mermaid
flowchart TB
  subgraph Client["浏览器（Vue 3 SPA）"]
    Header[AppHeader / SearchPalette]
    Stage[MapStage / ChinaMap / TimelineScrubber]
    Panel[DetailPanel / RegionDetail]
    Drawers[DetailDrawer / OfficerDrawer / SeatDrawer / 机构抽屉]
    Views[DirectoryView / OrganizationGraph / CommitteeEvolution / QualityCenter / CompareOverlay]
  end

  subgraph Edge["边缘层（可选）"]
    Vite[Vite dev proxy]
    Nginx[Nginx 静态资源与 /api 反代]
  end

  subgraph App["应用层（FastAPI）"]
    API["api/v1.py · api/temporal.py · api/maintenance.py"]
    Svc["services：query / central / committee_evolution / dossier / organization_graph / organization_history / quality / maintenance"]
    Temporal["temporal：time_rules / publication / versions / resume / committees / membership / roster / evidence / query"]
    Repo{Repository}
    Cache["CacheLayer：Memory LRU（默认 60s/512）→ 可选 Redis"]
  end

  subgraph Data["数据层"]
    JSON[("backend/app/data/dataset.json<br/>唯一运行时主数据")]
    Build["central.json<br/>构建产物"]
    PG[("PostgreSQL + PostGIS<br/>旧省级表结构，未对齐统一时态")]
  end

  Client --> Vite --> API
  Client -.-> Nginx -.-> API
  API --> Svc --> Temporal
  Svc --> Repo
  Svc --> Cache
  Repo -->|"POLVIS_DATA_MODE=json（默认）"| JSON
  Repo -->|"POLVIS_DATA_MODE=postgres（旧路径）"| PG
  Build --> JSON
```

### 2.1 运行时事实

- **默认 JSON 运行时**：`POLVIS_DATA_MODE=json`，`JsonRepository` 直接读取 `backend/app/data/dataset.json`；`central.json`、`vocabulary.json` 等作为构建/配置输入，不是独立运行时副本。
- **Redis 可选**：默认只有进程内 Memory LRU；设置 `POLVIS_REDIS_URL` 才启用 Redis，故障时自动降级，见 `core/cache.py`。
- **SQL 路径仍不完整，且 `SqlRepository` 与当前服务契约不兼容**：`SqlRepository` 缺少 `QueryService._key()` 依赖的 `reload_if_changed()` 与 `dataset_version`；中央机构、`/quality`、`/quality/term20` 以及统一时态/关系等能力直接读取 `dataset.json` 或 JSON 侧索引，并未切换到 SQL。`SqlRepository` 当前只覆盖旧省级表结构。`docker-compose.yml` 虽设置 `POLVIS_DATA_MODE=postgres`，但不能视为与 JSON 等价的已验证部署；PostgreSQL 模式命中缓存端点的代码路径存在 `AttributeError` 风险。
- **构建产物**：`backend/app/data/central.json` 由 `scripts/build_central.py` 生成，禁止手改；修改中央机构需编辑 `scripts/central_seed.py` 后重建导入。

## 3. 后端分层与模块

```text
api/v1.py                 省级/中央/质量/覆盖/名册/名册对比/健康等路由
api/temporal.py           统一时态人员、岗位、机构、关系、委员会、证据查询
api/maintenance.py        本机二十届补充事实维护（默认关闭写入）
services/query.py         省级切片、任期、甘特、目录、覆盖、比较
services/central.py       中央机构、委员会名单、中央概览
services/committee_evolution.py    委员会资格历史与成员变动
services/dossier.py       人物完整履历与证据
services/organization_graph.py     机构关系图谱
services/organization_history.py   机构沿革与岗位历任
services/institution_contract.py   统一机构详情契约（当前仅 central）
services/quality.py       全库质量与覆盖审计
services/quality_term20.py 二十届问题清单
services/maintenance.py   本机草稿、预览、审核、发布、回滚
temporal/*                统一时间规则、公开日过滤、版本、简历、委员、名册、证据
repositories/*            JSON 实现与旧 PostgreSQL 实现
core/cache.py             Memory LRU + 可选 Redis 两级缓存
core/config.py            环境变量（POLVIS_*）
core/vocabulary.py        词汇表读取与标签
```

- **Service 层统一输出语义**：响应形状（团队分组、`headline`、`metrics`、`lanes`、证据列表）是产品语义，不直接暴露数据结构。
- **缓存不是事实源**：缓存 key 包含数据集 ID、JSON 文件 `mtime_ns` 版本段与查询参数摘要（`polvis:{dataset_id}:{version}:{prefix}:{sha1[:12]}`）；数据集替换后自然失效。`/health` 暴露仓储与缓存状态；缓存 key/TTL 细节统一见 [performance.md](performance.md)。
- **维护写入边界**：维护只在 `environment != prod`、`data_mode=json`、使用默认数据路径时启用；默认禁止写入，需显式设置 `POLVIS_MAINTENANCE_TOKEN`。详见 [term20-maintenance.md](term20-maintenance.md)。

## 4. 读路径：拖动时间轴与前端视图

```mermaid
sequenceDiagram
  autonumber
  participant U as 用户
  participant TL as TimelineScrubber
  participant TS as timeline store
  participant MS as map store
  participant API as FastAPI
  participant C as Cache（Memory/Redis）
  participant R as JsonRepository

  U->>TL: pointerdown / pointermove
  TL->>TS: setDate(day)（每帧只改内存）
  Note over TL,TS: 不请求；Thumb 用 rAF/transition 平滑
  TS-->>MS: watch currentDate（debounce 180ms / maxWait 420ms）
  MS->>API: GET /api/v1/map/snapshot?date=...
  API->>C: 读取响应缓存
  alt 命中
    C-->>API: JSON
  else 未命中
    API->>R: 时点切片（JSON 内存索引）
    R-->>API: 31 省 × 四套班子
    API->>C: 写入（TTL 60s / 可选 Redis）
  end
  API-->>MS: 200 + ETag + X-Cache
  MS->>MS: 替换 snapshot
  MS-->>Stage: 响应式更新
  Stage->>Stage: chart.setOption({series:[{data}]})
```

关键点：

1. **指针帧与请求解耦**：`pointermove` 只更新 Pinia 的 `currentDate`；请求由 `useSnapshotSync` 的 debounce/maxWait 触发。
2. **过期请求取消**：`map.loadSnapshot` 内部中止上一个请求并用递增序号丢弃乱序响应。
3. **ETag/304**：重复访问同一日期可返回 304。
4. **地图只更新数据**：`ChinaMap` 首次 `setOption` 后只更新数据系列，避免重建 geo 组件闪烁。
5. **范围语义**：观察日超出数据覆盖时返回最后已知状态并标记，前端提示“待更新”；日期越界由后端 422，前端 clamp 到允许范围。

## 5. 前端状态与视图架构

```mermaid
flowchart LR
  subgraph Stores
    TS[stores/timeline<br/>currentDate / range / playing]
    MS[stores/map<br/>snapshot / selectedRegion / viewMode / metric / pins]
    AS[stores/app<br/>meta / geo / boot / overlay 状态]
    OS[useOfficerStore<br/>从 stores/app.ts 导出]
    CS[stores/central<br/>中央机构与委员会数据]
    DS[stores/directory<br/>名册筛选与分页]
    CH[stores/changes<br/>双时点变化]
    EP[stores/entityPanel<br/>统一实体面板状态]
  end
  TS -->|"debounced date"| MS
  AS -->|bootstrap| TS
  AS -->|bootstrap| MS
  MS --> API[(api/client)]
  OS --> API
  CS --> API
  DS --> API
  CH --> API
  EP --> API
```

当前 `frontend/src/stores/` 共 7 个文件、8 个 store 导出：`app.ts` 导出 `useAppStore` 与 `useOfficerStore`，另有 `timeline.ts`、`map.ts`、`central.ts`、`directory.ts`、`changes.ts`、`entityPanel.ts`。

- **`currentDate` 单一事实源**：只存在 timeline store；组件不持有独立日期副本。
- **URL 同步**：`useUrlState` 持久化 `date/region/view/directory/compare/panel/root/team/officer` 等主要入口；筛选词与缩放当前不写入 URL（见路线图）。
- **选择省份不触发新请求**：地图快照一次返回 31 省；点击切换 `selectedRegionCode`。
- **抽屉互斥**：官员与席位等详情抽屉按统一状态开合，避免遮罩叠加。
- **模态焦点**：统一使用 `<dialog>.showModal()` 或 `composables/useFocusTrap.ts`；自定义弹层负责初始焦点、Tab 循环与关闭后焦点恢复。

组件视图（以 `frontend/src/App.vue` 为准）：

| 视图/组件 | 作用 |
| --- | --- |
| `AppHeader` / `SearchPalette` / `HelpDialog` / `FeedbackDialog` | 导航、检索、帮助、纠错入口 |
| `MapStage` / `ChinaMap` / `TimelineScrubber` | 地图、时间轴、指标与图例 |
| `DetailPanel` / `RegionDetail` / `CompareTray` | 省级详情、三视图外壳（sidebar/floating/fullscreen）、对比盘 |
| `DetailDrawer` / `InstitutionDrawer` / `OfficerDrawer` / `SeatDrawer` | 人员、席位、机构详情与履历甘特图 |
| `central/*`（`CentralPanel` / `CentralBlock` / `CentralOrgChart` / `CentralOrgNode` / `CentralTeamDetail` / `CentralInstitutionDetail` / `CentralPinnedBar` / `CentralCommitteeBadge` / `PartyRoleBadge` / `RosterEvidence`） | 中央机构概览、团队/机构详情、机构树、钉住栏与身份/证据说明 |
| `OrganizationGraph` / `OrganizationHistory` / `GraphCanvas` / `OrganizationCitation` | 机构关系图谱、机构沿革与岗位历任 |
| `CommitteeEvolution` / `CommitteeOverview` / `CommitteeBreakdown` | 中央委员会资格历史与成员变动 |
| `QualityCenter` / `TermQuality` / `TermMaintenance` / `MaintenanceForm` / `DossierEvidence` / `TermDossier` | 数据质量、覆盖、证据核查与二十届补充事实维护 |
| `DirectoryView` / `CompareOverlay` | 全国官员名册、双时点对比 |
| `MeetingReferenceButton` / `MeetingReferenceDialog` | 首页会议资料入口与独立只读参考弹窗（260 场：党代会、中央全会、全国代表会议、政治局会议、政治局常委会议、中央工作会议、文革碰头会） |

### 5.1 省级面板三视图

三视图不是三套内容，而是同一个 `RegionDetail` 的外壳切换：

| 模式 | 定位 | 布局 |
| --- | --- | --- |
| sidebar | `relative`（桌面）/ `fixed`（移动） | 单列手风琴 |
| floating | `fixed` + 指针拖拽 + 视口钳制 | 单列，max-height 受时间轴让位 |
| fullscreen | `fixed inset-x-0 top-16` | 头部大字号 + 2×2 班子 + 席位更替条带 |

## 6. 关键设计决策

| 决策 | 选择 | 理由 / 代价 |
| --- | --- | --- |
| 主数据 | 单一 JSON 文件 + 原子替换 | 零依赖启动与可审计差异；规模增长后需评估 SQL 对齐 |
| 时态建模 | 区间事实 + 精度/状态；统一时态另建事实集合 | 时点查询语义单一；写入时必须保证区间规则 |
| 代理任职 | 独立记录 + `is_acting` | 保留“代省长”历史；与正式记录并列 |
| 兼任 | `is_concurrent` | 省委书记兼人大主任不被误判为两次任职 |
| 席位 | `positions` 稳定 `position_uid` / `seat_id` | 岗位名称可随改革变化，历史记录保留快照 |
| 缓存 | 响应级缓存，key 含数据集版本 | 简单、可直接 304；数据修订后整版失效 |
| 地图 | ECharts `map` series + GeoJSON | 体积小、交互够用 |
| 甘特 | 手写 CSS/SVG 布局 | 无额外依赖、完全可控 |
| 名册 | 实时 `/directory` + 缓存 | 由 Python 服务基于 JSON 主数据计算；数据导入后版本变化即更新 |
| 证据 | `profile_evidence` / 字段证据 / 原文 locator | 未核验字段不展示为确定值 |

## 7. 失败模式与降级

| 故障 | 行为 |
| --- | --- |
| Redis 不可用 | `CacheLayer` 捕获异常并降级到进程 LRU；接口不报错 |
| PostgreSQL 连接失败 | `data_mode=postgres` 启动即失败（fail fast），不静默回退到 JSON |
| 快照请求超时/取消 | 前端保留上一次 snapshot，显示加载状态并可重试 |
| 地图 GeoJSON 加载失败 | Boot 层显示错误，不进入半渲染状态 |
| 日期越界 | 后端 422；前端 clamp / 提示 |
| 超出数据覆盖 | 返回最后已知状态并标记，UI 标注「待更新」 |
| 维护未配置/非本机/非默认数据路径 | 返回 403/404，不提供写入 |

## 8. 部署与扩展限制

- **本地零依赖**：Vite + FastAPI + JSON，默认缓存为内存。
- **Compose（历史/开发用）**：`docker-compose.yml` 配置 PostgreSQL + Redis + API + Nginx，但 API 的 PostgreSQL/SQL 路径尚未覆盖统一时态与中央等新能力；使用前必须完成对齐与双读测试。
- **水平扩展**：API 目前无状态（维护模式除外）；若多副本共享缓存需启用 Redis；维护服务只支持单进程本机部署。
- **地市下探**：`regions` 字段设计预留层级，但地市/县级数据与统一机构适配器未实现。
- **可观测性**：`/api/v1/health` 暴露仓储与缓存状态；尚无 Prometheus 指标与集中追踪。

## 9. 安全与合规

- 只读 API 为默认能力；写入仅限本机维护或离线脚本/受控发布。
- CORS 白名单；Nginx 可加 `X-Content-Type-Options` / `X-Frame-Options` / `Referrer-Policy`。
- 官员个人信息仅使用公开政务履历字段，不采集联系方式、家庭信息等非公开数据。
- 页脚与文档常驻数据免责声明；每条记录可回溯来源（`sources` 与证据引用）。
