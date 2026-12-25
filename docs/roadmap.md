# 当前路线图

> **状态**：活动  
> **审阅日期**：2026-12-26  
> **当前事实**：所有基线、覆盖率、质量与测试数字见 [status.md](status.md)。  
> **一句话**：汇总当前优先级、各历史评审未闭环事项与已关闭事项的统一待办清单。  
> **适用场景**：决定下一步做什么、判断某项是否仍待办、查看执行入口。  
> **不适用/边界**：历史评审原文在 [archive/README.md](archive/README.md)，不被改写；已验收事项只作索引，不再列为待办。  
> **相关文档**：[status.md](status.md)、[term20-execution-plan.md](term20-execution-plan.md)、[term18-19-execution-plan.md](term18-19-execution-plan.md)。

本文件是当前唯一路线图，汇总仍在推进的计划与各历史评审/计划中尚未闭环的事项。旧 6 周 MVP 路线图已归档为 [archive/roadmap-mvp.md](archive/roadmap-mvp.md)；历史评审原文见 [archive/README.md](archive/README.md)。

## 1. 当前优先级

| 优先级 | 主题 | 状态 | 来源/执行入口 |
| --- | --- | --- | --- |
| P0 最高 | **BIO-20**：二十届 376 个初选资格逐人核实基础资料与简历，补齐 7 份缺失摘记，再完善教育与工作序列 | 进行中（369/376 有摘记） | [term20-profiles.md](term20-profiles.md)、[term20-profile-audit.md](term20-profile-audit.md) |
| P1 | **十八、十九届推广 M1–M2**：`cc:18`/`cc:19` 统一时态（M1b-2 + M1c 联合迁移）已验收；M2 多批名册绑定已验收；剩余 M3–M5 基础资料/简历推进 | 已切换 `/temporal`；M3–M5 待推进 | [term18-19-execution-plan.md](term18-19-execution-plan.md)、[archive/historical-binding-audit.md](archive/historical-binding-audit.md) |
| P2 | **二十届 13–15 项**：历史时点对比与变化追踪、性能与自动化回归、系统性补充官方信源 | 13、14 已实现并记录验收；15 首批已核（priority 1 29→5），剩余 5 项待官方资料 | [term20-execution-plan.md](term20-execution-plan.md) |
| P2 | **前端改版未完成项**：UI-05 / UI-07 / UI-09 已实现；剩余 UI-10 真机与首次使用者验证、UI-04 更多时段变化着色、浏览器 E2E 与移动端细节 | UI-10 完成代码层响应式/性能基线复核，真机与首次使用者测试待人工安排 | [frontend-exploration-plan.md](frontend-exploration-plan.md) |
| P2 | **质量中心 priority 1 清零**：首批 29 项已核 24 项（审查依据 5、早于窗口 4、任职交叠 15） | 剩余 5 项：4 项军事兵种主官任命日期缺官方依据、1 项国家数据局挂牌前任命保留待核（明细见 [status.md](status.md) §3） | [status.md](status.md)、`/api/v1/quality/term20` |
| P3 | **长期数据治理**：全量网页存档、完整履历录入、退休/病逝事件、全量外部事实复核 | 未完成 | [archive/functional-correctness-fixes-2026-12-24.md](archive/functional-correctness-fixes-2026-12-24.md) |
| P3 | **未来功能**：个人地理迁移轨迹、事件-人事对照、人物对比、同僚-共事网络 | 个人地理迁移轨迹已以 UI-07 基础版实现；其余三项未实施 | [product-feature-plans.md](product-feature-plans.md) |
| 后续评估 | 地方机构适配器（province/prefecture/county/subordinate）、地市/县级数据、PostgreSQL 运行时对齐 | 未开始 | [architecture.md](architecture.md)、[database.md](database.md) |

### 1.1 下一迭代执行顺序（2026-12-25 制定）

本周期按“数据可信度与结构阻塞优先、前端体验并行”推进；每批完成后同步 `status.md`、相关专项计划与 `CHANGELOG.md`，不跨批混入未验收的数据或结构变更。

| 顺序 | 任务 | 完成标准 | 依赖/说明 |
| --- | --- | --- | --- |
| 1 | **BIO-20 剩余 7 份独立简历/身份核实** | 7 人均有独立官方简历或明确保留“缺独立简历”并记录阻塞原因；`term20-profile-audit.md` 更新；核查表与 `status.md` 一致 | 先做身份消歧，禁止用同名报道填充；见 [term20-profiles.md](term20-profiles.md) |
| 2 | **十八、十九届统一时态 M1b-2 + M1c 联合迁移（已完成 2026-12-25）** | `committee_terms`/`committee_actions` 已写入运行时，`cc:18`/`cc:19`/`cc:20` 查询可用；三届人数守恒、跨届边界与 legacy 投影双读通过；全量测试与快照回归通过 | 数据与服务泛化同批完成；执行记录见 [term18-19-execution-plan.md](term18-19-execution-plan.md)「M1b-2 + M1c 联合迁移清单」；下一步转 M3–M5 |
| 3 | **质量中心 priority 1 清零（首批已完成 2026-12-25）** | 29 项优先核查逐项有来源、修正或明确待核说明；`/api/v1/quality/term20` 与 `status.md` 同步 | 首批已核 24 项（审查依据 5、早于窗口 4、交叠 15）；剩余 4 项军事兵种主官任命日期与 1 项国家数据局挂牌前任命按待核记录，待官方资料补充 |
| 4 | **前端性能与可维护性收口** | 首屏异步加载、缓存上限、质量中心/对比/搜索请求收敛；移动端表格与字号修复；前端测试与构建通过 | 具体未闭环项继续保留在 §2；可与数据批次并行 |
| 5 | **二十届 13–15 项** | 13 双时点对比与变化追踪、14 性能/自动化回归基线、15 官方信源补充均有验收记录 | 13、14 已实现并记录验收；15 首批已核，剩余 5 项待官方资料；记录见 [term20-execution-plan.md](term20-execution-plan.md) 文末 |
| 6 | **前端体验改版后续与四项未来功能** | UI-07、UI-09、UI-10 验收；四项未来功能按 `product-feature-plans.md` 迭代 A → 迭代 B 分批验收 | UI-07/UI-09 已实现、UI-10 代码层完成；个人地理迁移轨迹已基础实现，其余三项待实施 |

**排期约束**：BIO-20 与数据源核实不能在无官方依据时“补空”；跨届时态迁移已完成（`/temporal` 统一时态查询可用，旧 `/central` 历史日期保留 legacy 兼容投影），M3–M5 仍需逐人补资料和简历；地方机构适配器、地市/县级数据与 PostgreSQL 对齐继续作为后续评估，不与本周期混排。

### 1.2 阶段收尾与下一阶段范围（2026-12-25 确认）

> 以下为当时确定的下一阶段范围；完成情况见 §1.3 与 §1.4。

当前批次（质量中心 priority 1 首批核对 + 前端 A2/I1/I2 收口）正式收尾，剩余 priority 1 的 5 项作为**已记录阻塞/口径例外**带入下一阶段，不为了数字清零而编造任命日期：

- 4 项军事航天部队、网络空间部队首任主官任命日期缺少官方公开依据，继续保留待核；
- 1 项刘烈宏国家数据局局长任命（2023-07-28）已核，但早于国家数据局揭牌（2023-10-25），按“不提前回溯在任”保留为观察窗口外待核；
- BIO-20 剩余 7 份、M3/M4 逐人资料与简历作为长期数据核对批次持续补充，不阻塞工程任务。

下一阶段优先目标：

1. **term20 第 13–14 项**：历史双时点对比与变化追踪（与 UI-05 合并推进）、性能与自动化回归基线；
2. **前端工程剩余项**：ECharts 进一步按需加载、E1 组件/交互测试与剩余移动端细节（质量中心全库审计服务端分页已完成）；
3. **前端体验改版 UI-07 / UI-09 / UI-10**；
4. **数据核对**：按官方来源分批补充 priority 2/3、BIO-20 与 M3/M4，每批同步文档与基线。

### 1.3 下一阶段完成记录（2026-12-25）

- **term20 第 13 项 / UI-05**：新增 `/api/v1/temporal/diff?before=&after=` 与前端「历史时点对比」面板（`TemporalDiff.vue`），覆盖省级四套班子、中央委员资格、机构/岗位与关系、任职差异；按稳定 ID 对齐，未核验记录单列待核。当前为同一数据版本双时点差，公开日维度的资料补录/订正拆分保留为后续增强。
- **term20 第 14 项**：新增 `scripts/perf_check.py`，采样代表性只读路径冷/热耗时、响应体与 ETag 304，并接入 CI；结果记录于 [performance.md](performance.md)。真机 LCP/交互长任务仍需浏览器环境复测。
- **前端工程剩余**：质量中心全库审计服务端分页（已完成）；ECharts 已按组件引入并独立 chunk，当前仅 `ChinaMap` 使用，进一步拆包收益有限；前端测试增至 61 项并新增轨迹纯函数与 `TrajectoryStrip` SSR 组件测试，浏览器 E2E 仍未接入；移动端细节由 UI-05/07/09 新面板响应式补齐。
- **UI-07 / UI-09 / UI-10**：人物档案“十八大以来任职”新增地理迁移轨迹（`TrajectoryStrip.vue`）；委员演变与地图变化面板双向探索入口；代码层响应式/性能/可访问性复核完成，真机 320/390px 与 5 位首次使用者测试待人工安排。
- **数据核对**：BIO-20、M3/M4 与 priority 2/3 仍按长期批次推进，不在本阶段强行清零。

### 1.4 功能优化批次（2026-12-25 完成）

- **机构关系图谱与军委归口**：`scripts/central_seed.py` 将军委 `parent_id` 设为党中央；党中央组织侧栏把军委列为「军事机关」，但不放入党中央权责关系图与省级地方委员会并列；图谱侧栏/节点标注机关性质并可跳转中央军委页面。
- **党内身份时间轴**：新增 `backend/app/temporal/identities.py` 通用身份带；政治局常委/委员与中央委员/候补委员（含未来纪委委员）跨届合并；书记处书记、纪委书记仍为职务。前端 `IdentityBands.vue` 按 `track` 折叠为一条带年份刻度的连续分段横向色带（中央委员→政治局委员→政治局常委），仅地方党委身份兼任时另起一行。
- **地区空缺与代理核查**：省级快照新增 `teams.*.vacant`；地区四套班子、地图悬浮、席位与中央机构统一区分「空缺（当前无人担任）」与「暂未收录」，空缺卡片提供「历任」入口。新增 `test_acting_visibility.py` 核对 11 段代理任职任期内逐日可见、标题与标记一致，并验证江西 2026-10-29 为明确空缺（陈永奇 2026-11-11 才任代省长）。
- **来源注释化**：统一 `source-note` 样式与折叠式 `OrganizationCitation`，个人履历/身份色带证据、任职甘特图、官员档案资料出处与事件来源、机构图谱/沿革/委员演变、中央机构任命与离任依据、名册官方出处、中央/地方 scope 信源及质量中心来源链接均改为小号低对比注释，默认折叠，避免喧宾夺主。
- **中央机构侧边栏收口**：全国人大/全国政协侧栏移除大块口径卡片、分组说明和逐行资料注；直属事业单位/所属事业单位等分类改为默认折叠的分类容器，中华全国供销合作总社并入直属事业单位分类；机构详情页保留完整口径与来源。
- **时间轴步进**：底部时间轴增加「−1年 / −1月 / −1天 / +1天 / +1月 / +1年」按钮，支持按日/月/年精细研究，自动暂停播放并钳制在可导航区间。
- **岗位时长**：个人履历岗位行返回 `duration_days`，在时间轴与任职甘特图中按“x年x个月”展示。
- **文案清理与操作引导**：移除全站装饰性英文眉题、重复免责声明、技术栈与实现细节文本；首页、时间轴、履历、空状态、跨省对比与帮助对话框改为简洁操作提示，对比口径与来源信息保留为默认折叠注释。
- **会议资料独立查看**：新增 `scripts/build_party_meetings.py` 与只读 `frontend/public/data/party-meetings.json`，汇总 1956—2026 年 260 场会议（党代会、中央全会、全国代表会议、政治局会议、政治局常委会议、中央工作会议、文革碰头会 7 类）；首页「会议资料」弹窗支持届次/类型筛选、搜索、来源折叠注与统一中文类型标签，不接入主数据、主时间轴或 API。
- **开发者审查建议收口**：校验器问题返回非零；legacy `build_seed.py` 隔离输出、移除字段推断并使用原子写；`validate_schema` 增加性别与 `meta.counts` 校验；统一 7 名人员性别编码；中央机构详情页签改读 `sections[].available`，党内/军委级别改由后端解析；自定义弹层补焦点陷阱；清理无引用组件。
- **验证**：backend pytest 277 passed、frontend pnpm test 72 passed、build 成功、validate_all 0 问题、check_docs（70 个 Markdown）与 check_api_docs 通过；`term20-current.json` 82 项通过并归档变更前基线。

## 2. 前端与评审未闭环事项

以下事项由历史评审抽取；原文保留在归档中，关闭状态以代码和测试为准。

### 2.1 产品体验评审（原 `product-experience-review.md`）

已关闭：PR-2、PR-3、PR-7；PR-1/PR-4 部分完成。仍待闭环：

- PR-5：术语与口径统一；
- PR-6（已清理）：默认地图指标由 `party_days` 改为 `party_count`（十八大以来党委书记人数），本机已保存的指标偏好保留；
- PR-8：数据范围与覆盖口径在页面内的显式说明；
- PR-9（已清理）：`DirectoryView` 概览卡改用“信源核验”，并注明“已核验任职占比；演示数据上线前须逐条复核”；
- PR-10（已清理）：岗位上无在任者时明确显示“空缺（当前无人担任）”并与未收录区分；本轮统一压缩各页面空状态文案并补充操作引导，后续随新页面巡检；
- PR-11：历史双时点对比（与 UI-05 合并推进）；
- PR-12–PR-16：其余体验、无障碍与信息架构项；
- 首次使用者测试（5 位读者）尚未开展。

### 2.2 前端工程评审（原 `frontend-optimization-review.md`）

已关闭：A4（全量导出）、M1（文档任务表同步）。仍待闭环：

- P1（已清理）：`/quality` 支持服务端分页与筛选参数，质量中心“全库审计”改用分页请求，保留无分页参数时的完整响应兼容；
- P2：机构检索每次输入拉取全量图谱（已改为按日期共享进行中请求与结果；后续可评估轻量搜索接口）；
- P3：筛选、缩放、检索词未持久化到 URL/session（`useUrlState` 仅覆盖主要视图参数）；
- P4/P5：构建 chunk 体积与 `stores/central.ts` 缓存无上限（已部分改善：`DirectoryView`、`DetailDrawer`、`CompareOverlay`、`CentralTeamDetail`、`CentralInstitutionDetail` 改为按需异步加载；中央 store 缓存设 200 条上限；ECharts 已按组件引入并独立 chunk；剩余 chunk 体积评估与移动端细节待复核）；
- A1/A3：名册固定宽表与 8–10px 小字号、移动端横向滚动与无粘性首列（已把名册辅助字号提升至 10–11px，新增 md 以下卡片式移动布局与桌面首列粘性；其余细节待复核）；
- A2（已清理）：`CompareOverlay` 团队列表改读 `/meta` 分类并收窄类型，`DirectoryView` 级别兜底改用条目自身 `rank_label`；
- E1：部分收口：前端测试现为 72 项（含轨迹、身份色带、来源折叠、会议资料数据与组件渲染测试）；浏览器 E2E 环境尚未接入，仍待补；
- I1（已清理）：`SearchPalette` 机构检索观察日越界时提供一键切换到最近边界日；
- I2（已清理）：`CompareOverlay` 按日期与钉住省份生成请求键，跳过相同键的重复加载并忽略过期响应。

### 2.3 全国名册评审（原 `national-directory-review.md`）

已修复：日期联动、`source_count` 计算、全量导出。仍待闭环：

- 页面改名“官员索引”；
- 覆盖口径声明在名册页面固定展示；
- 中央/地方分区；
- 级别轴收敛（`ministerial` 与 `provincial_principal` 双 key）；
- 目录到地图/机构的联动跳转；
- 筛选条件进入 URL；
- 空状态“未收录≠空缺”统一提示；
- 退休/病逝状态事件缺失（`events` 无 `retired` 类型，需数据侧补录）。

### 2.4 名册与机构接口体验

- 地方机构适配器尚未接入，统一机构详情目前只支持 `central`；
- 机构详情 `history` 分区在部分场景仍为 `available: false`；
- 天级/月级精度在边界日期的展示与校验继续按 `data-write-rules.md` 执行。

## 3. 已验收与已关闭（不再列为待办）

- 二十届 01–12 项按试点范围验收：时态引擎、简历模型、机构沿革、委员变动、新旧 API、字段级证据、质量中心、维护后台、人物详情、机构详情、关系图谱、委员演变；13–14 已实现并记录验收；15 首批已核 24/29（剩余 5 项待官方资料）；详见 [term20-execution-plan.md](term20-execution-plan.md)。
- 二十届阶段验收记录：[archive/term20-pilot.md](archive/term20-pilot.md)、[archive/term20-followup.md](archive/term20-followup.md)。
- 十八/十九届：M1a 简历窗口解耦、M2 多批名册绑定、M1b-1 数据生成、关联复核、M1b-2 + M1c 跨届统一时态迁移已验收；详见 [term18-19-execution-plan.md](term18-19-execution-plan.md)。
- 功能性正确性：FC-01–FC-05、FC-07–FC-11 已修复；见 [CHANGELOG.md](../CHANGELOG.md) 与 [archive/functional-correctness-fixes-2026-12-24.md](archive/functional-correctness-fixes-2026-12-24.md)。
- 前端 UI-01/02/03/05/06/07/08/09 已实现；UI-04 已实现两期变化着色；UI-10 完成代码层响应式/性能基线复核，真机与首次使用者测试待人工安排；见 [frontend-exploration-plan.md](frontend-exploration-plan.md)。
- 中央机构详情抽屉、委员会名单统计、统一机构详情 `central` 适配器、全国名册导出与来源数计算。

## 4. 未来功能设计

四项功能中，个人地理迁移轨迹已作为 UI-07 基础版实现；其余三项待实施。设计与验收标准见 [product-feature-plans.md](product-feature-plans.md)：

| 顺序 | 功能 | 依赖 | 需要新后端 |
| --- | --- | --- | --- |
| 1 | 个人地理迁移轨迹 | `/officers/{id}/career` 的 `region_code` 序列 | 否（可选精简投影） |
| 3 | 人物对比 | `getCareer` + `getOfficer` | 否 |
| 2 | 事件-人事对照 | 会议节点 + 委员会演变 + 省级 diff | 是（`/events/{date}/changes`） |
| 4 | 同僚-共事网络 | `tenures` + `mandates` + `officers` | 是（`/officers/{id}/network`） |

合规红线：只呈现有事实依据的关系，按稳定 ID 关联，不推断派系/亲疏；同乡/同校默认隐藏并标注低相关。

## 5. 架构与工程后续

1. **运行时对齐**：当前默认 JSON 主数据；`SqlRepository` 与 `infra/initdb` 仍是旧省级结构。若要恢复 PostgreSQL 生产路径，需先补齐统一时态/中央/质量/维护/关系表与双读测试，不能假设 `docker-compose.yml` 已等价。
2. **地方机构适配器**：实现 `province`、`prefecture`、`county`、`subordinate` 的统一机构详情契约，并补地市/县级数据；优先只在数据与契约齐备后开放。
3. **质量治理自动化**：将质量中心 priority 1/2 缺口与数据补录批次绑定，形成“缺口 → 来源 → 维护草稿 → 审核发布 → 验证”的闭环。
4. **性能与可观测性**：只读路径冷/热耗时、响应体与 ETag 304 回归基线已由 `scripts/perf_check.py` 纳入 CI；继续补真实浏览器交互、热重载与历史回放的自动化观测。

## 6. 路线图维护规则

- 本文件只保留**当前有效**的优先级与开放项；已完成事项保留摘要并链接证据，详细历史不再改写。
- 新增或关闭事项时同步更新来源文档（执行计划/归档索引）与 [status.md](status.md) 中的进度摘要。
- 与 `AGENTS.md` 或 `data-write-rules.md` 冲突时，以规则文件为准；不得为完成事项绕过校验或修改已发布 ID。
