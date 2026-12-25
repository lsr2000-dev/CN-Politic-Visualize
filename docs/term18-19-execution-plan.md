# 十八、十九、二十届中央委员会全量资料与简历执行计划

> **状态**：活动（执行计划；下方“当前状态（2026-12-23）”为起点快照，保留不改）  
> **审阅日期**：2026-12-25  
> **当前基线**：见 [status.md](status.md)。本轮当前状态：`temporal` 已写入 `cc:18`/`cc:19` 的 `committee_terms` 与 821 条 `committee_actions`，M1b-2 + M1c 已于 2026-12-25 联合验收，`/temporal/committee` 与 `/temporal/committee/evolution` 支持 `term_id=cc:18`/`cc:19`/`cc:20`；旧 `/central` 历史日期保留 legacy 兼容投影；M3–M5 待推进。BIO-20 仍为 369/7（见 [term20-profiles.md](term20-profiles.md)）。

> 本文件是「十八、十九、二十届中央委员会全体成员（中央委员＋中央候补委员）基础资料与逐人简历」任务的执行清单，
> 接续 [term20-execution-plan.md](term20-execution-plan.md) 第 16 项（历史推广，原 P3 当前范围外）。
> 二十届统一时态试点已验收（01–12 项）；本任务把十八、十九届套用同一口径，并全量补三届逐人资料与简历。

## 简历字段要求（本次范围更新）

每份简历必须包含，且以**最新、最晚公开的权威结果**为准（同一事项多版本取最新官方结果；已有资料复核订正补全，不重复建档）：

| 要求字段 | 数据落点 |
| --- | --- |
| 姓名 | `officers.name` |
| 性别 | `officers.gender` |
| 民族 | `officers.ethnicity` |
| 学历（学位） | `officers.education` + `officers.degree` |
| 入党时间 | `officers.party_join_date`（+ `_precision`） |
| 参加工作时间 | `officers.work_start_date`（+ `_precision`） |
| 参加工作后全部工作经历（起止时间、单位、职务，按时间顺序） | `resume_entries`（kind=work/secondment/temporary_assignment，`start_date`/`end_date`/`organization_id`/`reported_text`/`tenure_ids`）+ 已有 `tenures`（任职） |

> 工作经历「从参加工作起完整」，其起始年份可远早于 2012 地图覆盖期。当前 `resume_entries` 校验
> 限定在二十届窗口（`START<=date<=END`），故 M1 必须先行把「简历窗口」与「在任覆盖窗口」解耦。

## 0. 起点快照（已核实，2026-12-23；历史记录，不代表当前）

> 以下数字与测试数为 2026-12-23 起点快照，保留作历史证据；当前基线只看 [status.md](status.md)。

基线全绿：`validate_all.py` 0 问题，backend `pytest` 190 passed，frontend `pnpm build` 成功。

| 指标 | 当前值 |
| --- | --- |
| officers | 959（性别 640、民族 638、出生月 266、入党 400、参加工作 190、学历 213、学位 170、bio 377） |
| identities | 161（十七—二十届政治局/书记处/纪委） |
| central_memberships（legacy） | 399 人 525 行，term18=272 行、term19=253 行 |
| central_unlinked_roster | 242 个 `source:ordinal` 位置（未绑定档案） |
| temporal | 仅二十届：`cc:20`，窗口 `2022-10-23..2026-10-29`，mandates=376，resume_entries=0，committee_terms=0，committee_actions=0 |
| sources | 549（official 277 + official_media 270，verified 547） |

### 关键结论

1. **十八、十九届名册与届内变动已经完整存在种子中**（`scripts/central_seed.py`）：
   - `HISTORICAL_ROSTERS`：source 21=十八届委员 205、22=十八届候补 171、23=十九届委员 204、24=十九届候补 172（顺序即官方名单顺位）。
   - `HISTORICAL_CHANGES`：各次全会递补/开除/留党察看/撤职，按 `(来源, 序号)` 定位。
   - `HISTORICAL_DEATHS`、`HISTORICAL_NOTICES`：逝世、审查通报。
   - `build_central.py::historical_rosters()` 据此重建 legacy 名册，并已核对「人数=TERM_COMPOSITION」。
2. **230 名未关联人员**（候补为主，18 候补 116 + 19 委员 1 + 19 候补 125 个名字，去重 230 人）尚无 `officers` 记录，需建档并绑定名册。
3. **统一时态模型目前硬编码为二十届单届**：`membership.py` 的 `START/END/TERM/TERM_ID` 及 `model.py::SCOPE` 锁定 `cc:20`，`resume_entries`/`committee_actions` 的日期校验限定在二十届窗口，故十八、十九届尚无统一时态、无简历条目、无变动明细。
4. **简历（resume_entries）对所有人均为 0**，是全量补资料的主缺口，且须逐人核验官方来源。

## 1. 执行顺序与依赖

| 里程碑 | 工作 | 前置 | 产出 |
| --- | --- | --- | --- |
| M1 架构 | 时态模型扩展到十八—二十届三届 + 简历窗口解耦 | 基线 | `cc:18`/`cc:19`/`cc:20` 三届 committee_terms/actions、跨届查询与校验、回放；resume 可早于覆盖期 |
| M2 名册补全 | 230 名未关联人员建档并绑定（18/19）；20 届已迁移复核 | M1（数据准备可与 M1 并行） | 名册守恒：18=205/171、19=204/172 + 全部变动 |
| M3 基础资料 | 三届逐人：性别/民族/出生精度/籍贯/入党/参加工作/学历学位 | M2 | 逐人字段有出处，最新官方结果为准 |
| M4 简历 | 三届逐人 resume_entries 全量录入（参加工作后全部工作经历，起止/单位/职务） | M1、M2 | 每段有时点、单位、职务、原文、来源 |
| M5 验收 | 校验/测试/构建、质量中心查缺、报告 | M1–M4 | 全绿 + 覆盖/缺口报告 |

## 2. M1 架构：时态模型跨届（代码，可验证）

### 2.1 现状
- `backend/app/temporal/membership.py`：`TERM=20, BODY="party:central_committee", TERM_ID="cc:20", START="2022-10-23", END="2026-10-29"`；`migrate_memberships()` 只迁移二十届。
- `backend/app/temporal/model.py`：`SCOPE` 单届；`validate()` 校验单届 composition 与 `base_versions` 窗口。
- 依赖 `START/END` 的还有 `time_rules.py`、`resume.py`、`evidence.py`、`versions.py`、`query.py`、`roster.py`、`committees.py` 及各 service/router。

### 2.2 目标结构
- `coverage_start = "2012-11-15"`（十八届一中全会闭幕日）、`coverage_end = "2026-10-29"` 不变。
- `committee_terms`：三条届次 `cc:18`（2012-11-15..2017-10-24）、`cc:19`（2017-10-25..2022-10-22）、`cc:20`（2022-10-23..2026-12-24；运行时由默认届次合成，数据字段只存前两条）。
- 十八/十九届名册迁移为 `mandates` + `committee_actions`：初选 `elect`、递补 `promote`、开除/撤职/辞职/逝世 `leave`，审查 `review`，补选 `by_elect`；未绑定档案者 `officer_id` 留空、保留 `roster_ref`。
- 稳定 ID 规则：`cc:{term}:{source_id}:{ordinal}`（沿用二十届 `cc:20:{sid}:{ord}` 命名法），不因档案补绑定而改 ID。
- `SCOPE` 改为覆盖窗口描述，`term_id` 由查询参数选择，默认仍 `cc:20` 以保持旧契约。

### 2.3 迁移与校验
- 在隔离副本先迁移 18/19，双读对照 legacy `central_memberships` 与 temporal 名册（人数、顺位、变动日）。
- 保留 legacy 投影（`legacy_memberships`）不破坏旧接口；逐日核对三届「委员+候补+离任=初始数」守恒。
- 跨届边界：十八届末 `2017-10-24`、十九届首 `2017-10-25`、二十届首 `2022-10-23`，连任者各届独立资格。
- 逐批 `validate_all.py`、`pytest`、`pnpm build`、`check_term20.py` 回归，新增跨届与回放测试。

### 2.4 M1b-2 + M1c 联合迁移清单（2026-12-25 已完成联合验收）

> **执行结果**：数据侧已通过 `central_seed.historical_committee_facts()` → `build_central.py` → `import_central_officers.py` 写入 `dataset.json.temporal`；`SCOPE.coverage_start` 调整为 `2012-11-15`，`party:central_committee` 的机构观察起点同步覆盖 `cc:18`；`model.validate` 增加三届初选人数守恒校验；`temporal` 查询、公开日过滤、委员会演变、人物档案与回放支持 `cc:18`/`cc:19`/`cc:20`；旧 `/central` 历史日期仍走 legacy 兼容路径；新增 `backend/tests/test_cross_term_committees.py`。`docs/term20-current.json` 已按审阅后差异更新，旧基线归档为 `docs/archive/baselines/term20-before-m1bc-2026-12-25.json`。

M1b-2 单独扩展窗口曾导致 `pytest` 28 项失败（服务层仍硬编码 `cc:20`）；因此数据扩展与服务泛化必须在同一批完成，失败则整体回退并保留草案产物。

**数据侧（M1b-2）**

1. 以 `scripts/_gen_historical_committee.py` 生成的 `committee_terms`（`cc:18`/`cc:19`/`cc:20`）和 `committee_actions`（含 initial elect、promote、leave 等）为草案，核对 752 个名单位置、821 条动作与三届人数守恒。
2. 在隔离副本写入 `dataset.json.temporal` 的 `committee_terms` / `committee_actions`；保留既有 `mandates`、legacy `central_memberships` 与现有来源编号、officer_id 绑定。
3. 校验 `cc:18`（2012-11-15..2017-10-24）、`cc:19`（2017-10-25..2022-10-22）、`cc:20`（2022-10-23..2026-12-24）边界与跨届连任的独立资格。

**服务侧（M1c）**

- 已参数化/更新：`api/temporal.py`（全体届次窗口与按 `term_id` 校验）、`temporal/membership.py`、`temporal/committees.py`、`temporal/model.py`、`temporal/publication.py`、`temporal/query.py`、`temporal/roster.py`、`services/dossier.py`、`services/quality_term20.py`（质量清单继续只检查 `cc:20`）及 `scripts/replay_term20.py`。
- 兼容路径：`services/central.py` 的 `/central/*` 聚合接口在历史日期继续读 legacy 投影，`/central/*` 的二十届视图继续读取统一时态；这是旧契约兼容设计，不再宣称“十八/十九届运行时不可查”。
- 默认查询仍保持 `cc:20` 兼容；`term_id` 可显式选择 `cc:18`/`cc:19`；跨届查询不得把不同届次合并计数。
- 更新依赖单届窗口的测试：2022-10-22 边界调整为 `term_id` 范围校验，旧 `central` 兼容断言保留；新增 `test_cross_term_committees.py` 覆盖三届人数守恒、公开日过滤、API 窗口与档案/演变查询。
- 同步 `scripts/check_term20.py` 基线与 `docs/term20-current.json`：本轮仅 `temporal` 摘要发生变化，旧基线已归档。

**验收门槛**：`validate_all.py` 0 问题；backend pytest 全过；frontend test/build 通过；`check_term20.py docs/term20-current.json` 通过；三届逐日/关键边界人数守恒；legacy 名册与统一时态双读一致。

## 3. M2 名册补全：230 名未关联人员

- 以 `HISTORICAL_ROSTERS` 中 230 个唯一姓名为对象建档，写入 `officers`（唯一 `id`/`slug`、`name`、`birth_year`、`native_place` 至少）。
- 姓名消歧：同名（如「王宁（武警）/（福建）」「邓小刚（解放军）/（四川）」）按原文括号标注与籍贯区分，禁止按姓名合并。
- 数据来源：优先官方简历/当选名单/人事档案；Wikipedia 仅线索。已核验的填 `verified`，未核验标 provisional。
- 绑定：把 name-only 名单位置改为对应 `officer_id`，重跑 `build_central.py + import_central_officers.py`，核对人数守恒。

## 4. M3 基础资料 / M4 简历

- 逐人补：性别、民族、出生（含精度）、籍贯、入党/参加工作、学历学位；每字段有 `source_id` + 原文定位。
- `resume_entries` 按 `term20-maintenance.md` 口径：education/training/work/secondment/temporary_assignment/personal_rank/other；日期精度 day/month/year；已定位任职关联 `tenure_ids`（`mapping=full/partial`），避免重复。
- 走 `maintain_term20.py` 或种子导入流程，不手改生成产物。

## 5. 验收与报告

- `validate_all.py` 0 问题、backend `pytest` 全过、frontend `pnpm build` 成功。
- 对照质量中心/数据管理中心看板查缺并处理实质缺口。
- 报告：覆盖人数、来源情况（A/B/C/D 分布与 verified 比例）、仍存缺口、验证结果。

## 6. 执行记录

- **M1a 已验收（2026-12-23）**：简历窗口与覆盖窗口解耦。`membership.py` 新增 `RESUME_START="1920-01-01"`；`resume.py::validate_entry` 的窗口检查与任职关联钳制改用 `RESUME_START`。新增测试 `test_resume_entry_may_predate_the_map_coverage_window`（1978–1982 工作经历可校验、入履历）。`validate_all.py` 0 问题，backend `pytest` 全绿、resume/dossier 专项通过。主数据摘要未变。
- **M2 名册绑定第一批已验收（2026-12-23）**：核实 230 名未关联人员真实构成 = **49 名可绑定已有档案** + 181 名需建档（同名如王宁/王宁武警需消歧）。`central_seed.py` 增 `ROSTER_NAME_BINDINGS`（47 名，排除同名歧义），`build_central.py::historical_rosters` 按名解析绑定；重建后 unlinked 242→**194**、memberships 399→437 人（48 行，金东寒跨两届计 2 位置）。`validate_all.py` 0 问题、`pytest` 191 passed。经官方来源核出张晓明出生年 1963（Wikipedia 刮取误为 1959）。
- **M2 名册建档第六批已验收（2026-12-23）**：6 名（田国立1959、寇伟1961白族、王作安1958、尔肯江·吐拉洪1964维吾尔族、贺东风1966、曹建国1963），登记来源 1422–1427，绑定 6 个位置。重建后 officers 986→**992**、unlinked 167→**161**，`test_historical_bindings.py` 计数更新（cc:18=292 / cc:19=299）。`validate_all.py` 0 问题、`pytest` **198 passed**。
- **M1b-1 数据生成已验收（2026-12-23）**：`scripts/_gen_historical_committee.py` 从种子生成 `cc:18`/`cc:19` 的 `committee_terms`（2 条）与 `committee_actions`（821 条 = elect 752 + promote 24 + leave 45），mandates 752（linked 510 + unresolved 242）。守恒核对：十八届 376=340+36、十九届 376=367+9。产出 `scripts/_historical_committee_facts.json`。留党察看以 reason=probation 表达（已在 `committees.EXIT` 增补）。
- **M1b-2 尝试与回退（2026-12-23）**：`START→2012-11-08` + `TERM20_START` 拆分、`central_seed.py` 集成 821 条 actions 后重建 `central.json`/`dataset.json`，`validate_all.py` 通过（数据合法）。但全量 `pytest` 28 失败——**关键结论：窗口扩展必须与服务层泛化（M1c）同一批完成**。失败分两类：
  - 服务层仍硬编码 `cc:20`：`roster.py::roster_rows/roster_stats`（`committee_stats` 对 2022 前日期触发 `KeyError: 'members'`）、`central.py::committee`（`m["term_id"]==TERM_ID`）、`committee_evolution.py`/`dossier.py`/`quality*.py`；
  - 测试期望仍是单届窗口（边界 2022-10-22 应 422、tenure 739、quality 646 等）。
  已回退运行时代码并还原数据文件，恢复绿基线（191 passed）。生成逻辑与数据产物保留（`central_seed.py::historical_committee_facts`、`_gen_historical_committee.py`、`_historical_committee_facts.json`），下一轮按「M1b+M1c 一体」重做。

- **M1b-1 与 M2 关联复核已验收**。三个生成入口共用按信源和顺位保存的人员编号，取消按姓名绑定。旧记录中的 510 个已关联、242 个未关联更新为 564 和 188。共核对 752 个名单位置及 821 条动作，修正 3 条处分原因和 1 次递补漏计。见[逐项复核及快照记录](archive/historical-binding-audit.md)。
- **同名人员第一轮复核已验收**。十八届 21:77、22:86 已分别关联 #968、#969，二十届 3:12 统一使用 #836。详见[身份复核与验收](term20-profiles.md#li-wei)。
- **M1b-2 + M1c 联合迁移已验收（2026-12-25）**：`build_central.py` 将 `historical_committee_facts()` 的 `cc:18`/`cc:19` terms（2 条）与 actions（821 条）并入 `term20_facts`，`import_central_officers.py` 写入运行时；`dataset.json.temporal` 新增 `committee_terms`/`committee_actions`，`SCOPE.coverage_start` 为 `2012-11-15`，`party:central_committee` 生命周期起点对齐 `TERM_COVERAGE_START`。`TemporalIndex` / `committee_evolution` / `dossier` / HTTP `term_id` 支持 `cc:18`/`cc:19`/`cc:20`；`quality_term20` 继续只审 `cc:20`。验证：`validate_all.py` 0 问题，backend `pytest` 265 passed，frontend `pnpm test` 58 passed、`pnpm build` 成功，`check_term20.py docs/term20-current.json` 82 项通过（旧基线归档为 `archive/baselines/term20-before-m1bc-2026-12-25.json`）。限制：旧 `/central/*` 历史日期仍读 legacy 投影；个人任职/事件与机构观察窗口未扩展到 2012；M3–M5 待推进。
- **下一步**：推进 M3 基础资料与 M4 简历（优先补核二十届剩余 7 份请见 [term20-profiles.md](term20-profiles.md)），并处理 BIO-20 身份阻塞项。

## 7. 本任务范围说明与风险

- 十八、十九届名册与届内变动的「官方名单 + 变动」底稿已在种子中完备，是本任务最大既有资产。
- 简历全量录入依赖逐人官方来源，无法凭推断补造；按规则「不编造、不推断缺失信息」，无来源项显式留缺口。
- 时态模型跨届是较大重构，将分小批、每批跑全量校验与回归，避免破坏已验收的二十届与省级模块。
