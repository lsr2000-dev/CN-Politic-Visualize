# 前端优化建议评审（CNP-5）

> **状态**：归档（历史快照）  
> **归档日期**：2026-12-25  
> **注意**：本文保留当时的记录与数字，不代表当前状态。当前事实请看 [../status.md](../status.md)；文档中心见 [../README.md](../README.md)；归档索引见 [README.md](../README.md)。

> 评审对象：`frontend/src` 全部页面、组件、状态、样式与测试；对照 `README`、`CHANGELOG`、
> `docs/frontend-exploration-plan.md`、`docs/institution-detail-contract.md`、`docs/unified-data-model.md`
> 与 `AGENTS.md` 规则。
>
> 评审方式：静态通读源码 + 本地服务实测（后端 `127.0.0.1:8011`、前端 `127.0.0.1:5173`，
> 实测 `/quality`、`/map/snapshot`、`/temporal/organization-graph`、`/temporal/committee/evolution`、
> `/directory` 等接口的体积与形态）。
>
> 结论先行：前端整体工程质量高于同类可视化项目——统一了图表字体/颜色/键盘交互
> （`utils/chartNavigation.ts`、`components/charts/ChartStepper.vue`）、覆盖了空/错/加载态、
> 快照请求带 ETag 缓存与 AbortController、时间轴与图谱做了键盘与 `prefers-reduced-motion` 适配。
> 以下建议聚焦「与数据规模不匹配的请求/渲染」「可读性字号」「状态保持」三类真正会咬人的问题，
> 其余为锦上添花。

---

## 0. 分级与优先级总览

| 编号 | 类别 | 建议 | 优先级 | 工作量 |
| --- | --- | --- | --- | --- |
| P1 | 性能 | 质量中心「全库审计」1.16 MB 一次性拉取，需服务端分页/按类懒加载 | 必改 | 中 |
| P2 | 性能 | 机构检索每次输入都拉全量 300 KB 图谱，且不复用图谱面板缓存 | 必改 | 小 |
| P3 | 状态 | URL 不持久化筛选/搜索词/缩放/滚动，刷新与重开丢失 | 必改 | 中 |
| A1 | 可读性 | 大量 8–11 px 字号，违背项目自己的 12–13 px 规范 | 必改 | 中 |
| A2 | 一致性 | 四套班子标签在前端多处硬编码，未统一走 vocabulary/meta | 建议 | 小 |
| E1 | 工程 | 无组件级/端到端测试，交互回归全靠人工 | 必改 | 中-大 |
| P4 | 性能 | echarts manualChunks 打包了完整 charts/components/renderers | 锦上添花 | 小 |
| P5 | 性能 | central 委员/党内身份缓存无上限 | 锦上添花 | 小 |
| I1 | 交互 | 机构检索超范围时缺「一键切到边界日期」 | 锦上添花 | 小 |
| I2 | 交互 | 对比基准日请求未复用快照缓存 | 锦上添花 | 小 |
| A3 | 可读性 | 名册表 `min-w-[1180px]` 移动端强制横滚、无粘性首列 | 锦上添花 | 中 |
| A4 | 一致性 | 名册 CSV 仅导出当前页，全量导出缺入口 | 锦上添花 | 小 |
| M1 | 文档 | `frontend-exploration-plan.md` 任务表进度落后于代码 | 建议 | 小 |

「必改」＝继续涨数据或真机/首测时会直接造成可感知问题或回归风险；
「建议」＝与既定规则或契约冲突、应尽快对齐；
「锦上添花」＝体验加分，不阻塞。

---

## 1. 信息架构与导航、首屏与关键任务路径

**现状判断：结构清晰，首屏克制，日期边界守卫到位。** 顶部导航只保留
「全国地图 / 委员演变 / 机构图谱 / 全国名册」四个主入口，质量中心、系统说明收进「工具」菜单
（`AppHeader.vue`）；首屏不预选地区、不自动弹详情，符合 `frontend-exploration-plan.md` 第 1 节的
「每层只回答一个问题」。从导航进入委员演变/机构图谱时，若观察日超出二十届覆盖范围，会先弹出
可查时段提示，允许「切换到边界日期」或「保留当前日期」（`AppHeader.vue` 的 `explore()` 与
`scope` 弹层），与 UI-03 复查路径第 2 条一致。

**剩余缺口（不再重复已规划项）：**

### 1.1 搜索没有同等的「日期越界」快捷出口（I1）

- 现状问题：`SearchPalette.vue` 机构检索在观察日超出范围时只显示一句
  「机构检索可查 … 请先在地图上调整观察日」（`SearchPalette.vue` 第 105 行），没有像图谱/演变入口
  那样提供「切换到边界日期」按钮；用户必须先关闭搜索、去时间轴或工具菜单改日期，再重新打开搜索。
- 证据：`SearchPalette.vue` `supported` 计算与 `results` 分支；对比 `AppHeader.vue` 的
  `explore(key, event, confirm)` 在同样场景提供跳转按钮。
- 为什么值得改：搜索是最直接的「一步抵达」入口，越界提示却把一步拆成四步，与改版目标
  「用户随时可以搜索直接抵达记录」相悖。
- 具体做法：在机构检索的空态提示旁加一个 `jump` 按钮，复用 `timeline.setDate(scope.coverage_start/end)`
  后自动重发检索。
- 预期收益：消除搜索路径的死胡同，行为与图谱/演变入口一致。
- 工作量/优先级：小 · 锦上添花。

### 1.2 深链与刷新只还原「目的地」，不还原「工作现场」（P3，跨入第 3 节详述）

首屏深链能还原观察日、地区、视图、面板与顶层人物档案（`app.ts` `bootstrap` + `useUrlState.ts`），
但名册筛选、委员演变的届次/状态/搜索词、图谱的展开层级/关系筛选/缩放一律不入 URL 也不入
sessionStorage，刷新后丢失。详见第 3 节 P3。

---

## 2. 数据展示与可读性

### 2.1 时间轴（`TimelineScrubber.vue`、`charts/EventTimeline.vue`）

**现状：** 底部时间轴已实现 `role="slider"` + `aria-valuenow/min/max/valuetext`、键盘左右步进、
`plenum`（菱形）与 `npc`（圆点）两类节点区分、越界「显示最后已知状态」提示；委员演变主图
（`EventTimeline.vue`）为手写 SVG 阶梯图，含刷选缩放、密集节点聚类、空心菱形标记缺证。

**观察与建议：**

- 值得保留：`EventTimeline.vue` 对「无记录断线」与「确认无变化」用断线/空心菱形区分，
  与 `frontend-exploration-plan.md` 2.1 条一致，是本项目可视化的亮点，勿退化。
- 小瑕疵：`timeline.ts` 的初始默认值 `coverageEnd = "2025-06-30"`、`currentDate = "2025-06-30"`
  （第 10–11 行）是初始化前的占位，随后会被 `initialize(meta)` 覆盖；但 `2025-06-30` 与真实
  coverage_end（2026-10-29）不一致，作为 magic number 易误导后续维护者。建议改为空字符串并由
  meta 决定，或加注释说明。工作量极小 · 锦上添花。

### 2.2 地图（`ChinaMap.vue`、`MapStage.vue`）

**现状：** 按需注册 `MapChart/TooltipComponent/CanvasRenderer`；tooltip 用 `escapeHtml` 转义、
`confine: true`；31 省快照 ~190 KB，ETag 缓存。地图右上角只展示「省级 / 在任 / 代理」三个统计，
未塞入中央与地方的多套口径，克制。

**观察与建议：**

- 无强必改项。可选：`ChinaMap.vue` `animationDuration: 720` 在连续拖时间轴时会反复触发整图
  transition，拖拽期间感知偏「软」。可在 `map.isScrubbing` 时临时关闭动画（`animation: false`），
  松手再恢复。工作量小 · 锦上添花。
- 已实现项缺口提示：`MapStage`/`changes` 已能按「基准日 → 观察日」做两期变化着色（`changes` store +
  `ChangeLegend`），对应 `frontend-exploration-plan.md` UI-04「时段变化展示」的雏形；但该计划中的
  UI-05「历史时点对比与人员流向，衔接原计划第 13 项」仍待实施，且双时点对比目前只有省份并置
  （`CompareOverlay.vue`），缺少「人员流向 / 净变化 / 内部转换」的汇总视图。属已规划项，不重复展开。

### 2.3 关系图谱（`OrganizationGraph.vue`、`GraphCanvas.vue`、`utils/organizationGraph.ts`）

**现状：** 自定义 SVG 树，支持按权责类型分层/多选、双向追踪、双树对照与同步缩放、连线重合提示、
点线查依据、小地图、方向键平移 + 加减缩放 + `0` 适应画布。关系方向、线型、颜色由
`styles` 统一（`organizationGraph.ts` 第 4–11 行），与 `frontend-exploration-plan.md` UI-02 复查表一致。

**观察与建议：**

- `GraphCanvas.vue` 每次 `buildTree` 都会全量重建邻接表与布局（`organizationGraph.ts` 第 89–213 行），
  在 384 节点、多关系规模下可接受；但当「展开全部」+ 双树对照时，`panels` 会对同一快照并行跑两棵
  树的布局，若未来节点上量到千级，建议对 `buildTree` 结果做 `computed` 缓存键（root+kinds+depth+overrides）
  或迁移到 Web Worker。当前规模非阻塞。锦上添花 · 预留。
- 已实现项缺口提示：`frontend-exploration-plan.md` 任务表把 UI-06「机构关系树按缩放层级显示分支、
  权责与证据」标为「待实施」，但代码已实现（分层筛选、连线依据、深度展开）。任务表进度滞后，
  见 M1。

### 2.4 履历甘特图（`charts/CareerGantt.vue`、`utils/careerChart.ts`）

**现状：** 自定义甘特（非 ECharts），起止精度（snapshot/year/month/day）分级显示、代理斜纹/兼任点线、
放大时间轴、`ChartStepper` 逐段浏览、`prefers-reduced-motion` 下关闭过渡。结束日含当天、同日交接分行，
符合规则。

**观察与建议：**

- `CareerGantt.vue` 里 `ticks` 计算依赖 `railWidth`，横条标题在 `width*railWidth>=6000` 时才显示
  （第 109 行），即窄屏/短任期标题缺失。可对选中/聚焦的短任期在下方预览卡补全标题（已有预览卡），
  行为已覆盖，无需改代码；仅提示验收时确认短任期在窄屏可被预览卡兜底。
- 无必改项。

### 2.5 名单 / 名册（`CommitteeEvolution.vue`、`DirectoryView.vue`）

**现状：** 委员演变用 `searchMandates/roster/chronology` 纯函数做客户端筛选与排序
（`utils/committeeEvolution.ts`），376 条资格规模无虚拟化需求；名册走服务端分页（50/页，total 968）。

**观察与建议：**

- **名册表移动端体验（A3）**：`DirectoryView.vue` 第 341 行 `min-w-[1180px]` 使 10 列表格在手机上
  只能横向滚动，且姓名/首列不冻结。建议移动端切为卡片列表（每行姓名 + 关键字段 + 状态徽章），
  或保留表格但 sticky 首列并收敛到 4–6 个关键列。工作量中 · 锦上添花（可并入 UI-10 移动端验收）。
- **CSV 导出口径（A4）**：`exportCsv()` 只导出当前页 `items`（≤50 条，`DirectoryView.vue` 第 131–156 行），
  按钮文案「导出本页 CSV」虽已言明「本页」，但用户对「名册」的心理预期是「全量」。建议补一个后端
  全量导出端点（流式 CSV），或把文案升级为「导出当前页」，并在覆盖看板旁给全量导出入口。
  工作量小 · 锦上添花。
- 委员演变 `groups` 五类口径（初始/在册/实际履职/离任/待核）与 `note` 解释清晰，未发现口径混淆。

### 2.6 质量中心（`QualityCenter.vue`、`TermQuality.vue`）

**现状：** 三个视图——「二十届问题清单」（`TermQuality`，走轻量 `/quality/term20`）、「全库审计」
（`getQuality`）、「数据维护」（`TermMaintenance`，异步组件）。全库审计做了客户端分页（30/页）与
`aria-live` 计数。

**观察与建议（P1，必改）：**

- 现状问题：`/quality` 实测返回 **1.16 MB / 3872 行**，`getQuality()` 无任何分页或过滤参数
  （`api/client.ts` 第 65–68 行），`QualityCenter.vue` 一次性 `await getQuality()` 后在前端切片
  （第 72–74 行 `load()`、第 158 行 `matches.slice(offset, offset+size)`）。
- 证据：实测 `GET /api/v1/quality` = 1,162,929 B，`rows=3872`。
- 为什么值得改：全库审计是维护者工具，但 1.16 MB 在移动端/弱网下首开要数秒；数据量随十八、十九届
  推广还会继续涨，是当前前端唯一的「大 payload 一次性拉取」点。
- 具体做法：后端 `/quality` 增加 `group`、`term`、`issue`、`q`、`page/page_size` 参数并返回
  `total`；前端把 `matches` 逻辑下沉为请求参数，保留「待关联计数 / 已核验计数 / 官方来源数」等
  聚合字段由后端返回。或至少按 `tabs` 懒加载：进入「信源索引/任职记录/组建依据」时才请求对应分组。
- 预期收益：首屏审计负载从 ~1.16 MB 降到几十 KB；移动端可用。
- 工作量/优先级：中 · **必改**。

---

## 3. 交互细节

### 3.1 筛选与对比

- 对比模块已做：基准日校验（`changes.ts` `dateIssue`）、`maxStart` 钳制、`AbortController`、
  「两期均在 ≠ 连续任职」「代理≠正式」等口径提示（`CompareOverlay.vue` 第 276、295 行）。
- 缺口：`CompareOverlay.load()` 对当前与基准日各发一次 `/compare`（第 49–52 行），且 `getCompare`
  未走 `snapshotCache`（`api/client.ts` 第 257–271 行），同一日期的快照会被重复拉取。建议
  `getCompare` 内部复用 `getSnapshot` 的 ETag 缓存。工作量小 · 锦上添花（I2）。

### 3.2 搜索（`SearchPalette.vue`）

- 已做：`/` 唤起、200 ms 防抖 + Abort、`#编号` 直达、人物/机构两类、方向键 + 回车、`isComposing`
  规避中文输入法、空态建议词。
- **P2（必改）——机构检索每次输入拉全量图谱**：`SearchPalette.vue` 机构模式每次 `query` 变化都会
  `getOrganizationGraph(day)`（第 53 行）拉取 **300 KB**（实测 `/temporal/organization-graph` =
  300,589 B，384 节点 + relations + sources），且与 `OrganizationGraph.vue` 各自独立拉取、不共享。
  移动端打字即触发热点。
  - 做法：新增轻量 `GET /institutions/search?q=`（只回 `id/name/aliases`），或前端复用
    `app`/图谱面板已加载的 `GraphSnapshot`（在 `SearchPalette` 与 `OrganizationGraph` 间共享一份
    graph 缓存，键为 `as_of`）。同时为机构模式补上后端 `limit`。
  - 收益：机构检索从「每击键 300 KB」降到「按需几十 KB」，弱网明显改善。
  - 工作量：小 · **必改**。

### 3.3 空 / 错 / 加载态

- 已较完整：骨架屏（`OfficerDrawer`）、`role="status"`/`role="alert"`（`CommitteeEvolution`、
  `OrganizationGraph`、`QualityCenter`）、错误重试按钮（`MapStage`、`OfficerDrawer`、`CompareOverlay`）、
  顶栏 2 px shimmer 进度条（`MapStage.vue` 第 54–59 行）。
- 无必改项。可选：全局 boot 失败页已覆盖「后端没起来」场景，但单接口 4xx/5xx 时部分弹层只有
  `error` 文本，缺少「重试」按钮的组件（如 `QualityCenter` 的 `TermQuality` 分支）建议补上
  `role="alert"` 与重试入口，与其它弹层对齐。工作量极小 · 锦上添花。

### 3.4 返回与状态保持（P3，必改）

- 现状问题：`useUrlState.ts` 维护的 `Route` 只含 `directory/search/graph/panel/details`（第 14–18 行），
  `url()` 只写 `date/region/view/directory/compare/panel/root/team/officer`（第 24–36 行）。
  名册的 `query/region/category/status/rank/page`、委员演变的 `term/published/group/role/status/query/
  focusDate`、图谱的 `depth/layers/mode/selected` 全部不入 URL，也不写 `sessionStorage`。
- 证据：`frontend-exploration-plan.md` UI-03 复查第 4 条明确承认「检索词、岗位详情、筛选和缩放不写入
  链接。原面板保持打开时可保留视角，关闭后重开或刷新不能完整还原」；代码 `useUrlState.ts` 第 8 行
  注释「session journal stores destinations only」。
- 为什么值得改：这是「返回与状态保持」这一关键任务路径的明确遗留缺口。典型场景：用户在名册里按
  籍贯 + 状态筛出 20 人 → 点开某人档案 → 返回 → 名册回顶且筛选仍在（组件未卸载，尚可）；但若刷新
  或分享链接，筛选全丢；图谱「展开到第 3 级 + 只显示领导关系 + 定位到某机构」更是完全不可复现。
- 具体做法：分两步。
  1. 低成本：把各面板的「工作态」写入 `sessionStorage`（名册筛选、委员演变筛选、图谱 depth/layers），
     组件挂载时读取恢复——不动 URL 语义，先解决刷新丢失。
  2. 完整：把这些态纳入 `useUrlState` 的 `Route`（需压缩，避免 URL 过长），实现可分享 + 浏览器
     前进/后退可恢复；缩放/滚动位置保留在 `history.state` 或 sessionStorage，不进 URL。
- 预期收益：刷新、前进/后退、分享链接均能还原「工作现场」，兑现 UI-03 与改版第 4 节
  「对时间、范围、选中对象、筛选和口径建立可恢复的浏览状态」的承诺。
- 工作量/优先级：中 · **必改**。

### 3.5 键盘

- 已较完整：全局 `/`、空格播放、左右步进（Shift 按月）、Home/End（`useKeyboardShortcuts.ts`）；
  图表内方向键/回车/加减/`0`（`chartNavigation.ts`、`GraphCanvas.vue`）；Esc 逐层关闭。
- 无必改项。注意 `useKeyboardShortcuts.ts` 第 16 行在 `officer.overlay || graphRequest ||
  evolutionOpen || qualityOpen` 时直接 return，全局快捷键不会泄漏进弹层，行为正确。

### 3.6 移动端

- 已做大量 `@media` 与 container query（`MapStage.vue` 用 `container-type:size` 折叠中央工具/图例，
  `CommitteeEvolution`/`OrganizationGraph` 窄屏变全屏弹层，`DetailDrawer` 抽屉占满）。
- 剩余缺口集中在：名册表横滚（A3）、质量中心 1.16 MB（P1）、机构检索 300 KB（P2）——
  这三项是移动端可用性的主要瓶颈，已在对应条目给出做法。真机/首次用户测试本身是
  `frontend-exploration-plan.md` UI-10 的待验收项，不重复。

---

## 4. 视觉一致性与可访问性

### 4.1 字号系统性偏小（A1，必改）

- 现状问题：大量辅助文字使用 8–11 px。举例：`DirectoryView.vue` 表格 9–10 px、来源/更新时间 8–9 px；
  `CompareOverlay.vue` 8–10 px；`QualityCenter.vue` 依赖 Tailwind `text-xs`；`MapStage.vue` 图例 10 px；
  `OfficerDrawer.vue` 事实栏 9–11 px。
- 证据：`frontend-exploration-plan.md` 第 108 行明确「正文以 14–16 像素为主，**辅助文字以 12–13 像素
  为主**」；但实现大面积低于该下限。
- 为什么值得改：① 与项目自己定稿的视觉规范不一致；② 8 px 在 1080p/高分屏与移动端几乎不可读，
  直接影响「来源/待核/状态」这类关键信息的可读性；③ 是首测几乎必被点名的项。
- 具体做法：把「数据性」辅助文字（状态徽章、日期、来源、待核标记）下限提到 12 px，说明性/装饰性
  文字可保留 11 px；在 `style.css` 增加 `--chart-note: 12px` 之外的语义字号变量并全局替换硬编码的
  `text-[8px]/[9px]/[10px]`。先从 `DirectoryView`、`CompareOverlay`、`QualityCenter` 三个高密度页做起。
- 预期收益：可读性与首测好评；与规范一致。
- 工作量/优先级：中 · **必改**。

### 4.2 颜色与状态语义

- 已做：青绿选中态、关系颜色/线型统一（`organizationGraph.ts` `styles`）、岗位分类色统一
  （`utils/format.ts` `categoryColor`）、待核用菱形 + 文字（不只靠色相）。符合改版第 4 节。
- 无必改项。

### 4.3 焦点与动态效果

- 已做：`.chart-surface :focus-visible` 统一 2 px 描边（`style.css` 第 23–26 行）、
  `prefers-reduced-motion` 全局降级（第 251–259 行）、`scrollbar-gutter: stable` 防抖动。
- 无必改项。

---

## 5. 性能与工程

### 5.1 请求缓存与请求体积

| 项 | 现状 | 判断 |
| --- | --- | --- |
| `/map/snapshot` | ~190 KB，ETag 缓存上限 48（`client.ts` 第 61–63、124–147 行） | 良好，保留 |
| `/quality` | ~1.16 MB，无分页 | **必改（P1）** |
| `/temporal/organization-graph` | ~300 KB，每次日期变化/每次机构搜索重拉 | 面板可接受，搜索须改（**P2**） |
| `/temporal/committee/evolution` | ~222 KB，随观察日变化重拉 | 可接受 |
| `/directory` | 50/页服务端分页 | 良好 |

### 5.2 大列表与图表渲染

- 名单/名册/审计均无虚拟化，但当前上限 376（委员资格）/ 968（名册，服务端分页）/ 30（审计客户端
  分页）不会造成 DOM 压力，暂无需引入虚拟滚动。质量中心改成服务端分页后（P1）更无必要。
- 图谱布局见 2.3，千级节点前无需优化。

### 5.3 构建与分包（P4，锦上添花）

- 现状：`vite.config.ts` `manualChunks.echarts` 把 `echarts/core + echarts/charts + echarts/components +
  echarts/renderers` 整体打成单 chunk；`chunkSizeWarningLimit: 1200`（第 27 行）说明产物偏大。
- 为什么值得改：`ChinaMap.vue` 只 `echarts.use([MapChart, TooltipComponent, CanvasRenderer])`，其余
  图表（甘特、阶梯图、机构树）都是手写 SVG，根本用不到 echarts 的绝大多数 chart/component。
- 做法：改为按具体模块 import（`echarts/core`、`echarts/charts`（仅 MapChart）、
  `echarts/components`（仅 Tooltip）、`echarts/renderers`（仅 CanvasRenderer）），删除 broad manualChunk，
  让 tree-shaking 生效。
- 收益：首屏 JS 体积下降、可回落到 500 KB 预警线下。
- 工作量：小 · 锦上添花。

### 5.4 内存与缓存边界（P5，锦上添花）

- `central.ts` 的 `committeeCache`/`partyRoleCache` 以 `${officerId}:${date}` 为键无上限累积
  （第 24–25、118–128 行），长时间在时间轴上来回拖动会随日期越积越多。建议套用与
  `snapshotCache` 相同的 LRU（上限 + 淘汰）或按日期清空。工作量小 · 锦上添花。

### 5.5 测试（E1，必改）

- 现状：`package.json` `test` 脚本用 `node --experimental-strip-types --test` 只跑
  `frontend/tests/*.mjs` 十个纯函数测试（changes/roster/quality/maintenance/dossier/
  organization-history/organization-graph/committee-evolution/charts/navigation），
  **没有任何组件测试（无 vitest/@vue/test-utils），也没有端到端测试**。
- 证据：`frontend/tests/` 目录仅 `.mjs`；`package.json` 无 `vitest`/`playwright` 依赖；README 基线
  「frontend tests: 10 passed」即这些纯函数测试。
- 为什么值得改：UI-01/02/03 的键盘、返回、状态保持、深链等交互目前全靠人工复查
  （`frontend-exploration-plan.md` 多处「Edge 桌面与模拟窄屏完成交互检查」），一改就回归。
- 做法：引入 vitest + @vue/test-utils 对 `useUrlState`、`navigation.historyStep`、
  `useKeyboardShortcuts`、`SearchPalette`、`CommitteeEvolution` 的筛选/返回做组件级断言；再以
  Playwright 覆盖「时间轴拖动→地图刷新」「搜索→打开档案→返回保留选择」「深链 `?date=&panel=graph&root=`
  还原」三条关键路径。
- 收益：把「人工复查」固化为可重复回归，支撑 UI-10 验收。
- 工作量/优先级：中-大 · **必改**。

### 5.6 用户反馈

- 已做：`aria-live="polite"` 计数（`CommitteeEvolution.vue` 第 229 行、`QualityCenter.vue` 第 180 行）、
  加载/空/错态、`role="status"`。无必改项。可选：全局请求失败无 toast/集中提示，靠各组件自管，
  属风格一致，不强制。

---

## 6. 与数据结构 / 显示要求的一致性

按 `AGENTS.md` 与 `docs/data-write-rules.md` 逐条核对，前端总体合规：

- ✅ 只用 `officer_id/position_uid/seat_id/tenure_id`，未发现按姓名合并或按标题去重。
- ✅ 身份标签由 `term + role` 生成、走 `/meta/vocabulary`；委员演变 `describe()` 用
  `vocab.committee_actions/identity_status/committee_roles`，无自造中文映射。
- ✅ 时间轴节点区分 `type: "plenum"` / `type: "npc"`，且用闭幕日（`TimelineScrubber.vue` 菱形/圆点）。
- ✅ 结束日期只有缺失时才显示「至今」（`utils/format.ts` `formatDate` 仅对空值返回「至今」；
  `CareerGantt.period`、`OfficerDrawer.contextPeriod` 同），未发现把明确结束日改写成「至今」。
- ✅ 待核/缺证用菱形/文字，未与其它组相加；按资格 ID 追踪，未按姓名合并。

**两处需对齐（A2，建议）：**

1. **四套班子标签前端硬编码**：`DirectoryView.vue` `categoryName`（第 159–161 行）、
   `CompareOverlay.vue` `teams`（第 23–28 行）、`OfficerDrawer.vue` `legend`（第 77–82 行）各自硬编码
   `党委/人大/政府/政协`，而名册筛选下拉用的是 `app.meta.categories[].label`（后端词汇）。
   同类标签两处来源，一旦后端改名（或增补口径）会不同步。建议统一从 `meta.categories` /
   `vocabulary` 取 label，删除本地 `Record<string,string>` 硬编码。
   注：AGENTS 的硬规则字面针对「届次/身份/级别/状态」，班子类别属延伸风险，故标「建议」而非「违规」。
   工作量小 · 建议。

2. **`DirectoryView.displayRank` 的兜底字符串**（第 39–40 行）`"正国级"/"副国级"` 硬编码，虽只是
   `vocabulary.ranks` 缺失时的兜底，但按「级别不得在页面另写一套中文映射」的精神，应改为空态或
   直接读 `item.rank_label`。工作量极小 · 建议。

**一处文档与代码不同步（M1，建议）：**

`frontend-exploration-plan.md` 任务表把 UI-06「机构关系树按缩放层级显示分支、权责与证据」标为
「待实施」，但 `OrganizationGraph.vue`/`GraphCanvas.vue` 已实现分层、权责筛选与连线证据；同表 UI-04
也已有地图两期着色的雏形。建议在下次验收时同步该任务表进度列，避免后续规划基于过期状态。

---

## 7. 附：落地顺序建议

```text
第一批（必改，按影响面）
  P1  质量中心服务端分页 / 按类懒加载
  P2  机构检索改轻量端点或共享图谱缓存
  P3  面板工作态纳入 sessionStorage（先）与 URL（后）
  A1  辅助文字字号提到 ≥12px（名册/对比/质量中心优先）
  E1  引入 vitest 组件测试 + 关键路径 Playwright

第二批（建议）
  A2  班子标签 / 级别兜底统一走 vocabulary
  M1  同步 exploration-plan 任务表进度

第三批（锦上添花）
  P4  echarts 按需分包   P5  委员缓存 LRU
  A3  名册移动端卡片化   A4  全量 CSV 导出   I1  搜索越界快捷跳转   I2  对比复用快照缓存
```

以上建议只做评审、不改代码。
