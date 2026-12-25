# 中国政治人事 · 时空图谱

> 2012 年以来的中国政治人事时空可视化系统  
> A spatiotemporal archive of Chinese political leadership, 2012 – present.

按日期核对中国政治人事：在全国地图查看 31 省四套班子时点快照，在委员演变与机构图谱查看二十届中央委员会的换届递补与机构关系，并穿透到官员档案、席位沿革与任职履历。

当前开发基线：**v1.1.0-dev（未发布）**

> 已发布版本仍为 v1.0.1；当前工作区包含尚未提交的统一时态、质量中心、维护后台和变更追踪开发。
>
> 文档入口见 [docs/README.md](docs/README.md)；当前数据、覆盖、质量与测试基线统一以 [docs/status.md](docs/status.md) 为准；当前路线图见 [docs/roadmap.md](docs/roadmap.md)。

## 这个项目是什么

一个**公开政务履历的时空可视化系统**：把 2012 年以来的省级四套班子、中央机构与二十届中央委员会的人事信息，按任意日期回放成地图、组织架构、关系图谱与人员履历。

- **能看什么**：31 省四套班子时点快照；官员档案与跨省履历；席位沿革；中央机构与委员会名单；机构关系图谱；数据质量中心；首页「会议资料」可查看中共八大以来 260 场重要会议资料（党代会、中央全会、全国代表会议、政治局会议、政治局常委会议、中央工作会议、文革碰头会，只读 Reference 参考，不参与主数据与时间轴）。
- **数据性质**：仓库内置数据为演示/研究用途（`status=demo`），不是权威档案；大量记录尚待逐条复核，缺失字段显示「—」而不推测。具体数值见 [docs/status.md](docs/status.md)。
- **当前边界**：统一时态已覆盖 `cc:18`/`cc:19`/`cc:20`（旧 `/central` 历史日期保留 legacy 兼容投影）；地方机构适配器尚未接入；PostgreSQL/Docker 路径仍为历史/开发用，默认且已验证的运行时是 JSON 主数据 + Memory LRU（可选 Redis）。

### 阅读入口

| 你是谁 / 想做什么 | 从这里开始 |
| --- | --- |
| 第一次了解项目 | 本 README → [docs/status.md](docs/status.md) → [docs/architecture.md](docs/architecture.md) |
| 部署/上线 | [docs/deployment.md](docs/deployment.md) → [docs/launch-checklist.md](docs/launch-checklist.md) |
| 参与数据维护 | [AGENTS.md](AGENTS.md) → [docs/data-write-rules.md](docs/data-write-rules.md) → [docs/data-governance.md](docs/data-governance.md) |
| 开发 API/前端 | [docs/api.md](docs/api.md) → [docs/architecture.md](docs/architecture.md) → [docs/institution-detail-contract.md](docs/institution-detail-contract.md) |
| Agent 执行任务 | [AGENTS.md](AGENTS.md)「任务路由」→ [docs/README.md](docs/README.md)「文件性质与编辑权限」→ 跑对应校验 |
| 查术语/关键决策 | [docs/glossary.md](docs/glossary.md) → [docs/adr/README.md](docs/adr/README.md) |

![地图与时间轴总览](docs/assets/overview-map.png)

> README 仅使用不含人员姓名的地图总览图，避免展示敏感人员信息。

## 当前版本重点

### 统一时态与数据质量

- 中央委员会统一时态已覆盖 `cc:18` / `cc:19` / `cc:20`（`/temporal` 接口透过 `term_id` 查询；旧 `/central` 历史日期保留兼容投影，见 [docs/status.md](docs/status.md)）。
- 同一资格可回放选任、递补、增选、补选、离任、审查与暂停履职。
- 人员、岗位、机构、委员资格、机构关系使用统一的事实键、日期精度和证据引用。
- 新增数据质量中心，按人员、履历、任职、机构、关系、委员、来源、时间分类展示缺口。
- 新增二十届本机维护流程，支持草稿、审核、发布、回滚和构建漂移拒绝。
- 新增变更图例、名册证据和人员履历视图。
- 二十届执行计划中 01–12 项已按试点范围验收；13–14 已实现（历史双时点对比、性能基线）；15 已完成 priority 1 首批核对（剩余 5 项待官方资料）；16 项跨届统一时态迁移已验收，M3–M5 继续推进。进度见 [docs/roadmap.md](docs/roadmap.md)。

### 中央机构信息

- 机构详情使用独立右侧抽屉，支持滑入动画、地图背景模糊、遮罩与 Esc 关闭。
- 机构信息按「概况 / 领导班子 / 机构沿革 / 中央委员会名单 / 下属机构」组织，页签由后端 `sections[].available` 决定是否显示。
- 党中央机构按以下层级展示：

```text
组成人员
领导人员
常设机构
工作机构
职能部门
纪律检查机关
办事机构
派出机关
直属事业单位
直属机关下属机构
```

- 机构卡片展示一中全会选举结果，并保留后续除名、增选记录。
- 被除名成员显示中划线和暗色文字；新增选成员显示「新增选」标签。
- 机构卡片右侧显示当前人数，数字与「人」使用统一字体和颜色。
- 中央政治局、政治局常委会、中央书记处均使用同一套机构信息抽屉。
- 国家主席团队补齐国家副主席，并按全国人大公告记录其历任与全国人大选举来源。

### 中央委员会名单

- 时间敏感统计：

```text
中央委员：
初始 − 离任 + 递补 = 现任
现任 − 审查中 = 可出席

中央候补委员：
初始 − 离任 − 被递补 = 现任
现任 − 审查中 = 可出席
```

- 三级筛选：

```text
一级：全部 / 中央委员 / 中央候补委员
二级：初始 / 在任 / 已离任 / 审查中
三级：被开除 / 被撤职 / 辞职 / 逝世
```

- 支持按姓名、出生年、籍贯、身份、递补、状态排序。
- 表头冻结、滚动条可见、长字段悬浮查看完整内容。
- 支持浮窗阅览，浮窗内采用左侧筛选、右侧阅读区。
- 名单收录与政治统计分开显示，避免把补录进度当成现任人数。

### 会议资料参考

- 首页概览标题下提供「会议资料」按钮，按需加载独立只读数据。
- 覆盖中共八大（1956）至 2026 年 12 月的 260 场会议资料：14 次全国代表大会、87 次中央全会、1 次全国代表会议、56 场政治局会议（含政治局扩大会议）、67 场政治局常委会议（含常委扩大会议、常委碰头会）、6 场文革碰头会与 29 场中央工作会议。
- 支持按届次、会议类型（全国代表大会 / 中央全会 / 全国代表会议 / 政治局会议 / 政治局常委会议 / 中央工作会议 / 文革碰头会）筛选和关键词搜索，可展开来源注与详细资料；不改变主时间轴、主数据或其他页面逻辑。
- 数据由 `scripts/build_party_meetings.py` 从 `docs/reference/党代会与中央全会/` 生成到 `frontend/public/data/party-meetings.json`。

### 省级人事

- 31 个省级行政区四套班子时点快照。
- 地图 × 时间轴联动；拖动时间轴刷新班子切片。
- 官员档案、跨省/跨部门履历甘特图、席位历任、空档与离任原因。
- 全国官员名册、筛选、CSV 导出。
- 数据覆盖报告区分「未收录」与「真实空缺」。

## 统一机构接口

中央机构已接入统一接口：

```text
GET /api/v1/institutions/{entity_type}/{institution_id}?date=YYYY-MM-DD
```

当前支持：

```text
central
```

以下路径已预留，地方适配器尚未接入：

```text
province
prefecture
county
subordinate
```

机构响应包含：

```text
schema_version
entity_type
sections
leaders
elected_members
roster_members
composition
membership_changes
```

> 现状说明：`central` 是当前唯一可用的适配器；前端 `CentralInstitutionDetail.vue` 已读取后端 `sections[].available` 显示页签，领导人级别由后端返回的 `rank_level` / `rank_label` 提供（见 [docs/institution-detail-contract.md](docs/institution-detail-contract.md)）。`province` 等路径返回 404。

接口契约见 [docs/institution-detail-contract.md](docs/institution-detail-contract.md)。

## 架构

```mermaid
flowchart LR
  subgraph Browser["浏览器"]
    UI["Vue 3 + TS<br/>Pinia / Tailwind"]
    Map["ECharts Map<br/>GeoJSON 31 省"]
    TL["Timeline<br/>rAF + debounce"]
  end
  NG["Vite dev proxy / Nginx<br/>静态资源 + /api 反代"]
  API["FastAPI<br/>Pydantic v2"]
  LRU[("Memory LRU<br/>默认缓存")]
  Redis[("Redis<br/>可选，POLVIS_REDIS_URL")]
  JSON[("dataset.json<br/>唯一运行时主数据")]
  PG[("PostgreSQL + PostGIS<br/>旧 SQL 路径，未对齐统一时态")]
  GEO["DataV GeoJSON"]

  UI --> Map
  UI --> TL
  UI -->|"GET /api/v1/map/snapshot"| NG
  NG --> API
  API --> LRU
  API -.-> Redis
  API -->|"POLVIS_DATA_MODE=json（默认）"| JSON
  API -.->|"POLVIS_DATA_MODE=postgres（旧路径）"| PG
  Map -.->|"registerMap"| GEO
```

- **默认 JSON 运行时**：后端读取 `backend/app/data/dataset.json`，无需数据库；Redis 默认关闭。
- **时态模型**：一条 `tenure` = 一人一岗一段连续任职；所有「某日谁在任」都落到时点查询。
- **代理、兼任独立标记**：`is_acting`、`is_concurrent` 不污染正式任职。
- **读多写少**：读路径使用响应缓存与 ETag；写路径保留变更审计。
- **数据与呈现分离**：开除、增选、成员人数、机构分组尽量由后端返回，前端只负责渲染。
- **SQL 路径为兼容/目标态**：`SqlRepository` 尚未补齐统一时态与质量/中央服务接口，不能与 JSON 路径等同。详见 [docs/architecture.md](docs/architecture.md) 与 [docs/database.md](docs/database.md)。

## 快速开始

### 方式一：本地开发（零数据库）

后端默认使用仓库内置 JSON 数据集，无需 PostgreSQL/Redis。

```bash
# 后端
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --port 8000
```

```bash
# 前端（另开终端）
cd frontend
pnpm install
pnpm dev
```

打开：

```text
http://127.0.0.1:5173
```

Vite 将 `/api` 代理到 `127.0.0.1:8000`。

若 8000 已被其他服务占用，启动后端时改用 `--port 8011`，在 `frontend/.env.local` 写入
`POLVIS_API_TARGET=http://127.0.0.1:8011`，再启动前端。

在 Windows 终端遇到 Uvicorn 显示 Reloading 后旧进程仍在提供服务时，先停止本项目的旧后端，在仓库根目录使用虚拟环境运行 `python scripts/dev_backend.py --port 8011`。此脚本只重启自己创建的本地工作进程。核对运行版本可用 `python scripts/check_term20.py docs/term20-current.json --live 8011 --live 5173`。详见[归档的验收记录](docs/archive/term20-followup.md)。

### 方式二：Docker 全栈（历史/开发用）

```bash
cp .env.example .env          # 修改 POSTGRES_PASSWORD
docker compose up --build
```

- Web：<http://localhost:8080>
- API 文档：<http://localhost:8000/docs>
- PostGIS：`localhost:5432/polvis`

首次启动会执行 `infra/initdb/` 下的建表、种子与边界 SQL。注意：Compose 当前设置 `POLVIS_DATA_MODE=postgres`，但 SQL 路径尚未覆盖统一时态/中央/质量等能力，不能视为与默认 JSON 运行时等价；详见 [docs/database.md](docs/database.md)。

## 测试与校验

```bash
# 数据校验
python scripts/validate_all.py

# 后端测试
cd backend && pytest -q

# 前端测试与构建
cd frontend && pnpm test && pnpm build
```

当前基线与最近验证结果统一见 [docs/status.md](docs/status.md)（避免在多个文档重复维护易变数字）。本地环境若无全局 `python` / `pnpm`，请使用 `.venv\Scripts\python.exe` 与 `corepack pnpm`。

## API 一览

| Method | Path | 说明 |
| --- | --- | --- |
| GET | `/api/v1/meta` | 数据集、分类、指标、时间轴节点 |
| GET | `/api/v1/meta/vocabulary` | 统一词汇表与届次映射 |
| GET | `/api/v1/map/snapshot?date=` | 31 省四套班子时点快照 |
| GET | `/api/v1/regions/{code}/leaders?date=` | 单省详情 |
| GET | `/api/v1/regions/{code}/timeline` | 省级席位更替 |
| GET | `/api/v1/officers?q=` | 官员检索 |
| GET | `/api/v1/officers/{id}?date=` | 官员档案 |
| GET | `/api/v1/officers/{id}/career` | 履历甘特图数据 |
| GET | `/api/v1/directory` | 官员名册（Python/JSON 计算） |
| GET | `/api/v1/coverage` | 数据覆盖与缺口 |
| GET | `/api/v1/central/overview?date=` | 中央四套班子概览 |
| GET | `/api/v1/central/org?team=party&date=` | 中央机构组织架构 |
| GET | `/api/v1/institutions/central/{id}?date=` | 统一机构详情（当前仅 central） |
| GET | `/api/v1/quality` | 全库质量与缺口报告 |
| GET | `/api/v1/quality/term20?as_of=` | 二十届问题清单 |
| GET | `/api/v1/temporal/officers/{id}?as_of=` | 统一时态人员履历（委员资格覆盖 cc:18–cc:20） |
| GET | `/api/v1/temporal/organizations/{id}?as_of=` | 机构时态历史 |
| GET | `/api/v1/temporal/committee?as_of=&term_id=` | 委员会时点快照（`cc:18`/`cc:19`/`cc:20`） |
| GET | `/api/v1/temporal/organization-graph?as_of=` | 机构关系图谱 |
| GET | `/api/v1/central/committee?name=&date=` | 官员中央委员身份（旧接口） |
| GET | `/api/v1/health` | 仓储与缓存状态 |

完整端点表与字段说明见 [docs/api.md](docs/api.md)；实际实现以 `/openapi.json` 与源码为准。

## 数据范围

当前内置数据量、覆盖区间、核验分布与质量缺口统一见 [docs/status.md](docs/status.md)（不在本 README 重复维护易变数字）。

- 覆盖 `2012-11-08` 至当前 `coverage_end`（实时值见 [docs/status.md](docs/status.md)）。
- 委员会/名册统一时态覆盖 `cc:18`–`cc:20`（自 `2012-11-15` 起）；个人任职/事件的时态观察窗口仍以二十届为主；机构时态覆盖自 `2015-11-24` 起，含 2015 年军改撤销、新建与承继（见 [docs/reference/2015年军队改革机构撤销重组与新建.md](docs/reference/2015年军队改革机构撤销重组与新建.md)）。
- 中央机构第一版以中央委员会、政治局常委会、政治局、中央书记处、中央军委等重点机构为主。
- 部分人员缺少性别、民族、入党时间，页面显示「—」，不做推测填充。
- 部分机构正职仍在补录，页面区分「空缺（当前无人担任）」与「暂未收录」。
- 地方机构适配器尚未接入，省级、地级、县级页面仍使用现有省级模块。
- 旧 `/central/*` 历史日期保留 legacy 兼容投影；新查询使用 `/temporal/*`。

数据规则见：

- [数据治理](docs/data-governance.md)
- [数据写入规则](docs/data-write-rules.md)
- [数据状态与覆盖](docs/status.md)
- [归档：二十届中央委员会基线](docs/archive/central-committee-baseline.md)

## 目录结构

```text
.
├─ backend/                 FastAPI + Pydantic v2 + SQLAlchemy/psycopg
│  ├─ app/                  api / services / repositories / domain
│  ├─ app/data/             dataset.json / central.json / vocabulary.json
│  └─ tests/                API 与数据契约测试
├─ frontend/                Vue 3 + TS + Pinia + Tailwind + ECharts
│  ├─ src/components/       视图组件（central / charts / institution / panel / ui 子目录）
│  ├─ src/composables/      URL 同步、键盘、快照同步与弹层焦点管理
│  ├─ src/stores/           timeline / map / app / central / directory / changes / entityPanel
│  └─ public/geo/           GeoJSON 边界数据（含中国省级边界）
├─ infra/initdb/            DDL + 种子 SQL + PostGIS 边界（旧 SQL 路径）
├─ scripts/                 数据构建、导入、校验、维护脚本
├─ docs/                    文档中心（入口 docs/README.md）
│  ├─ status.md             当前数据/质量/测试基线
│  ├─ roadmap.md            当前路线图与统一待办
│  ├─ deployment.md         部署、运维与发布
│  ├─ launch-checklist.md   上线检查清单
│  ├─ glossary.md           术语表
│  ├─ adr/                  关键架构决策
│  ├─ archive/              历史评审、验收记录与基线快照
│  └─ reference/            专题参考
├─ CHANGELOG.md             版本日志
└─ docker-compose.yml
```

## 版本与后续计划

- [文档中心](docs/README.md)
- [当前状态与基线](docs/status.md)
- [部署与运维](docs/deployment.md)
- [上线检查清单](docs/launch-checklist.md)
- [术语表](docs/glossary.md)
- [关键决策（ADR）](docs/adr/README.md)
- [版本日志](CHANGELOG.md)
- [开发路线图](docs/roadmap.md)
- [二十届执行计划](docs/term20-execution-plan.md)
- [归档：二十届验收记录](docs/archive/term20-followup.md)
- [二十届维护说明](docs/term20-maintenance.md)
- [机构信息接口契约](docs/institution-detail-contract.md)

当前优先级（完整清单见 [docs/roadmap.md](docs/roadmap.md)）：

1. P0：完成 BIO-20 剩余 7 份缺失资料，继续推进十八/十九届 M3–M5 基础资料与简历；
2. P1：按质量中心 priority 1 剩余 5 项缺口补官方信源（4 项军事兵种主官任命日期、1 项国家数据局挂牌前任命），继续 M2 剩余绑定复核；
3. P2：完成 UI-10 真机与首次使用者验证、浏览器 E2E、地方机构适配器与长期数据治理；
4. P3：评估事件-人事对照、人物对比、同僚-共事网络等未来功能（个人地理迁移轨迹已基础实现）。

## 技术栈

Vue 3.5 · TypeScript · Pinia · TailwindCSS 3.4 · ECharts 5.6 · VueUse · FastAPI · Pydantic v2 · JSON 主数据（默认）· Memory LRU / 可选 Redis 7 · PostgreSQL 16 / PostGIS 3.4（旧 SQL 路径设计）

## 免责声明

本项目仅用于技术研究与数据可视化演示，不构成对任何个人任职状态的权威认定。历史人事信息以官方发布为准；如数据权利人对内容有异议，请联系删除。
