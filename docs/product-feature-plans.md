# 四项优先功能的细化方案

> **状态**：活动（未来功能设计；个人地理迁移轨迹已作为 UI-07 基础版实现，其余三项尚未实施）  
> **审阅日期**：2026-12-25  
> **当前基线**：见 [status.md](status.md)。本文开头的示例统计（如 25 个会议节点、233/357 岗位、resume_entries 0）已过期，文中已按当前数据更新关键依赖；其余剧情示例仅作界面说明，落实现前需重新核对当前快照。

> 范围：人物对比、个人地理迁移轨迹、事件-人事对照、同僚-共事网络。
>
> 前提：只做呈现与聚合，不新增业务规则；所有关系/结论必须落到
> `officer_id` / `position_uid` / `seat_id` / `tenure_id` / `mandate_id` 等稳定键，
> 不按姓名合并、不自造中文映射、不推断无来源的关系（`AGENTS.md` 硬规则）。
> 数据依赖以 `backend/app/data/dataset.json` 与现有 `/api/v1` 接口为准。

---

## 0. 四项功能的关系与执行顺序

| 序 | 功能 | 依赖 | 需要新后端 | 前端复用 | 工作量 |
| --- | --- | --- | --- | --- | --- |
| 1 | 个人地理迁移轨迹 | `/officers/{id}/career` 已含 region 序列 | 否（可选投影） | `ChinaMap` + `timeline.play` | 中 |
| 2 | 事件-人事对照 | `meta.events` + committee evolution + snapshot diff | 是（`/events/{date}/changes`） | `changes` + `CommitteeEvolution` | 中 |
| 3 | 人物对比 | `getCareer` + `getOfficer` | 否 | `CareerGantt` + `ChartStepper` | 中 |
| 4 | 同僚-共事网络 | tenures + mandates + officers | 是（`/officers/{id}/network`） | `GraphCanvas` | 高 |

建议顺序：先做 1、3（纯前端、复用最多、见效快），再做 2、4（需后端计算）。
理由：1 和 3 只需把已有 career 数据换一种呈现，能快速验证「跨省/并排叙事」的产品假设；
2 和 4 需要新的聚合端点与口径裁定，宜在 1、3 打磨出统一交互规范后复用同一套视觉语言。

> 当前状态（2026-12-25）：1 个人地理迁移轨迹已以 UI-07 的 `TrajectoryStrip.vue` / `utils/trajectory.ts` 基础实现；2 事件-人事对照、3 人物对比、4 同僚-共事网络尚未实施。

---

## 1. 个人地理迁移轨迹

### 1.1 目标与用户故事
「点开一名跨省官员，地图上一条线从 A 省走到 B 省再进中央，时间轴可播放。」
回答「这个人从哪里来、经过哪里、现在在哪」。

### 1.2 数据来源（已验证）
`GET /officers/{id}/career` 的 `lanes[].spans[]` 已逐条携带：
`region_code / region_short_name / start_date / end_date / category / is_acting / is_concurrent / title`，
中央任职的 `region_code` 为 `null`（实测：辽宁 → 广东 → 中央的序列可直接取到）。
**无需新端点**；可选在后端加 `GET /officers/{id}/trajectory` 做一次精简投影（去掉甘特不需要的字段，减小体积），但非必需。

### 1.3 交互与视图设计
- **入口**：`OfficerDrawer` 顶部加「轨迹」标签（与「十八大以来任职」甘特并列），点击切换到轨迹视图。
- **底图**：复用 `ChinaMap` 的 GeoJSON 与省份渲染，但进入「只读轨迹模式」——关闭省点击下探、
  关闭指标着色，只保留该官员涉及的省份高亮 + 连线。
- **节点**：每个「地域段」一个节点，按 `start_date` 排序。规则：
  - 同一省连续多段（如辽宁省长 → 辽宁省委书记）**合并为一个省节点**，内部展开显示各岗位；
  - 跨省段切换（辽宁 → 广东）画一条有向连线，方向 = 时间先后；
  - 中央任职（`region_code == null`）用一个独立「中央」节点，放在地图左上角或底部固定位，
    不进省级行政边界；
  - 节点颜色沿用 `utils/format.ts` 的 `categoryColor`（党委/人大/政府/政协），中央用中性色。
- **连线**：只连「地域段」之间的迁移，不连中央内部多岗位之间的移动；同一时段多任职
  （如书记 + 人大主任）在轨迹上同时高亮多个节点，不画成顺序。
- **播放**：加一个 mini-player（复用 `timeline.play` 的月度步进逻辑），时间前进时依次点亮节点、
  连线、显示「YYYY.MM 就任 XX」。与全局时间轴**解耦**——轨迹播放不改动全局观察日。
- **空档/缺证**：缺 `region_code` 或日期精度为 snapshot/year 的段，用虚线/低透明度 + 待核菱形
  （沿用 `style.css` 与 `EventTimeline` 的缺证标记，不靠色相）。
- **返回与状态**：进入轨迹不写 URL；观察日、选中官员仍由 `officer.trail` 管理，返回档案保留原样。

### 1.4 复用与工作量
- 复用：`ChinaMap`（只读模式参数）、`careerAxis` 的日期比例、`categoryColor`、`ChartStepper`、
  `formatDate`。
- 主要新增：`components/charts/TrajectoryMap.vue`（约 200–300 行）——把 career spans 折叠为
  地域段 + 迁移边，再投影到省份几何。
- 验收：
  - 跨省官员（province_count ≥ 2）一键看到 A→B→中央 的连线与时间；
  - 同省连续任职不产生多余连线；中央多岗位折叠为一个中央节点；
  - 播放过程中全局观察日不变；缺证段有明确的待核标记。

---

## 2. 事件-人事对照

### 2.1 目标与用户故事
「点开某次中央全会/全国人大，一眼看到这次会议前后发生了哪些人事变化，并穿透到名单/档案。」
把时间轴上的会议节点从「跳转锚点」升级为「会议 → 变化汇总」的一等入口。

### 2.2 数据来源与口径
- **会议**：`meta.events`（`type: "plenum" | "npc"`，日期已按规则为**闭幕日**，当前 17 条；不含党代会节点，类型仅 `plenum`/`npc`）。
- **委员会变化**：`GET /temporal/committee/evolution?as_of=` 的 `timeline[]` 每个点已含
  `before/after`（委员/候补人数）与 `changes[]`（动作 + 数量）。直接取该闭幕日对应的点即可，
  无需新计算。
- **省级变化**：现无「按会议聚合」的端点。需要一个 diff：会议闭幕日相对「上一同类会议闭幕日」
  （或上一观察时点）的四套班子正职差异。`changes` store 已有两期快照对比逻辑（`utils/changes.ts`
  `compareRegions`），但当前只在「基准日 → 观察日」场景使用。

### 2.3 后端新增（建议）
新增 `GET /api/v1/events/{date}/changes`（或复用 `/compare` 传两个会议日期），返回：
```json
{
  "event": { "date": "...", "type": "plenum", "label": "二十届三中全会" },
  "committee": {
    "before": { "member": 205, "alternate": 171 },
    "after":  { "member": 205, "alternate": 167 },
    "net": { "member": 0, "alternate": -4, "total": -4 },
    "changes": [ { "kind": "promote|leave|review|...", "count": 3, "pending": false } ]
  },
  "provincial": {
    "compared_to": "上一会议闭幕日",
    "regions_changed": 2,
    "rows": [ { "region_code": "...", "category": "government", "before": {...}, "after": {...} } ]
  }
}
```
省级 `before/after` 只返回 `officer_id/position_uid/seat_id`，姓名由前端从快照取，避免重复下发。
全国人大（`type: "npc"`）重点返回政府/人大班子变化；中央全会重点返回委员会 + 政治局层面变化。

### 2.4 交互与视图设计
- **入口**：`TimelineScrubber` 的会议节点（菱形/圆点）从「点击跳转到该日」改为
  「点击打开会议摘要卡」；卡片内再给「定位到该日」按钮，保持原跳转能力。
- **摘要卡结构**：
  1. 标题 = 会议名 + 闭幕日；
  2. 委员会侧：净变化一句话（如「委员 205→205，候补 171→167，净减 4」）+ 动作明细
     （递补 N / 离任 N / 履职状态 N，待核项单列，不与其他组相加）；
  3. 省级侧：本次会议前后有变化的地区列表（地区 + 班子 + 谁→谁）；
  4. 每行可穿透：委员会明细 → `CommitteeEvolution` 对应日期；省级行 → 地区详情/官员档案。
- **口径与「已计划」的边界**：`frontend-exploration-plan.md` UI-05「历史时点对比与人员流向」是
  任选两个时点的通用对比；本功能是**以会议为锚点**的快捷入口，二者共享 diff 引擎、但入口与默认
  口径不同。建议先在会议节点上做，UI-05 的通用双时点对比随后复用同一 `changes` 引擎。
- **待核透明**：委员会「净变化」与「实际变动次数」分开（沿用「递补不增加总数」的解释）；
  审查/暂停不计为离任。

### 2.5 复用与工作量
- 复用：`changes` 的 diff 逻辑、`CommitteeEvolution` 的动作描述（`describe()`）、`OrganizationCitation`。
- 主要新增：后端聚合端点（中）+ 前端 `components/EventSummaryCard.vue`（中）。
- 验收：
  - 点三中全会看到「3 递补 + 3 离任 + 1 候补离任，净减 4」并能穿透到名单；
  - 点全国人大看到省级政府/人大班子变化，且姓名来自快照、口径一致；
  - 越界日期（会议在覆盖范围外）给出与导航一致的提示。

---

## 3. 人物对比

### 3.1 目标与用户故事
「两位同届/同级别官员并排，看谁先到省、谁在中央更久、履历节奏差异。」
回答「同一起点的人，路径怎么分岔」。

### 3.2 数据来源（已验证）
`getCareer(id)` 已含每段任职的 `start_date/end_date/region_code/category/rank_label`；
`getOfficer(id)` 含 `stats`（任职段数/跨省数/代理数）与 `status`。**无需新端点**。

### 3.3 交互与视图设计
- **入口**：官员档案、名册行、搜索结果里加「加入对比」；顶部或抽屉内常驻「对比盘」（≤3 人，
  超出提示先移除）。沿用 `entityPanel`/`CompareTray` 的「钉住」模式做轻量版。
- **主视图**（并排时间轴）：
  - 一条共享时间轴（2012-11-08 至今），每人一行简化甘特，`CareerGantt` 的 `careerAxis` 复用；
  - 只画「地域 + 班子」色块，不铺开全部标题（悬停/选中再显示）；
  - 关键节点对齐标记：首次任省级正职、跨省切换、进中央（首次 `region_code == null`）、
    现任/离任状态。
- **关键节点推导（必须用稳定键）**：
  - 跨省 = 按 `start_date` 排序后 `region_code` 变化（跳过中央段）；
  - 进中央 = `region_code` 从非空首次变 `null`；
  - 用 `tenure_id`/`position_uid` 区分「同省多岗位」与「跨省」，禁止按标题或姓名合并。
- **指标条**：每人一行指标（出生年/年龄、任职段数、跨省数、代理数、现任状态、当前级别），
  便于不看图也能快速比较。
- **差异高亮**：同一时刻若 A 已进中央而 B 仍在省，用对比色/虚线把「分岔点」标出。
- **级别曲线（数据依赖，第一版不做）**：连续「职级随时间的曲线」依赖 `officer_rank_periods`，
  而当前 `temporal.resume_entries: 0`，说明该模型尚未填充。第一版改用 `rank_label` 的离散点 +
  「约」标注；级别曲线作为后续数据增强项单列，不在本功能内承诺。

### 3.4 复用与工作量
- 复用：`CareerGantt` 的轴/布局、`ChartStepper`、`categoryColor`、`formatDuration`。
- 主要新增：`components/ComparePeople.vue`（对比盘 + 并排甘特）。
- 验收：
  - 两名官员能在同一时间轴对齐看到节奏差异；关键节点可点击穿透到任职依据；
  - 同名/同标题不被合并（用 ID 判段）；对比盘移除/返回不丢状态。

---

## 4. 同僚-共事网络

### 4.1 目标与用户故事
「打开某官员的关系图，看到他与谁共事、与谁同届，每条关系都能点出依据。」
回答「这个人的圈子里有谁，且这条『关系』是有据可查的」。

### 4.2 关系类型与合规红线（本功能最重要的一条）
| 关系类型 | 事实来源 | 可信度 | 默认展示 | 标注 |
| --- | --- | --- | --- | --- |
| 共事 | 两段任职在同一 `organization_id` 或同一「省 + 班子」内区间重叠 | 高（有任职依据） | 是 | 「YYYY-MM 至 YYYY-MM 共事于 X」 |
| 同届 | 同一委员会届次的 `mandate`（委员/候补） | 高（有名册依据） | 是 | 「同为二十届中央委员」 |
| 同乡 | `officers.native_place` 相同 | 低（仅籍贯相同） | 否（可展开） | 「仅籍贯相同，不代表关系」 |
| 同校 | `officers.school` 相同 | 低（仅院校相同） | 否（可展开） | 「仅院校相同，不代表关系」 |

**红线**：① 只展示有事实依据的关系，不推断派系/圈层/上下级亲疏；② 共事判定用
`tenure_id`/`position_id`/`organization_id`，禁止按姓名或标题；③ 同乡/同校默认隐藏且强标注，
防止被解读为政治关系；④ 「同省同班子重叠」只能用于四套班子正职等有明确席位键的场景，
不得用地区反推党委/政府/政协之外的隶属。

### 4.3 后端新增
新增 `GET /api/v1/officers/{id}/network?as_of=YYYY-MM-DD`，返回：
```json
{
  "officer_id": 43,
  "as_of": "2026-10-29",
  "co_workers": [
    { "officer_id": 106, "organization_id": "org:...", "position_uid": "...",
      "overlap_start": "2014-04-01", "overlap_end": "2015-05-01", "tenure_ids": [1, 2] }
  ],
  "same_term": [ { "officer_id": 106, "term_ordinal": 20, "role": "member", "mandate_ids": ["..."] } ],
  "same_origin": [ { "officer_id": 106, "kind": "native_place", "value": "XX省" } ]
}
```
计算全部落在后端（读 tenures/mandates/officers），前端只渲染。
`same_origin` 只在用户显式展开时下发或前端过滤。

### 4.4 交互与视图设计
- **入口**：`OfficerDrawer` 顶部加「关系」标签；从 `DetailDrawer` 打开独立关系图弹层。
- **主视图**：以该官员为中心的 ego 图，复用 `GraphCanvas` 的节点/连线/缩放/小地图/键盘导航。
  节点 = 人（显示姓名 + 现任/级别），边 = 关系类型（颜色/线型区分：共事实线、同届点线、
  同乡虚线灰色）。
- **筛选**：顶部按关系类型多选 + 时段滑块（只看某个时间窗的共事）；默认只开「共事 + 同届」。
- **规模控制**：中央领导层共事者可能很多，默认只显示重叠 ≥ 30 天或「现任共事」的 top N（如 20），
  其余折叠为「+N」。
- **穿透**：点任一节点 → 打开对方档案；点任一边 → 弹出「关系依据」卡（重叠区间、position、
  来源 tenure_id/mandate_id + `OrganizationCitation`）。
- **口径透明**：同乡/同校节点用灰色 + 「仅籍贯/院校相同，不代表关系」文案，缺依据的关系不显示。

### 4.5 复用与工作量
- 复用：`GraphCanvas`（树改 ego 图需加一层「按人布局」，或复用双树对照的并排渲染）、
  `OrganizationCitation`、`chartNavigation`。
- 主要新增：后端聚合端点（高，含重叠区间计算与去重）+ 前端 `components/PeopleNetwork.vue`（高）。
- 验收：
  - 打开某官员网络，能读到「与 X 于 2014-04 至 2015-05 共事于辽宁，有任职依据」；
  - 同乡关系默认隐藏，展开后有「不代表关系」标注；
  - 同名官员不被合并；缺依据的关系不出现。

---

## 5. 四项功能共用的实现规范

- **状态保持**：四项都从 `officer.trail` 进入，返回/浏览器前进后退沿用 `useUrlState`；
  对比盘、网络筛选、轨迹播放位置写入 `sessionStorage`（呼应工程评审 P3，不在 URL 里塞长串）。
- **空/错/加载**：沿用现有骨架屏 + `role="status"` + 重试；轨迹/网络数据为空时给明确空态
  （「暂无跨省记录」「暂无有依据的共事关系」），不与「缺证」混淆。
- **键盘/移动端**：图表内复用 `chartNavigation` 的方向键/回车/加减缩放；移动端网络图/对比盘降级为
  列表 + 可展开，避免横向滚动（呼应工程评审 A3）。
- **可访问性**：字号不低于 12 px（呼应工程评审 A1）；待核/低可信关系用菱形 + 文字，不只靠颜色。
- **视觉一致性**：颜色/线型复用 `organizationGraph.styles` 与 `categoryColor`，不新造一套。

---

## 6. 数据依赖与风险

| 项 | 现状 | 对四功能的影响 |
| --- | --- | --- |
| `region_code` 序列 | career 已含 | 轨迹、对比、事件-省级对照 可用 |
| `organization_id` 挂接 | 当前 248/372 个岗位有机构外键，124 个仅地区 | 共事网络「同机构」口径不完整，需以「省+班子」兜底 |
| `officer_rank_periods` | `temporal.resume_entries` 已有 1081 条（work 908、education 163、secondment 9、temporary_assignment 1），`personal_rank` 仍为 0 | 级别曲线暂不可做，人物对比第一版用 rank_label 离散点 |
| `native_place` / `school` | 稀疏、部分为 null | 同乡/同校只能作为「低相关、默认隐藏」的补充关系 |
| 省级「会议前后变化」 | 无聚合端点 | 事件-人事对照需新增 `/events/{date}/changes` |

**风险**：共事网络最容易滑向「派系/圈层」的解读，必须坚持第 4.2 节的红线——只做有据关系、
强标注低相关关系、不推断亲疏。轨迹与对比无此类合规风险。

---

## 7. 建议执行顺序（落到迭代）

```text
迭代 A（纯前端，快验证）
  1. 个人地理迁移轨迹（TrajectoryMap）
  3. 人物对比（ComparePeople）

迭代 B（需后端，复用迭代 A 的视觉/交互规范）
  2. 事件-人事对照（/events/{date}/changes + EventSummaryCard）
  4. 同僚-共事网络（/officers/{id}/network + PeopleNetwork）
```

每个功能验收后再进入下一个；迭代 B 的 diff 引擎与 `changes` store 收敛，避免两套口径。
