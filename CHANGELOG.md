# 版本日志

## 文档基线同步 — 2026-12-26（未发布）

- 按项目现状同步活动文档：`docs/status.md`、`docs/roadmap.md`、`docs/README.md`、`docs/architecture.md` 与根 `README.md` 更新首页「会议资料」为 260 场、7 种会议类型（全国代表大会、中央全会、全国代表会议、政治局会议、政治局常委会议、中央工作会议、文革碰头会），并记录类型标签统一为中文的修正。
- 更新当前验证基线：backend pytest 277 passed、frontend pnpm test 72 passed、production build 成功、`check_docs.py` 70 个 Markdown 文件、`check_api_docs.py --strict` 39 应用路由 / 42 文档路由、`check_term20.py` 82 项通过、`perf_check.py` 通过、`validate_all.py` 0 问题。

## 会议资料独立查看 — 2026-12-25（未发布）

- **独立 Reference 数据**：新增 `scripts/build_party_meetings.py`，从 `docs/reference/党代会与中央全会/` 的 CSV / Markdown / JSON 解析并校验，生成 `frontend/public/data/party-meetings.json`；覆盖中共八大（1956-09-15）至 2026-12-22 共 260 场会议，包括 14 次全国代表大会、87 次中央全会、1 次全国代表会议（1985 年全国代表会议）、56 场政治局会议（含政治局扩大会议）、67 场政治局常委会议（含常委扩大会议、常委碰头会）、6 场文革碰头会和 29 场中央工作会议，格式统一为日期、地点、主题、文件、人事变动、详细资料与来源，并保留全国代表会议不计入全国代表大会与中央全会连续序列的说明。
- **首页入口与弹窗**：新增 `MeetingReferenceButton.vue` 与按需加载的 `MeetingReferenceDialog.vue`，在 `MapStage.vue` 首页概览标题下增加「会议资料」按钮；弹窗支持届次筛选、会议类型筛选（全国代表大会 / 中央全会 / 全国代表会议 / 政治局会议 / 政治局常委会议 / 中央工作会议 / 文革碰头会）、关键词搜索、来源折叠注与详细资料展开，复用现有深色图谱样式和焦点管理，不改动主时间轴、主数据、API 或既有视图。
- **专题参考补充**：新增 `docs/reference/党代会与中央全会/中共八大以后全国代表会议资料.md` 与其结构化数据 `中共八大以后全国代表会议资料.json`，单独整理中共八大以后唯一一次党的全国代表会议（1985-09-18 至 09-23），记录议题、文件、131 人退出与各项增选结果、口径差异及出处，并在 `docs/README.md` 参考索引中登记；首页会议资料弹窗已按统一格式收录该会议。
- **政治局会议资料**：新增 `docs/reference/党代会与中央全会/中共八大以来重要政治局会议与政治局扩大会议资料.md`，按“重大制度、历史转折、领导机构调整、重要战略与规划”口径整理 1958—2026 年 54 条重要政治局会议与政治局扩大会议，附分时期说明、与全国代表会议/中央全会的范围区分及官方资料来源；首页会议资料弹窗按单次日期拆分收录 56 场；未接入主数据、API 或主时间轴。
- **政治局常委会议资料**：新增 `docs/reference/党代会与中央全会/中共八大以来重要政治局常委会议与常委扩大会议资料.md`，整理 1959—2026 年 64 条重要政治局常委会会议、常委扩大会议与常委碰头会，并单列 1967—1969 年文革特殊时期代行常委会职能的中央文革碰头会、小组会 6 条；注明会议性质、名称异说、收录边界与 47 条来源，在 `docs/README.md` 参考索引登记，并与政治局会议资料互相链接；首页会议资料弹窗按单次日期拆分收录 67 场。
- **中央工作会议资料**：新增 `docs/reference/党代会与中央全会/中共八大以来重要中央工作会议资料.md`，整理 1958—2001 年 29 条重要中央工作会议（含南宁、成都、第一次郑州会议，七千人大会，1964—1965 年全国工作会议及 1978、1979、1980、1988、1991、2001 年会议）；说明 1994 年后中央经济工作会议等专门会议不属主表、2001 年后未见综合性中央工作会议，并注明名称异说、与政治局/常委会议资料的边界及 30 条来源；首页会议资料弹窗已按统一格式收录。
- **标签修正**：`kindLabel` 对会议类型值做小写归一并补充 `politburo_meeting` 别名，未知类型统一回退为「其他会议」，确保「政治局会议」及政治局扩大会议卡片标签始终显示中文，不再回退为英文 kind 值。
- **测试**：新增 `frontend/src/utils/meetingReference.ts`（筛选、分组、日期与届次格式化纯函数）与 `frontend/tests/meeting-reference.test.mjs`，校验 260 场会议完整覆盖、13 个届次分组、各类型计数、同类会议日期不重叠、多日期条目拆分与筛选结果。
- **验证**：frontend `pnpm test` **72 passed**，`pnpm build` 成功，`scripts/check_docs.py` 通过。

## 开发者审查建议收口 — 2026-12-25（未发布）

- **校验门禁生效**：`scripts/validate_dataset.py`、`scripts/validate_central.py` 在有问题时返回非零退出码，`validate_all.py` 不再把带问题的数据误报为通过；`validate_schema.py` 新增性别编码与 `meta.counts` 一致性校验。
- **主数据写保护**：`scripts/build_seed.py` 改为显式 legacy 工具，移除缺失性别/民族的多数推断，输出隔离到 `scripts/_legacy_seed/` 并使用原子写入，不再覆盖 `backend/app/data/dataset.json` 与 `infra/initdb/02_seed.sql`；`scripts/build_central.py` 生成本地 SQL 也改为原子写入。
- **数据编码统一**：通过原子写入将 7 名历史人员的 `gender` 由「男/女」规范为 `M/F`（#706–#712），避免前端建档时只识别 `M/F` 导致字段丢失。
- **前端契约收口**：`CentralInstitutionDetail.vue` 页签改由后端 `sections[].available` 驱动，后端 `institution_envelope()` 的 `history.available` 遵守统一时态范围；`CentralTeamDetail`、`CentralInstitutionDetail`、`DirectoryView` 不再自行判断党内/军委级别，改读后端返回的 `rank_level` / `rank_label`，`utils/partyRoles.ts` 移除前端 `partyRankLevel`。
- **可访问性与清理**：新增 `useFocusTrap`，为使用说明、纠错与跨省对比弹层补充 `aria-modal`、初始焦点、Tab 焦点循环与关闭后焦点恢复，并修复纠错弹层的 Esc 处理；移除无引用的 `CentralSeatDrawer.vue` 与 `EntityPanel.vue`。
- **验证**：backend pytest **277 passed**，frontend `pnpm test` **68 passed**，`pnpm build` 成功，`validate_all.py` 0 问题，`check_docs.py` 通过；`check_term20.py docs/term20-current.json` 重采 82 项通过，变更前基线归档为 `docs/archive/baselines/term20-before-dev-review-fixes-2026-12-25.json`。

## 军委归口、身份时间轴与地区空缺表达 — 2026-12-25（未发布）

- **中央军委归口党中央**：`scripts/central_seed.py` 将 `other:military` 的 `parent_id` 设为 `party:central_committee`，重新执行 `build_central.py` 与 `import_central_officers.py`；`GET /central/org?team=party` 将中央军委计入党中央组织架构，侧栏分组显示为「军事机关」，中央委员会统一机构详情的下属机构也包含中央军委。中央军委不加入党中央对省级地方委员会的权责关系图，避免与省级地方委员会并列；`organization_graph` 节点补充中央系统 `team`，图谱侧栏与节点卡片标注「军事机关」，节点详情仍可直接跳转中央军委页面。
- **党内身份时间轴**：新增 `backend/app/temporal/identities.py`，只把政治局常委/委员与中央委员/候补委员（未来亦可含纪委委员）构建为跨届合并的 `identity_bands`；`dossier`、`career`、`officer_profile` 不再把上述身份当职务。中央书记处书记、中央纪委书记恢复为普通职务（仍进履历与 career 轨道）。前端新增 `utils/identityTimeline.ts` 与改版 `IdentityBands.vue`：中央党内身份折叠为**一条带年份刻度的连续横向分段色带**（如中央委员→政治局委员→政治局常委），只有同时持有地方党委身份时才另起一条，并保留依据展开。
- **地区空缺与代理核查**：省级快照 `teams[category]` 新增 `vacant`，有历史任职但当前无在任者标记为明确空缺，与未收录区分；`TeamSection`、`RegionDetail`、`MapStage`、`ChinaMap` 与席位/中央机构页面统一显示「空缺（当前无人担任）」，空缺卡片保留可点击的「历任」入口。新增 `backend/tests/test_acting_visibility.py`：核对 11 段代理任职标题与 `is_acting` 一致性、代理任期内逐日可见、API 边界日显示代理徽标；并验证 2026-10-29 江西省政府为明确空缺（叶建春 2026-09-23 辞职、陈永奇 2026-10-24 任省政府党组书记但 2026-11-11 才经省人大常委会决定代理省长），系统不提前把党组书记当代理省长。
- **来源以注释形式展示**：统一新增 `source-note` 注释样式与 `OrganizationCitation` 折叠注释；`DossierEvidence`（个人履历、身份色带、待核记录）、`CareerGantt`、`OfficerDrawer`（资料出处/事件来源）、`OrganizationGraph`、`OrganizationHistory`、`CommitteeEvolution`、`CentralInstitutionDetail`（任命/离任依据与机构性质依据）、`RosterEvidence` 与中央/地方 scope 说明中的来源标题、链接与核验信息改为小号低对比、默认折叠的注释，点击后再展开原文；质量中心与维护审核中的来源链接同步弱化为注释样式，避免在前端主界面喧宾夺主。
- **中央机构侧边栏收口**：全国人大/全国政协侧栏移除大块口径卡片、逐分组说明和逐行资料注，只保留与其他系统一致的分组标题、数量、届次与机构行；直属事业单位/所属事业单位/所属文化企业/纳入预算团体等非核心分类改为可折叠分类（默认折叠），并将国务院直属的中华全国供销合作总社并入直属事业单位分类。机构性质、口径与来源等详细说明保留在机构详情页，不再挤占侧栏。
- **时间轴精细步进**：底部时间轴新增「−1年 / −1月 / −1天 / +1天 / +1月 / +1年」按钮，按日、月、年精确步进或步退，自动暂停播放并在区间边界钳制；按钮设计为与时间轴一致的分段胶囊控件，年步进由组件内直接调用日期步进工具计算，修复热更新会话下年按钮无效的问题；新增 `utils/timeline.ts` 日期步进工具与边界测试。
- **岗位任职时长**：dossier 岗位行返回 `duration_days`；个人履历时间轴、任职甘特图与详情按“x年x个月”展示（`formatTenureDuration`）。
- **页面文案清理与操作引导**：全站移除装饰性英文眉题、重复免责声明、技术栈页脚与实现细节文本（启动页、地图、详情/席位抽屉、中央机构、名册、对比、委员演变、机构沿革、质量中心、纠错与帮助对话框）；首页、时间轴、履历、对比与空状态补充「点击省份 / 拖动选日期 / 切换履历视图」等可操作提示；帮助对话框改为“页面怎么用”；对比口径与来源信息保留为默认折叠注释；`TeamSection` 空缺/未收录标签由英文改为中文操作提示并同步组件测试。
- **测试与基线**：backend pytest **276 passed**，frontend `pnpm test` **68 passed**，`pnpm build` 成功，`validate_all.py` 0 问题，`check_docs.py`、`check_api_docs.py --strict` 通过；`check_term20.py docs/term20-current.json` 重采通过 82 项，变更前基线归档为 `docs/archive/baselines/term20-before-sidebar-cleanup-2026-12-25.json`。

## 下一阶段：历史时点对比、地理迁移与性能基线 — 2026-12-25（未发布）

- **term20 第 13 项 / UI-05（历史时点对比）**：新增 `GET /api/v1/temporal/diff?before=&after=`（`backend/app/services/temporal_diff.py`）与前端工具菜单「历史时点对比」（`TemporalDiff.vue`）。按稳定 ID 对齐并比较省级四套班子、中央委员/候补委员资格、机构/岗位与权责关系、任职起止变化；支持 `dataset_version` 校验、越界/同日 422；未核验记录单列待核，`notes` 明确当前为同一数据版本双时点差、公开日补录/订正拆分留后续。新增 `backend/tests/test_temporal_diff.py`。
- **term20 第 14 项（性能与自动化回归）**：新增 `scripts/perf_check.py`，采样 `/meta`、`/map/snapshot`、人物 career、委员演变、历史回放、机构图谱、`/quality/term20`、分页 `/quality`、`/temporal/diff`、中央委员会、名册等路径的冷/热耗时与响应体预算，并校验快照 ETag 304；接入 CI `data-and-backend` job，结果记录于 `docs/performance.md`。
- **UI-07 地理迁移轨迹**：新增 `utils/trajectory.ts` 与 `TrajectoryStrip.vue`，在官员档案“十八大以来任职”视图展示地区序列、跨省/回省次数与节点时间/岗位；新增前端 `trajectory.test.mjs`。
- **UI-09 变化节点探索引导**：`CommitteeEvolution` 的事件日期与详情新增“探索省级变化 ↗”，一键切回地图并开启基准日变化着色；地图 `ChangeLegend` 新增“查看中央委员演变 ↗”。
- **UI-10 移动端/性能/可用性复核**：新面板采用窄屏单列与 40px 以上触控目标；前端测试增至 61 项（新增轨迹纯函数与 `TrajectoryStrip` SSR 组件测试）；生产构建 `index` 约 119.7 KB / gzip 42.1 KB，`TemporalDiff` 独立按需 chunk 约 10 KB / gzip 3.9 KB；ECharts 已按组件引入并独立 chunk（进一步拆包收益有限）。真机 320/390px 与首次使用者测试保留人工安排。
- **质量中心服务端分页（前端工程评审 P1）**：`/api/v1/quality` 新增可选 `page`/`page_size` 与 `group`/`term`/`region`/`issue`/`search`/`source` 过滤，分页响应附带 `total`、`counts`、`issues`、`regions`、`missing`、`refs`；无分页参数时保持完整响应兼容。质量中心“全库审计”改为服务端分页请求。
- **体验评审 PR-6/PR-9**：默认地图指标由 `party_days` 改为 `party_count`（保留本机已保存偏好）；`DirectoryView` 概览卡改用“信源核验”口径。
- **阶段收尾决定**：当前批次正式收尾，priority 1 剩余 5 项作为已记录阻塞/口径例外，BIO-20 与 M3/M4 作为长期数据批次推进；下一阶段范围与完成记录写入 `docs/roadmap.md` §1.2/§1.3。
- **验证**：`scripts/validate_all.py` 0 问题、backend pytest 269 passed、frontend `pnpm test` 61 passed、`pnpm build` 成功、`scripts/check_docs.py` 通过、`scripts/check_api_docs.py --strict` 通过、`check_term20.py docs/term20-current.json` 82 项通过、`scripts/apply_term20_profiles.py` 通过、`scripts/perf_check.py` 通过。

## 质量中心 priority 1 首批核对 — 2026-12-25（未发布）

- **数据校正**：`scripts/central_seed.py` 新增 19 条官方/官方媒体信源（source 1820–1838），按公开任免决定校正中央机构负责人日期与角色；重新执行 `build_central.py` 与 `import_central_officers.py`。`positions` 372（新增中央和国家机关工委副书记席位）、`tenures` 1645（新增蔡奇 tenure 5601、费东斌 tenure 6372，原郭文奇 tenure 844 保留并改属副书记）、`sources` 952（`verified=920`）、`tenures.verified=true` 313。`government:data` 仍以 2023-10-25 揭牌为机构观察窗口起点，刘烈宏 2023-07-28 任命不提前回溯为在任。
- **审查依据**：以全国人大常委会公报 2026 年第 4、5 号代表资格审查报告（source 1837、1838）补 413、419、428、438、799 的独立审查依据，相关资格状态由 `review_pending` 转为 `under_investigation`；`quality/term20` 的 `review_source` 由 5 项降至 0。
- **质量结果**：priority 1 由 29 项降至 5 项，总计关闭 24 项（审查依据 5、任职交叠 15、早于机构窗口 4）；问题总数 2504 → 2443。剩余 5 项为军事航天部队/网络空间部队首任主官 4 段任命日期缺官方公开依据（tenure 1276、1277、1279、1280）及国家数据局刘烈宏挂牌前任命（tenure 1492），均在 `status.md` 与执行计划中记录待核原因。李云泽段（tenure 1077）因离任仅见媒体报道、无官方公开免职公告，保持 `verified=false` 并在质量清单保留起止依据待核。
- **基线**：本轮核对前基线归档为 `docs/archive/baselines/term20-before-priority1-2026-12-25.json`，重采 `docs/term20-current.json`（82 项通过）。
- **文档**：`status.md`、`roadmap.md`、`term20-execution-plan.md`、`archive/README.md` 同步数据基线、priority 1 剩余项与验证记录。
- **验证**：`scripts/validate_all.py` 0 问题、backend pytest 265 passed、`check_term20.py docs/term20-current.json` 82 项通过、`scripts/check_docs.py` 通过。
- **阶段收尾决定**：当前批次正式收尾；priority 1 剩余 5 项作为已记录阻塞/口径例外带入下一阶段，BIO-20 与 M3/M4 作为长期数据批次推进。下一阶段范围写入 `docs/roadmap.md` §1.2：term20 13–14（含 UI-05）、前端工程剩余项与 UI-07/09/10、持续数据核对。

## 前端重组件继续异步化 — 2026-12-25（未发布）

- `DetailPanel.vue` 将 `CentralTeamDetail`、`CentralInstitutionDetail` 改为 `defineAsyncComponent`；`App.vue` 将 `CompareOverlay` 改为异步组件并仅在 `map.compareOpen` 时挂载，打开对比时才加载对应代码。
- 构建产物进一步拆分：`index` chunk 从约 197 KB / gzip 62.6 KB 降至约 **118.4 KB / gzip 41.8 KB**；`CentralTeamDetail`、`CentralInstitutionDetail`、`CompareOverlay` 各自成为按需加载的独立 chunk；`docs/roadmap.md` 更新前端工程未闭环项的已改善范围。
- 请求与可读性收口：`getQuality` / `getTermQuality` 支持 `AbortSignal`，质量中心与二十届问题清单切换/卸载时取消旧请求；`SearchPalette` 对机构图谱按日期共享进行中的请求与结果，避免输入过程中重复拉取；`DirectoryView` 覆盖看板、表头与表格辅助文字由 8–10px 提升至 10–11px，并新增 md 以下卡片式移动布局与桌面表格首列粘性；`stores/directory.ts` 的加载状态避免旧请求覆盖新请求。
- 前端工程评审 A2 收口：`CompareOverlay` 团队列表改由 `/meta` 分类生成（`TeamKey` 类型收窄，过滤掉 `other`），`DirectoryView` 级别兜底改用条目自身 `rank_label`，移除硬编码标签与兜底字符串。
- 前端工程评审 I1/I2 收口：`CompareOverlay` 以日期 + 钉住省份生成请求键，跳过相同键的重复加载并忽略过期响应；`SearchPalette` 在机构检索观察日越界时提供一键切换到最近边界日。
- 前端工程评审 P1 收口：`GET /api/v1/quality` 新增可选 `page` / `page_size` 与 `group` / `term` / `region` / `issue` / `search` / `source` 过滤参数，分页响应附带 `total`、`counts`、`issues`、`regions`、`missing`、`refs`；无分页参数时保持完整响应兼容。质量中心“全库审计”改为服务端分页请求，保留请求取消。
- 体验评审 PR-6/PR-9 收口：默认地图指标由 `party_days` 改为 `party_count`（保留本机已保存偏好）；`DirectoryView` 概览卡改用“信源核验”口径。
- 验证：frontend `pnpm test` 58 passed、`pnpm build` 成功、backend pytest 266 passed、`scripts/validate_all.py` 0 问题、`scripts/check_docs.py` 通过、`check_term20.py docs/term20-current.json` 82 项通过、`apply_term20_profiles.py` 通过。

## 跨届时态统一迁移（M1b-2 + M1c）— 2026-12-25（未发布）

- **数据**：`scripts/build_central.py` 将 `central_seed.historical_committee_facts()` 的 `cc:18`/`cc:19` `committee_terms`（2 条）与 `committee_actions`（821 条：elect 752、promote 24、leave 45）并入 `term20_facts`；重新执行 `build_central.py` 与 `import_central_officers.py`，在 `dataset.json.temporal` 写入 `committee_terms`/`committee_actions`，并把 `SCOPE.coverage_start` 调整为 `2012-11-15`、`party:central_committee` 生命周期起点对齐 `TERM_COVERAGE_START`。未改动人员、岗位、任职等既有数据；`central` 与 `dataset` 变更仅限 `temporal`。
- **服务**：`app/temporal/model.py` 支持三届届次组合校验并校验初选人数守恒；`committees.py`/`publication.py`/`query.py`/`roster.py`/`services/dossier.py` 支持 `cc:18`/`cc:19`/`cc:20` 查询与公开日过滤；`api/temporal.py` 将委员会/名册/人物的时态窗口扩展到 `2012-11-15` 至 `2026-12-24`，`/temporal/committee` 与 `/temporal/committee/evolution` 按 `term_id` 校验届期内日期；`quality_term20` 仍只审 `cc:20`，避免把历史届次混入当前质量清单；`scripts/replay_term20.py` 支持跨届查询与按届次校验。
- **兼容**：旧 `/central/*` 历史日期继续使用 legacy 兼容投影；二十届 `/central/*` 继续读取统一时态；`legacy_memberships` 重放保持向后兼容。
- **测试**：新增 `backend/tests/test_cross_term_committees.py`（5 项：运行时届次/动作、三届人数守恒、跨届人员/演变、公开日截止、HTTP 窗口）；更新受影响的单届窗口断言。`validate_all.py` 0 问题、backend pytest **265 passed**、frontend test 58 passed、frontend build 成功。
- **基线**：`check_term20.py docs/term20-current.json` 82 项通过；本轮仅 `temporal` 摘要变化，迁移前基线归档为 `docs/archive/baselines/term20-before-m1bc-2026-12-25.json`。
- **文档**：`status.md`、`term18-19-execution-plan.md`、`roadmap.md`、`term20-execution-plan.md`、`architecture.md`、`api.md`、`glossary.md` 同步三届运行时状态与 `/temporal` / 旧 `/central` 兼容边界。

## 下一迭代启动：文档缺口与前端性能收口 — 2026-12-25（未发布）

- 在 `docs/roadmap.md` 增加「下一迭代执行顺序（2026-12-25 制定）」：明确 BIO-20 剩余 7 份、十八/十九届 M1b-2 + M1c 联合迁移、质量中心 priority 1、前端性能收口、term20 13–15 与未来功能的顺序、验收标准和排期约束。
- 在 `docs/term20-execution-plan.md` 增加「第 13–15 项执行设计（待实施）」：补充历史时点对比、性能/自动化回归、官方信源补充的输入、复现与验收口径。
- 在 `docs/term18-19-execution-plan.md` 增加「M1b-2 + M1c 联合迁移清单」：记录数据侧/服务侧改造范围、硬编码 `cc:20` 的服务文件、测试回归门槛与整体回退要求。
- 在 `docs/term20-profiles.md` 增加当前缺独立简历的 7 份身份核实优先清单（王凯（解放军）、丁兴农、孙向东、孙金明、吴俊宝、张凤中、周建国）及阻塞原因。
- 前端小步优化：`App.vue` 将 `DirectoryView`、`DetailDrawer` 改为异步加载，启动页技术栈文案由 `POSTGRESQL / POSTGIS` 更正为 `JSON 数据`；`stores/central.ts` 将 `committeeCache` / `partyRoleCache` 设为最多 200 条并淘汰最早条目。
- 验证：`scripts/check_docs.py` 通过、`scripts/validate_all.py` 0 问题、backend pytest 260 passed、frontend test 58 passed、frontend build 成功、`check_term20.py docs/term20-current.json` 82 项通过、`apply_term20_profiles.py` 通过。

## 参考资料目录合并与中文命名 — 2026-12-25（未发布）

- 将根目录 `references/` 合并进 `docs/reference/`，移除根目录重复目录；说明与专题参考统一由 `docs/README.md` 索引。
- `docs/reference/` 下专题文档统一改为中文文件名：人大、政协组织建制，国务院任职/机构/党组专题，2015 年军队改革，十八/十九届名册信源，地方党委书记兼任核查，二十届五中全会后中管干部审查调查，以及党代会与中央全会资料。
- 新增 `docs/reference/党代会与中央全会/` 子目录，集中放置八大至十一届七中全会资料、十二大至十八大前资料、十八大至二十届五中全会资料，以及 `资料底稿与来源归档/`（会议底稿、生成脚本、归档清单、原始网页与网页文本）。
- 更新 `docs/README.md`、`docs/archive/README.md`、`docs/api.md`、`README.md`、`scripts/check_docs.py`、`scripts/validate_central.py` 与各专题文档内的相对链接；为迁入专题补齐专题参考状态头。

## 党代会与中央全会资料汇编（十八大至二十届五中全会）— 2026-12-25（未发布）

- 新增专题参考 [十八大至二十届五中全会会议资料汇编_2012-2026.md](docs/reference/党代会与中央全会/十八大至二十届五中全会会议资料汇编_2012-2026.md)：按 1982—2012 资料汇编的结构，整理十八大、十九大、二十大及十八届至二十届共 19 次中央全会（合计 22 场）的会期、地点、主题、文件、人事动作与出处。
- 逐场列出中央领导机构选举、递补、增选、开除党籍、撤销党内职务等公报明示动作；特别标注二十届四中全会增补张升民为中央军委副主席、二十届五中全会增选张升民为中央政治局委员及李云泽为撤销党内职务而非开除党籍等差异。
- 在 `docs/README.md` 的专题参考索引增加入口；新增文档已通过 `scripts/check_docs.py` 链接与横幅检查。
- 规范 `docs/reference/党代会与中央全会/资料底稿与来源归档/` 命名：`说明.md`、`会议底稿_1982_2012.py`、`生成资料汇编_1982_2012.py`、`归档网页资料.py`、`归档清单.json`、`原始网页/`、`网页文本/`；抓取文件统一为「来源编号_篇名.html」与「来源编号_篇名.txt」，并同步更新脚本、清单与说明文档。

## 文档可读性与上线入口完善 — 2026-12-25（未发布）

- 在 `AGENTS.md` 增加「任务路由」矩阵（改数据/中央/后端/前端/文档/上线 → 必读、可改、禁止与必跑校验），并在必跑校验中加入 `scripts/check_docs.py`、`check_term20.py`、`apply_term20_profiles.py` 与前端测试。
- 新增 `docs/deployment.md` 与 `docs/launch-checklist.md`：明确推荐 JSON 运行时 + 静态前端 + 可选 Redis 的部署边界、环境变量、启动、数据发布、备份回滚、监控故障与阻断上线项；明确 PostgreSQL/Docker Compose 当前不等价为生产方案。
- 新增 `docs/glossary.md` 与 `docs/adr/`（4 篇 ADR：JSON 主运行时、统一时态范围、归档快照不可改写、文档分层与生成物边界）。
- 在 `docs/README.md` 增加「文件性质与编辑权限」表、上线/运维与 ADR 入口，并明确 `term20-profile-audit.md` 为生成物（默认不在人工阅读路径）。
- 为 `README.md` 增加项目是什么/能看什么/数据性质/阅读入口摘要，并更新目录结构与版本计划链接；为 `docs/status.md`、`roadmap.md`、`architecture.md`、`api.md`、`database.md`、`performance.md`、`term20-maintenance.md` 增加统一摘要块。
- 新增 `scripts/check_docs.py`：检查全仓 Markdown 断链、活动文档状态头、归档/参考横幅、ADR 头部与关键路径；接入 `.github/workflows/ci.yml` 的 `docs` job。
- 新增 `scripts/check_api_docs.py`：对照 `docs/api.md` 端点表与 FastAPI 实际路由（默认仅报告差异，`--strict` 失败退出），当前检查通过（38 个应用路由 / 41 条文档路由）。
- `scripts/audit_term20_profiles.py` 的生成头统一为「禁止手改」，并重跑生成 `docs/term20-profile-audit.md`。

## 文档漂移修复与基线同步 — 2026-12-25（未发布）

- 建立文档中心 [docs/README.md](docs/README.md)、当前事实唯一来源 [docs/status.md](docs/status.md)、统一路线图 [docs/roadmap.md](docs/roadmap.md) 与归档索引 [docs/archive/README.md](docs/archive/README.md)。
- 重构文档目录：22 份历史评审/验收记录移入 `docs/archive/`，5 份基线快照移入 `docs/archive/baselines/`，7 份专题参考移入 `docs/reference/`；归档与参考文档加历史/参考横幅并修复相对链接。
- 同步 `README.md`、`AGENTS.md`、`docs/api.md`、`docs/architecture.md`、`docs/performance.md`、`docs/database.md`、`docs/data-governance.md`、`docs/data-write-rules.md`、`docs/unified-data-model.md`、`docs/term20-*.md`、`docs/term18-19-execution-plan.md`、`docs/frontend-exploration-plan.md`、`docs/product-feature-plans.md` 中的状态头、链接与当前实现说明。
- 合并原 `docs/data-collection-rules.md` 入 `docs/data-governance.md`；旧 `docs/roadmap.md` 的 6 周 MVP 段归档为 `docs/archive/roadmap-mvp.md`；旧计划中未完成项抽取到统一路线图。
- 按当前实现修正技术文档：API 实际双错误结构、缓存头与 key、17 个时间轴事件、上海代码 `310000`、`/directory` 为 Python/JSON 计算、`SqlRepository` 与统一时态不兼容、`temporal-model.sql` 仅为历史设计夹具、`term20-maintenance.md` 字段表补齐 `start_basis`/`change_id`；`performance.md` 补齐前端 ETag 缓存 48 条上限与后端缓存 TTL 细节；`database.md` 修正 DDL 清单、精度枚举、`is_plural` 唯一约束与校验 SQL。
- 修正专题参考与归档注记：`国务院组织结构与下属机构分类.md` 分类合计与 78 个实际节点对齐并更新 10 个已到任正职；`2015年军队改革机构撤销重组与新建.md` 补列军事航天部队/网络空间部队并记录 `organization_changes` 缺口；`十八届十九届中央委员会名册信源.md` 更新为复核后的 278/98、286/90；归档 `data-audit`、`data-coverage`、`timeline-audit`、`handover-audit` 增补历史注记。
- 按脚本实测统一 BIO-20 进度为 369/7（委员 204/205、候补 165/171）；`docs/term20-profiles.md`、`docs/frontend-exploration-plan.md` 与 `docs/term20-profile-audit.md` 对齐，旧 363/13、362/376 保留为历史快照。
- 更新当前数据基线：officers 1150、positions 371、tenures 1643、identities 161、events 42（状态事件；时间轴里程碑 17 个）、sources 933、organizations 472（其中中央机构节点 348 个）、temporal.resume_entries 1081。
- 更新测试基线：validate_all 0 问题、backend pytest 260 passed、frontend tests 58 passed、frontend build 通过、`check_term20.py docs/term20-current.json` 82 项通过。
- 归档旧快照基线为 `docs/archive/baselines/term20-pre-baseline-sync-2026-12-25.json`，重新采集 `docs/term20-current.json`；与旧基线的 14 个变化键均来自数据增补及其派生视图更新。
- 历史评审、验收记录与旧版本日志中的数字保留为当时快照，未改写；其相对链接已指向新归档/参考路径。

## 功能正确性修复 — 2026-12-24（未发布）

- 依据[功能性正确性评审](docs/archive/functional-correctness-review.md)更正六个已核实的存量出生年，新增六份官方简历和一份可访问的院士简介；为其余无字段依据的出生年加待核标记，不再作为确定值输出。
- 以显式显示别名修复国务院办公厅、中央网信办的负责人在任投影；重新计算缺口为 19 个，不再把映射遗漏当缺口。
- 未提供依据的委员离任不再断言“已故”：统一显示“待核验/状态待核”，并保留其原始离任原因供审计。海关总署讣告确认俞建华于 2024-12-10 逝世后，为其委员离任及海关总署署长任期补入来源 #1673 与定位，相关页面统一显示已故、结束日期 2024-12-10。
- 名册“最后职务”改按结束日期选择；补齐名册的 5 个可见来源计数、时间轴联动、全量筛选导出、搜索总数与异体字候选、机构数单位、全量履历覆盖提示。
- 修复 `plenum_date`、失效来源链接、机构核验标签，以及 API 文档中把 `officer_id=64` 写成李强的错误示例。
- 当前内置数据：officers 1133、positions 359、tenures 1573、sources 857、organizations 399、resume_entries 1081。
- 修复验收与逐项状态见[功能正确性修复记录](docs/archive/functional-correctness-fixes-2026-12-24.md)。

## v1.1.0-dev — 2026-12-22（未发布）

### 2015 年军改机构变动

- 机构时态覆盖窗口下界扩展到 `2015-11-24`（中央军委改革工作会议），委员会/名册仍为二十届。
- 新增原四总部、原七大军区、第二炮兵、战略支援部队等 13 个机构，保留稳定 ID 与撤销生命周期。
- 录入 37 条 `organization_changes`（撤销 13、设立 24）、16 条 `successions`、39 条 `organization_relations`（领导）。
- 登记 4 份官方信源（1663–1666）并给原文 locator。
- 前端「机构关系图谱」「机构沿革与岗位历任」可下探 2015–2016 观察日。
- 详见 [docs/2015年军队改革机构撤销重组与新建.md](docs/reference/2015年军队改革机构撤销重组与新建.md)。

### 统一时态模型

- 二十届中央委员会迁入统一时态数据结构。
- 支持选任、递补、增选、补选、离任、审查、暂停和恢复履职的时点查询。
- 新增公开日过滤、数据版本回放、字段级证据和修订记录。
- 新增机构存续、岗位版本、机构关系、机构沿革和继承关系查询。
- 新增人物履历模型，支持教育、培训、工作、借调、临时代理和个人职级等并行经历。

### 数据质量与维护

- 新增数据质量中心，按人员、履历、任职、机构、关系、委员和来源分类展示问题。
- 新增二十届本机维护后台，支持草稿、审核、发布、回滚和构建漂移检查。
- 新增官方来源核验、证据引用、反证、撤回和争议绑定处理。

### 前端

- 新增质量中心入口与问题清单。
- 新增变更图例、名册证据和人物履历增强展示。
- 完善机构旧接口与时态接口的一致性检查。

### 数据

```text
officers：959
positions：357
tenures：1565
identities：161
events：25
sources：184
organizations：384
```

### 验证

```text
backend tests: 81 passed
frontend tests: 10 passed
schema_errors: 0
dataset problems: 0
central problems: 0
frontend build: successful
```

> 当前为开发中版本，尚未提交发布。已发布版本仍为 v1.0.1。

---

## v1.0.1 — 2026-11-16

### CI 修复

- GitHub Actions 后端测试补充 `PYTHONPATH=.`。
- 修复 Linux runner 上 `pytest` 无法导入 `app` 的问题。
- 数据校验和业务代码不变。

### README 重写

- 按当前中央机构、地方人事、统一接口和测试基线重写。
- README 只保留一张不含人员姓名的地图总览图。
- 新增脱敏图片 `docs/assets/overview-map.png`。

---

## v1.0.0 — 2026-11-16

### 状态

**中央机构模块第一版封版。**

本版本以二十届中央委员会为核心，完成中央机构信息抽屉、中央委员会名单、时间敏感统计，以及政治局常委会、政治局、中央书记处的统一展示。

---

## 一、中央委员会页面

- 中央委员会构成按时间点计算：
  - 中央委员：初始、离任、递补、现任、审查中、可出席；
  - 中央候补委员：初始、离任、被递补、现任、审查中、可出席。
- 名单支持三级筛选：
  - 一级：全部 / 中央委员 / 中央候补委员；
  - 二级：初始 / 在任 / 已离任 / 审查中；
  - 三级：被开除 / 被撤职 / 辞职 / 逝世。
- 名单支持按姓名、出生年、籍贯、身份、递补、状态排序。
- 表头冻结，滚动条可见。
- 名单姓名可进入官员档案。
- 名单支持浮窗阅览。
- 浮窗采用左侧筛选、右侧阅读区布局。

### 固定口径

```text
中央委员：
初始 − 离任 + 递补 = 现任
现任 − 审查中 = 可出席

中央候补委员：
初始 − 离任 − 被递补 = 现任
现任 − 审查中 = 可出席
```

截至 2026-10-29：

```text
中央委员：205 − 38 + 24 = 191；191 − 7 = 184
中央候补委员：171 − 15 − 24 = 132；132 − 5 = 127
```

---

## 二、机构信息抽屉

- “中央机构”详情改为独立“机构信息”右侧抽屉。
- 抽屉从右侧滑入，地图同步变暗、模糊。
- 支持点击遮罩、关闭按钮、Esc 关闭。
- 机构信息包含：
  - 概况；
  - 领导班子；
  - 中央委员会名单；
  - 下属机构。
- 下级机构在同一个抽屉内切换，并提供返回上级入口。

---

## 三、党中央机构分组

党中央机构按以下层级展示：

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

中央委员会卡片显示“权力机关”，不再显示“正国级”字样。

---

## 四、政治局、政治局常委会、书记处

- 三个机构统一使用机构信息抽屉。
- 显示一中全会选举结果，而不是当前实际在任人员。
- 当前实际在任人员在“领导班子”中展示。
- 机构卡片右侧显示当前人数：

```text
中央政治局常务委员会  7 人
中央政治局            22 人
中央书记处            7 人
```

- 一中全会选举名单中，被除名成员使用中划线、暗色文字，并显示“已开除”。
- 新增选成员进入名单，显示“新增选”，并保留其其他职务。
- 名单下方显示：

```text
二十届四中全会除名  何卫东
二十届五中全会除名  张又侠  马兴瑞
二十届五中全会增选  张升民
```

---

## 五、数据修正

- 中央政治局机构级别改为副国级。
- 中央政治局：
  - 一中全会选出 24 人；
  - 何卫东于 2025-10-23 四中全会确认开除；
  - 张又侠、马兴瑞于 2026-10-29 五中全会确认开除；
  - 张升民于 2026-10-29 五中全会增选；
  - 当前在任 22 人。
- 中央政治局常委会、中央书记处均无被开除成员。
- 被开除人员的政治局、军委身份状态同步更新。
- 新增选成员的政治局、军委身份同步更新。

---

## 六、接口

- 新增统一机构详情接口：

```text
GET /api/v1/institutions/{entity_type}/{institution_id}?date=YYYY-MM-DD
```

- 当前已接入 `central`。
- `province`、`prefecture`、`county`、`subordinate` 路径已保留，地方适配器尚未接入。
- 机构响应包含：
  - `schema_version`
  - `entity_type`
  - `sections`
  - `composition`
  - `elected_members`
  - `roster_members`
  - `membership_changes`

旧中央机构接口继续保留。

---

## 七、数据规模

```text
officers：955
positions：357
tenures：1528
identities：161
organizations：260
```

---

## 八、验证基线

```text
backend tests: 44 passed
schema_errors: 0
dataset problems: 0
central problems: 0
frontend build: successful
```

---

## 九、已知问题与未完成项

- 部分中央机构卡片没有正职数据，已不再显示“正职空缺”或“正职信息待补录”，后续统一补录。
- 部分人员缺少性别、民族、入党时间，当前显示“—”。
- 地方机构适配器尚未接入。
- 机构沿革 Tab 尚未实现。
- 十八届、十九届中央委员会尚未套用本版本的完整口径。
- 部分长尾人物资料仍需逐条核验来源。

---

## 十、后续版本

下一阶段计划见：

- [下一阶段开发计划](docs/archive/next-development-plan.md)
- [开发路线图](docs/roadmap.md)
