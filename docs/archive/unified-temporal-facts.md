# 机构变迁、人员履历、离任与级别的数据设计

> **状态**：归档（历史快照）  
> **归档日期**：2026-12-25  
> **注意**：本文保留当时的记录与数字，不代表当前状态。当前事实请看 [../status.md](../status.md)；文档中心见 [../README.md](../README.md)；归档索引见 [README.md](../README.md)。

状态：设计草案，供评审。本文中的新增集合、枚举与投影规则均为拟议契约。

## 1. 现有结构与设计选择

以下以当前工作树的 JSON 为准。README 和写入规则中的统计为各自编写时的基线。项目架构支持同构的 JSON 和 SQL 读接口，现行写入规则指定 `dataset.json` 为唯一运行时主数据。以下各表均指该 JSON 中的逻辑集合，SQL 如接入则从同一发布版本加载。 [README](../../README.md) · [AGENTS.md](../../AGENTS.md) · [架构](../architecture.md) · [写入规则](../data-write-rules.md)

表内 260 个组织、357 个岗位、1,565 段任职、959 名人员、161 条身份、25 条事件、171 个来源等为设计时快照（2026-12 中旬），仅用于说明当时的模型缺口，不作为当前统计；当前基线为 1,150 名人员、1,643 段任职、371 个岗位、472 个组织节点（其中中央机构节点 348 个）、933 个来源，最新数字以 [README](../../README.md) 与 [dataset.json](../../backend/app/data/dataset.json) 为准。

| 当前集合 | 实际结构与用途 | 设计 |
| --- | --- | --- |
| `organizations`（260） | 字符串 `id`，单值 `parent_id`、名称、别名、`institution_rank`、`valid_from/to`、`status`。另有 `created_at`、`inaugurated_at` 和部分创建信源 | 复用机构注册表和生命周期，新增时态版本及变迁记录 |
| `positions`（357） | 整数 `id`，稳定 `position_uid`，`rank` 与 `rank_level` 分列。124 条没有 `organization_id`。中央导入把部分席位标识写入 `code`，省级另有 `seat_key` | 复用岗位注册表及已发布标识，新增岗位级别区间 |
| `tenures`（1565） | 整数 `id`，`officer_id`、`position_id`、起止日期及精度、标题快照、代理/兼任/多人标志及 `rank_level`。已有 `source_id`、`end_source_id`、`end_reason` 和 `end_reason_detail`，当前结束原因暂无实值 | 复用任职区间，新增可选的离任事实。旧原因字段从离任事实投影 |
| `officers`（959） | 整数 `id`、唯一 `slug`，`school`、`degree`、`education`、`bio` 是摘要字段，部分记录带 `profile_source_id` | 复用人员和摘要，新增可逐条引用的教育、工作经历 |
| `identities`（161） | 整数 `id`、`person_id`、`term`、`role`、起止日期，有 `source` 和 `source_id` 字段 | 独立保留党内身份及届次。履历可引用身份，标签仍由 `term + role` 生成 |
| `events`（25） | 数组，含 `officer_id`、`event_type`、`event_date`、内联信源。当前类型为接受审查和开除党籍 | 复用为个人事件，补信源外键和日期精度。通过有来源的关联补充任期离任语境 |
| `sources`（171） | 整数 `id`，有 `source_type`、`confidence`、`publisher`、`url`、`event_date`、`published_at` 等 | 复用为所有事实的出处目录，补证据定位和档案地址 |

现有 `position_equivalences` 通过两端 `position_uid` 表达岗位等价。其语义继续用于同一职务的不同挂牌口径。机构承继有单独的变迁关系。`Member`、`CareerSpan`、`OfficerEventOut`、`DirectoryItem` 是响应模型。当前 `CareerSpan` 已能携带起止来源，`Member` 已有 `exit_reason`。架构文档称个人事件为 `officer_events`，实际 JSON 键为 `events`。会议节点由 `TIMELINE_EVENTS` 提供，`MetaResponse.events` 与个人事件是两个接口语义。 [主数据](../../backend/app/data/dataset.json) · [响应模型](../../backend/app/schemas.py) · [查询服务](../../backend/app/services/query.py)

**选择专用事实集合，共享日期、证据和核验规则。** 任职与级别依赖区间查询，离任依附一条任期，撤并可能涉及多个机构。各集合可分别校验外键、基数和区间。统一时间线作为后端视图，由这些事实投影出 `kind`、`fact_id`、日期或区间、相关实体 ID、标签和证据。通用事件表若要满足相同约束，仍需为各事件定义不同的载荷和校验器，还需要确定如何从事件重建每次查询的完整任期和机构树。

| 信息 | 事实粒度与主键 | 时间口径与关联 |
| --- | --- | --- |
| 机构变迁 | 一次生效的组织动作有 `organization_changes.id`，一段机构属性有 `organization_versions.id` | 动作有生效日，版本有有效区间。组织树按版本查，承继按变迁边查 |
| 人员履历 | 一条教育或工作经历有 `resume_entries.id`，已结构化职务沿用 `tenures.id`，党内身份沿用 `identities.id` | 经历与任期均按有效区间查，其出处可来自各自不同的公告或公开简历 |
| 人员离任 | 一条任期的正式结束信息以 `tenure_exits.tenure_id` 为键 | 任期持有区间、离任生效、公告发布、后续去向各有时间。个人事件沿用 `events.id` |
| 官员等级 | 一个主体在一种级别体系下的一段等级状态有一条区间记录 | 机构级别从机构版本读取，岗位级别与个人职级分别按时点查 |

## 2. 共用约定

- **键。** 已有整数键与字符串键沿用原类型。新增记录若未单列主键，采用一次分配的字符串 `id`，发布后稳定且不复用。外键用表内 ID，跨 API 的岗位标识仍用 `position_uid` 和已有 `seat_id`。姓名、标题、`seat_type` 用作展示或人工核对线索。
- **业务时间。** 已有 `tenures.start_date/end_date` 为闭区间，`end_date` 是最后在任日。新增状态区间字段用 `valid_from`（含）和 `valid_until`（不含）。转换时明确的 `end_date` 加一天得到排他右界。集合内各端点按日历排序，闭区间要求起点不晚于终点，半开区间要求已知终点晚于起点。公告发布日期从 `sources.published_at` 读取，决定日可单独记录，`as_of` 始终查询业务时间。事后更正通过 `dataset_version` 与更正记录追溯。
- **时间精度。** 新事实的事件日期和区间端点使用 `DateBound { date: date, precision: day | month | year }`。序列化均为 `YYYY-MM-DD`，月和年分别用当月一日与当年一日作为编码锚点。计算时展开为可能日期范围 `[lo, hi]`。区间在 `as_of >= from.hi` 且 `as_of < until.lo` 时确定有效，在 `as_of < from.lo` 或 `as_of >= until.hi` 时确定无效，其余返回边界待核实。空边界与日期精度分开，右界空时须标 `end_state: open | unknown`，分别表示未记终止且最后已知仍有效、已知范围不足。未知左界在允许的集合中用 `null`。明示无效或未收录、日期边界不确定、超覆盖沿用最后已知状态分别返回。现有任期保留原日期和精度，兼容查询可继续使用旧锚点。新时点视图须标注近似边界，旧的月末回填须依据原始来源归一化。
- **区间检查。** 同组区间的必然重叠拒绝发布，可能重叠须补证据或以待核实发布且退出确定性统计。两段由同一次变动交接时可共用同一个有效边界，`change_id` 或领域内的交接引用必须显式指向这次交接。仅日期锚点相同不足以确认同一次交接。任期仍须通过现有的实际存储区间校验。
- **结束边界换算。** `valid_until` 可附 `offset_days: 0 | 1`，默认 0。来源给出最后有效日而精度低于日时，保留来源的年月锚点并设为 1，查询时对 `lo` 和 `hi` 都加一天。空右界且 `end_state=open` 时在证据所覆盖的查询窗口内按开放区间处理。未知边界仅在其他已知边界足以排除时点时返回确定无效，其余为待核实。
- **证据。** 新事实统一带 `evidence[]`，元素含 `source_id: int FK`、`supports: enum`、可选 `locator: string`（页码、段落或表行）。声明了起止、原因、去向或承继等不同事实时，分别标记证据支持范围。一条公告可以支持多条事实，失效链接可补 `sources.archive_url`。旧任期继续要求 `source_id`，`end_source_id` 用作原有结束证据。旧内联 URL 经核对后归入 `sources`，复用已有出处时保留引用粒度。
- **核验。** 新事实使用 `verification_status: verified | provisional | unverified | disputed`。建议采用数据治理的严格口径，`verified` 要求至少一条 A 级证据、交叉核对与双人复核。证据可按字段组分别核验，响应中的整条 `verified` 布尔值只在所声明字段均核验通过时为真。冲突证据保留各方出处，待裁定的值以 `disputed` 呈现。无来源记录仅作为 provisional/unverified 待补条目，旧任期的必填来源规则继续有效，C 级作线索，D 级按治理规则排除。 [数据治理](../data-governance.md)
- **词汇。** 稳定枚举编码由 `vocabulary.json` 管理，标签经 `GET /api/v1/meta/vocabulary` 提供。新增等级编码用体系限定，同名标签可以有不同代码。API 返回稳定 ID、可读标签、证据和精度。 [词汇表](../../backend/app/data/vocabulary.json)

## 3. 字段与约束

### 3.1 机构、历史版本与承继

| 集合 | 关键字段 | 约束 |
| --- | --- | --- |
| `organizations`（复用） | `id: string PK`、原生命周期、机构分类；现有名称、父节点和机构级别作兼容投影 | 同一实体改名或调整隶属关系沿用 ID。机构保留至撤销后供历史查询 |
| `organization_versions` | `id`、`organization_id: string FK`、`valid_from/until: DateBound?`、`name/short_name: string`、`aliases: string[]`、`parent_id: string? FK`、`institution_rank: code?`、`from_change_id/until_change_id: string? FK` | 同机构纳入确定性视图的版本区间无重叠，版本落在机构生命周期内。别名属于当期版本。父节点在该期间存在，主隶属关系在任一确定时点无环。父节点为空时区分明确顶级与未收录 |
| `organization_changes` | `id`、`kind: establish / rename / abolish / merge / split / reparent / regrade`、`effective_on: DateBound`、`decision_on: DateBound?`、`participants[] { organization_id: string FK, role: subject / predecessor / successor }`、`links[] { from_id, to_id: string FK, scope: full / partial, scope_note: string? }` | 参与方按 `(organization_id, role)` 唯一。继承边两端必须有对应角色，禁止自环和生命周期承继环。按动作校验前后状态及参与方基数 |

设立开启首版，撤销关闭末版。设立决定日、成立生效日和挂牌日可以各异。改名、改隶与调级关闭旧版并从同一边界开启新版，任职仍关联原岗位。撤并可有多个前身和后继，每条实际承继关系单独列边，避免对两组参与方做笛卡尔积。吸收合并保留吸收方 ID，新设合并分配新机构 ID。同一机构挂两块牌子时使用当期别名或既有岗位等价关系。

新版本的边界引用变迁记录时自动校验与动作日期一致。版本是时点状态的读取依据，变迁记录负责动作类型、参与者和承继。缺少历史证据的现状只作为覆盖范围内的已知观察。`valid_from` 有时是现有数据窗口的起点，须有成立证据才可生成 `establish`。只有唯一且完整的后继才适合投影为兼容的 `successor_id`。

### 3.2 任职、免职与去向

| 集合 | 关键字段 | 约束 |
| --- | --- | --- |
| `tenures`（复用） | `id: int PK`、`officer_id/position_id: int FK`、原起止字段、精度、信源与三个布尔标记。可扩展 `appointment_type: appointed / elected / acting / co_opted / unknown` | 一人一岗一段连续任职，同一 `(officer_id, position_uid)` 无重叠。代理转正式分段，跨岗兼任可并行。单人岗位的不同人员正式占位按现行兼任豁免校验，多人岗位允许多人重叠 |
| `tenure_exits` | `tenure_id: int PK/FK`、`action: removal / resignation_accepted / term_expired / cessation / unknown`、`reason: transfer / retirement / resignation / term_complete / discipline / death / reorganization / other / unknown`、`effective_on/decision_on: DateBound?`、`detail: string?`、`destinations[]`、`related_event_ids: int[] FK` | 每条任期零或一条最终离任事实。要求任期已知结束，生效日有据才写。原因、相关个人事件和去向各自须有可核对证据 |

`action` 描述公开决定或终止方式，`reason` 描述有明确证据的原因。公告只说免职时填 `action=removal`、`reason=unknown`。本草案把 `effective_on` 定义为首个不再持有该职的日期。日精度且来源语义明确时，`effective_on = end_date + 1 day`。来源若明示公告日为最后一日在任，则该公告日进入 `end_date`。含混的生效日留空或保留月/年精度，独立记录决定日和发布日期。

`destinations[]` 是带类型的对象。 `new_tenure` 指向 `tenure_id: int FK`，`organization` 指向 `organization_id: string FK`，`public_status` 指向 `event_id: int FK`，例如有公示的退休。每项带对应证据，按类型和目标键去重。同一人才能关联接续任期，目标不可为原任期，且确认的接续链无环。证据可确认去向单位而尚无岗位；若只有任期排序结果，后端只返回按时间推导的 `next`。辞去一个职位、接受审查或失去党内身份均不会自动结束其他任职，个人整体状态需凭个人事实和仍有效的任职分别判断。

### 3.3 简历条目

| 集合或视图 | 关键字段 | 约束 |
| --- | --- | --- |
| `resume_entries` | `id`、`officer_id: int FK`、`kind: education / employment`、`valid_from/until: DateBound?`、`end_state`、`organization_id: string? FK`、`organization_name_as_reported: string?`、`text_as_reported: string`。教育可填 `program/field/degree: string?`，工作可填 `role_as_reported: string?` | 同一条经历补多份出处时合并证据。允许在职学习、兼职和无完整起止的经历。只有姓名或单位文本时先核对人员键，单位未建档保留原文 |
| 履历视图（派生） | `kind: education / employment / office / party_identity`、`fact_id`、区间、证据。职务按 `tenures.id`，身份按 `identities.id` | 可确认岗位及任期边界时创建或补充原 `tenure`，原简历出处挂到该事实。只到月份但无法满足现行入库条件时，暂留原文经历和核验状态。出处补齐后用显式 ID 关联迁移，展示端按事实 ID 去重 |

学历摘要、正文简历和条目可以同时展示。未注明取得学位的学习段只记学习经历。明确公布的履历可早于地图覆盖起点，API 分别报告履历和地图覆盖，任职天数与甘特图的裁剪日期仍由后端计算。

### 3.4 机构级别、岗位级别与个人职级

| 集合 | 粒度与字段 | 约束 |
| --- | --- | --- |
| `organization_versions` | 一个机构当期的 `institution_rank: code?` | 调级开启新版。允许级别待考 |
| `position_rank_periods` | `id`、`position_id: int FK`、`scheme_code/rank_code: code`、`valid_from/until: DateBound?`、`end_state` | 同一 `(position_id, scheme_code)` 的确定区间无重叠，落于岗位有效期。调级保留岗位 UID |
| `officer_rank_periods` | `id`、`officer_id: int FK`、`scheme_code/rank_code: code`、`valid_from/until: DateBound?`、`end_state`、`change_kind: initial / promotion / demotion / conversion / unknown`、`context_tenure_id: int? FK` | 同一 `(officer_id, scheme_code)` 的确定区间无重叠，不同体系可并行。关联任期须属同一人，个人职级起止以对应职级证据为准 |

词汇表为 `scheme_code + rank_code` 提供合法值、标签和体系内可选排序。体系草案包括机构规格、岗位级别、公务员职级、军衔等，由项目评审确认收录范围。个人记录须有明确授予或变动出处。既有 `positions.rank` 保留显示排序语义，`positions.rank_level` 和 `tenures.rank_level` 保留旧响应口径。中央导入可从机构级别填充这两个 `rank_level`，所以迁移时逐条确认它能否作为岗位级别证据，个人职级从独立材料录入。查询返回个人多体系结果及各自出处，未收录时显示待补充。 [中央导入](../../scripts/import_central_officers.py)

## 4. 关系图与查询

```mermaid
flowchart LR
  O[organizations] -->|机构 ID| V[organization_versions]
  O -->|参与者和承继边| C[organization_changes]
  C -->|变动边界| V
  O -->|可选所属机构| P[positions]
  P --> PR[position_rank_periods]
  O -->|可选单位| R[resume_entries]
  H[officers] --> R
  H --> T[tenures]
  P --> T
  T -->|零或一| X[tenure_exits]
  X -->|可选去向任期| T
  X -->|可选去向单位| O
  H --> I[identities]
  H --> E[events]
  X -->|相关事件或状态| E
  H --> HR[officer_rank_periods]
  S[sources] -.->|每条事实的证据| F[各专用事实集合]
```

给定 `as_of`，岗位详情先取该日任期和岗位级别，再以岗位的机构外键取当日机构版本。个人详情独立取有效职级和党内身份。离任原因按任期键查，用离任边界确定何时进入历史视图。中央详情依旧保留之后才开始的任期，返回「尚未到任」，当前有效统计排除这些任期，已开始的在任时长截到查询日。任期明确的结束日期始终按记录显示，缺失时现有接口仍按规则展示「至今」。新读模型可另附最后已知状态与证据覆盖信息。

页面时间轴继续使用会议闭幕日作锚点，中央全会与全国人大第一次会议保留 `plenum` 和 `npc` 区分，中央换届按既定一中全会日期。机构或个人事实的生效日依其来源，一个会议可提供多个事实的证据。党代会与七中全会节点继续按现有时间轴规则过滤。 [时间轴规则](../data-write-rules.md#5-时间与任期)

## 5. 三组样例走查

以下均为虚构记录。为便于阅读，省略证据定位、公共核验字段和未用字段。日期默认日精度，`S*` 是样例信源键的简写。

### 5.1 两个机构并入新设机构

| 记录 | 数据 |
| --- | --- |
| `organization_changes M1` | `merge`，2024-06-01 生效，前身 `org:A, org:B`，后继 `org:C`，边 `A→C, B→C` 均 `full`，来源 `S1` |
| `organization_versions VA, VB` | `valid_until=2024-06-01`，`until_change_id=M1` |
| `organization_versions VC1` | `org:C`，`valid_from=2024-06-01`，父机构 `org:D`，`from_change_id=M1` |
| `organization_changes M2` 与版本 `VC2` | `reparent`，来源 `S2`。2025-01-01 起 `C` 隶属 `org:E`，`VC1` 同日停止生效 |

2024-05-31 查到 A、B 和原岗位。2024-06-01 机构树查到 C 隶属 D，旧机构详情仍可查到承继边及历史岗位。来源若只确认组织承继，原岗位退役及人员任免仍需各自出处。2025-01-01 查到同一 C 隶属 E，查 2024-12-31 仍返回 D。

### 5.2 免职调动、保留兼任

| 记录 | 数据 |
| --- | --- |
| `tenures 101` | 人员 42、岗位 501，2022-07-01 至 2024-08-31，来源 `S3`，`end_source_id=S4` |
| `tenures 102` | 同一人员、岗位 502，2024-09-01 起代理，`is_acting=true`，来源 `S4` |
| `tenure_exits 101` | `action=removal`，`reason=transfer`，2024-09-01 生效，去向 `new_tenure→102`，`S4` 明确免去原职并赴新岗 |
| `tenures 103` | 同一人员、岗位 503，2023-02-01 起兼任，`is_concurrent=true`，来源 `S5` |

08-31 查到 101 和 103。09-01 查到 102 和 103，101 进入历史履历并可穿透到 102。若 `S4` 只公布免职，则 101 只展示免职方式，原因待考，102 需另有来源才能收录。代理转正时，102 在正式任职日前一日结束，同一岗位另开正式任期。

### 5.3 在职学习与职级晋升

| 记录 | 数据 |
| --- | --- |
| `resume_entries EDU1` | 人员 42，`education`，在职学习。两端均为月精度，`valid_from.date=2021-09-01`，`valid_until={ date: 2024-06-01, precision: month, offset_days: 1 }`，来源 `S6` |
| `position_rank_periods PG1` | 岗位 503，`scheme_code=position_level`，当期代码 `departmental`，来源 `S7` |
| `officer_rank_periods RG1, RG2` | 人员 42，体系 `civil_service_grade`，样例代码 `grade_B` 在 2025-03-01 停止生效，`grade_A` 同日生效，`change_kind=promotion`，任职背景 103，变动来源 `S8` |

同一履历可显示 103 与 EDU1 的交叠。2025-02-28 返回个人职级 B，03-01 返回 A，岗位 503 与机构的级别分别按各自记录读取。若晋升来源只给月份，3 月边界期间返回待核实而非用 3 月 1 日作为确定生效日。

## 6. 规则差异与待决事项

| 问题 | 建议决策 |
| --- | --- |
| 核验准入标准 | 写入规则允许 A/B，数据治理要求 A 加交叉核对和双人复核，脚本当前用 `source_type + confidence + HTTPS URL` 判资格。建议统一采用严格口径，并评审旧 `verified` 的迁移映射。 |
| 粗粒度边界、离任当日与校验 | 治理文档的月首锚点和后任取得整月属于旧兼容口径。当前脚本还要求 `sources.event_date` 与到任日相等，并把结束出处的事件日视为最后在任日的次日。建议按事实上的证据角色分别校验决定日、生效日与最后在任日。同岗位同日交接若明确涉及日内先后，先留粒度待评审，当前日级唯一性规则继续适用。 |
| 机构历史与旧字段所有权 | 评审 `organizations.valid_to` 的存量边界解释及回填范围。上线后由变迁与版本在一次原子发布内同步更新兼容字段，确定唯一完整后继才写 `successor_id`。为尚无机构外键的省级岗位逐条补证据，允许历史机构信息暂缺。 |
| 中央重建与稳定键 | 评审中央扩展事实由 seed 配套维护还是由导入器按数据所有权保留。导入需保留既有岗位与任期关联键，或以经核对的键映射重连后才允许发布。当前同人同标题的额外校验建议改用显式岗位等价关系，并复核 `seat_id` 与实存 `code` 的映射。 |
| 去向、离任原因与人员整体状态 | 评审转岗去向能否多条公开展示、哪些原因能进入统计。建议仅用有明确证据的去向计算调动，保留任期状态与个人状态的双维查询。0–31 天的合理空档可用作审阅提示。 |
| 职级体系以及历史简历范围 | 确认首批等级体系与编码、岗位调级证据和制度变更时的编码版本。历史简历可能早于地图覆盖，新增早期人员或资料不全人员可能触及现行出生年和籍贯录入要求，须先评审身份消歧和资料准入。 |
| 发布和接口兼容 | 评审新集合的 schema 版本、前端可用事实键清单，以及 `dataset.json` 与 SQL 装载的版本一致性。兼容投影和陈旧数据需明确覆盖期限。 |

后续实施宜先冻结样例与字段契约，再为 JSON 写入、中央构建及导入、API 投影增加校验。重点覆盖旧 ID 保持、双牌去重、挂接缺失、跨日闭区间、模糊边界、无环机构树和职级独立变动。规则变更同步评审 `AGENTS.md` 与写入规则，数据写入走原子替换和仓库规定的校验、后端测试与前端构建。 [现行校验器](../../scripts/validate_dataset.py)
