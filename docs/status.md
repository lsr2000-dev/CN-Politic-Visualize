# 项目当前状态

> **状态**：活动（唯一当前事实来源）  
> **审阅日期**：2026-12-26  
> **采集口径**：默认 JSON 运行时，`backend/app/data/dataset.json`（数据集 `2026.10`，`status=demo`）  
> **一句话**：记录当前数据量、覆盖、质量缺口、任务进度与最近验证结果。  
> **适用场景**：发布前核对基线、判断缺口优先级、避免在活动文档中重复维护易变数字。  
> **不适用/边界**：本文是某次采集的当前快照，不是历史归档；历史数字见 [archive/README.md](archive/README.md)，实时值以运行中的 API 为准。  
> **相关文档**：[roadmap.md](roadmap.md)、[launch-checklist.md](launch-checklist.md)、[deployment.md](deployment.md)、[glossary.md](glossary.md)。

本文集中记录当前基线、覆盖率、质量缺口、任务进度、验证结果与已知限制。其他文档中的易变数字统一引用本文件或实时 API，不再各自维护一份“当前值”。历史文档中的旧数字保留为当时快照，见 [归档索引](archive/README.md)。

## 1. 如何刷新

```bash
python scripts/validate_all.py
python scripts/check_term20.py docs/term20-current.json
python scripts/apply_term20_profiles.py
cd backend && python -m pytest -q
cd ../frontend && pnpm test && pnpm build
```

启动后端后可直接读取 `/api/v1/meta`、`/api/v1/coverage`、`/api/v1/quality`、`/api/v1/quality/term20`、`/api/v1/central/overview` 与 `/api/v1/health`。本文件中的数字均来自上述命令与接口。

## 2. 数据基线

**数据集元信息**

| 项 | 当前值 |
| --- | --- |
| dataset id | `2026.10` |
| status | `demo` |
| coverage | `2012-11-08` 至 `2026-12-24` |
| plenum_date | `2026-10-29` |
| 时间轴里程碑（`/events`） | 17 |
| 状态事件（`events` 集合） | 42（审查中 28、开除党籍 13、逝世 1；无退休事件） |

**顶层集合**

| 集合 | 数量 |
| --- | ---: |
| `regions` | 32 |
| `officers` | 1150 |
| `positions` | 372（新增中央和国家机关工委副书记席位） |
| `tenures` | 1645（新增蔡奇、费东斌两段公开任命） |
| `identities` | 161 |
| `sources` | 952（`confidence=verified` 920、`provisional` 32） |
| `organizations` | 472（`verification_status=verified` 89、`provisional` 383） |
| `position_equivalences` | 1 |
| `events` | 42 |
| `central_unlinked_roster` | 11 |

**中央机构（`central.json`，构建产物）**

| 项 | 数量 |
| --- | ---: |
| 中央机构节点 | 348（`validate_central.py`：实际 323 + 隐藏 25） |
| `team=party` | 50 |
| `team=congress` | 29 |
| `team=president` | 2 |
| `team=government` | 84 |
| `team=cppcc` | 73 |
| `team=other` | 110 |

**统一时态（`dataset.json.temporal`）**

| 项 | 当前值 |
| --- | ---: |
| 二十届窗口 | `2022-10-23` 至 `2026-12-24` |
| 统一时态名册窗口 | `2012-11-15` 至 `2026-12-24`（`cc:18` / `cc:19` / `cc:20`） |
| 机构观察窗口起点 | `2015-11-24` |
| `organization_lives` | 447 |
| `navigation` | 338（含中央军委归口中央委员会的目录边） |
| `position_versions` | 371 |
| `organization_changes` | 37 |
| `organization_relations` | 230 |
| `successions` | 16 |
| `resume_entries` | 1081 |
| `mandates` | 376（均已绑定 `officer_id`，无 `term_id` 字段） |
| `documents` | 8 |
| `position_view_aliases` | 2 |
| `committee_terms` | 2（`cc:18`、`cc:19`；`cc:20` 为默认届次） |
| `committee_actions` | 821（`cc:18`/`cc:19` 的 elect 752、promote 24、leave 45） |

**数据质量字段状态**

| 项 | 当前值 |
| --- | ---: |
| `tenures.verified=true` | 313 / 1645（其余 1332 为 false；含 `verified=false` 的李云泽离任待核段） |
| `officers.birth_year_verified=true` | 292 / 1150（false 858） |
| `officers.bio` 非空 | 394 |
| `officers.profile_evidence` 非空 | 393 |
| `officers.is_deceased=true` | 1 |
| 岗位含 `organization_id` | 248 / 372（其余 124 仅地区） |

## 3. 覆盖率与质量

**`GET /api/v1/coverage`（as_of `2026-12-24`）**

| 指标 | 当前值 |
| --- | --- |
| 省级四套班子完整 | 31 / 31 |
| 正职席位已填充 | 124 / 124 |
| 已核验任职 | 313 / 1645（19.03%） |
| 名册快照 | 0 |

检查点：

| 日期 | 省份完整 | 正职覆盖 |
| --- | --- | --- |
| 2012-11-08 | 31 / 31 | 1.0 |
| 2017-10-25 | 31 / 31 | 1.0 |
| 2022-10-23 | 28 / 31 | 0.9032 |
| 2026-12-24 | 31 / 31 | 1.0 |

**`GET /api/v1/quality`**：全库行数 4134。

**`GET /api/v1/quality/term20`（as_of `2026-12-24`）**

| 指标 | 当前值 |
| --- | ---: |
| 问题总数 | 2443 |
| 优先核查（priority 1） | 5 |
| priority 2 | 1374 |
| priority 3 | 1064 |
| 已检查权责关系 | 230 |

分类计数：

| 分类 | 数量 |
| --- | ---: |
| 人员 `people` | 370 |
| 履历 `resume` | 576 |
| 任职 `tenures` | 816 |
| 机构 `organizations` | 358 |
| 关系 `relations` | 0 |
| 委员 `committee` | 0 |
| 来源 `sources` | 193 |
| 时间 `time` | 130 |
| 跨入口一致性 `consistency` | 0 |

已执行的检查：个人在任 462、机构在任 323、中央席位 323、地区地图 31、委员在册 1。

priority 1 的 5 项构成：

- 4 项 `before_organization` 军事兵种主官任职（tenure 1276 郝卫中、1277 陈辉、1279 张明华、1280 韩晓东）：军事航天部队、网络空间部队首任主官缺少可核的官方任命日期，保留待核；不以成立报道或同名履历推断起任日。
- 1 项 `before_organization`（tenure 1492 刘烈宏）：2023-07-28 国务院任命已由官方任免通知核实，但早于国家数据局 2023-10-25 揭牌；按“不提前回溯在任”保留为观察窗口外待核。

首批已核对并关闭 24 项：5 项 `review_source` 已补 2026 年全国人大常委会公报代表资格审查报告（source 1837、1838），审查状态由 `review_pending` 转为 `under_investigation`；15 项 tenure overlap 均按公开任免决定校正交接日期，并保留原 `tenure_id`；4 项 `before_organization` 校正为官方任命日（tenure 1077 李云泽、1281 毕毅、1282 李伟、1395 吴汉圣）。

**`GET /api/v1/central/overview?date=2026-12-24`**

| 指标 | 当前值 |
| --- | ---: |
| 必填席位 | 236 |
| 已填充 | 203 |
| 缺失 | 33 |
| 覆盖率 | 0.8602 |

## 4. BIO-20 进度

口径：按二十届初选资格 376 个位置逐条统计，递补不重复计数，离任保留。由 [BIO-20 逐人核查表](term20-profile-audit.md)（`python scripts/audit_term20_profiles.py` 生成）与 `temporal.mandates` 核对。

| 初选资格 | 位置数 | 有简历摘记且附本轮出处 | 缺独立简历 |
| --- | ---: | ---: | ---: |
| 中央委员 | 205 | 204 | 1 |
| 中央候补委员 | 171 | 165 | 6 |
| 合计 | 376 | 369 | 7 |
| 未绑定人员 | 0 | — | — |

说明：359/369 的差异来自“有出处摘记”是否要求 `profile_evidence`；当前生成脚本按字段引用统计为 369。摘记可能只是片段性履历，不等于完整职业经历。全库口径下 `officers.bio` 非空 394 人（分母为 1150），与 376 位置口径不同。

## 5. 任务进度

| 计划 | 当前状态 | 入口 |
| --- | --- | --- |
| 二十届 16 项执行计划 | 01–12 已按试点范围验收；13–14 已实现（双时点差异 + 性能基线）；15 首批已核（priority 1 29→5）；16 跨届统一时态迁移（M1b-2 + M1c）已验收，M3–M5 待推进 | [term20-execution-plan.md](term20-execution-plan.md) |
| 十八、十九、二十届全量资料与简历 | M1a、M2 多批、M1b-1 与关联复核已验收；**M1b-2 + M1c 联合迁移已验收**（`/temporal` 支持 `cc:18`/`cc:19`/`cc:20`；旧 `/central` 历史日期保留 legacy 兼容路径）；M3–M5 待推进 | [term18-19-execution-plan.md](term18-19-execution-plan.md) |
| BIO-20 | 进行中，369 / 376 有摘记，7 份缺独立简历 | [term20-profiles.md](term20-profiles.md) |
| 前端改版 | UI-01/02/03/04/05/06/07/08/09 已实现（UI-04 仅两期变化着色）；UI-10 完成代码层响应式/性能基线复核，真机与首次使用者测试待人工安排 | [frontend-exploration-plan.md](frontend-exploration-plan.md) |
| 未来功能（迁移轨迹、事件对照、人物对比、共事网络） | 个人地理迁移轨迹已以 UI-07 基础版落地；其余事件对照、人物对比、共事网络仍未实施 | [product-feature-plans.md](product-feature-plans.md) |
| 质量中心 priority 1 | 首批已核 24 / 29（审查依据 5、任职交叠 15、早于机构窗口 4），剩余 5 项待官方资料 | `/api/v1/quality/term20`、[term20-execution-plan.md](term20-execution-plan.md) |
| 个人履历与机构图谱体验优化 | 中央军委归口党中央并在侧栏显示为“军事机关”（不进入党中央权责图谱与省级地方委员会并列）；党内身份折叠为一条带年份刻度的连续分段色带（兼容地方党委/纪委委员，书记处书记与纪委书记仍为职务）；地区四套班子及中央机构明确显示“空缺（当前无人担任）”并提供历任入口；代理任职已做全时段可见性核查；个人履历岗位时长按“x年x个月”展示；全站来源统一改为低对比、默认折叠的注释样式；全国人大/政协侧栏去除冗余口径文字，直属事业类分类默认折叠；时间轴新增日/月/年步进与步退按钮；全站文案清理移除装饰性英文眉题、重复免责声明与实现细节文本，首页、时间轴、履历、空状态、对比与帮助对话框补充操作引导，技术口径保留为折叠注释 | [roadmap.md](roadmap.md) §1.4、[CHANGELOG.md](../CHANGELOG.md) |
| 开发者审查建议收口 | 校验脚本问题返回非零退出码，schema 校验增加性别与 `meta.counts` 一致性；legacy `build_seed.py` 隔离输出、移除推断并改为原子写，`build_central.py` SQL 原子写；7 名人员性别编码统一为 `M/F`；中央机构详情页签读取 `sections[].available`，党内/军委级别解析移入后端，前端移除 `partyRankLevel`；使用说明、纠错与跨省对比弹层补齐 `aria-modal` 与焦点陷阱；移除无引用组件 `CentralSeatDrawer`、`EntityPanel` | [CHANGELOG.md](../CHANGELOG.md)、[institution-detail-contract.md](institution-detail-contract.md) |
| 会议资料独立查看 | 新增 `scripts/build_party_meetings.py` 与只读 `frontend/public/data/party-meetings.json`，覆盖 1956—2026 年 260 场会议（14 次全国代表大会、87 次中央全会、1 次全国代表会议、56 场政治局会议、67 场政治局常委会议、6 场文革碰头会、29 场中央工作会议）；首页「会议资料」按钮打开独立弹窗，支持届次/7 类会议筛选、统一中文类型标签与搜索；不接入主数据、主时间轴或 API | [CHANGELOG.md](../CHANGELOG.md) |
| 统一待办与优先级 | 汇总各评审未闭环项；当前优先级与完成记录见 roadmap §1 | [roadmap.md](roadmap.md) |

阶段收尾口径（2026-12-25 确认）：当前批次正式收尾；priority 1 剩余 5 项、BIO-20 剩余 7 份与 M3/M4 作为已记录阻塞或长期数据批次持续跟进。后续已完成 term20 13–14（含 UI-05）、UI-07/09 与跨届统一时态迁移；当前继续推进 M3–M5 资料/简历、UI-10 真机与 5 位首次使用者验证、浏览器 E2E 与地方机构适配器。

## 6. 验证结果

截至 2026-12-26：

| 检查 | 结果 |
| --- | --- |
| `scripts/validate_all.py` | 0 问题（schema / dataset / central） |
| `backend pytest -q` | 277 passed |
| `frontend pnpm test` | 72 passed |
| `frontend pnpm build` | 成功 |
| `scripts/perf_check.py` | 通过（含代表性只读路径预算与 ETag 304） |
| `check_term20.py docs/term20-current.json` | 82 项通过 |
| `apply_term20_profiles.py` | `BIO-20 profile references checked` |
| `scripts/build_party_meetings.py` | 通过（260 场会议、13 个届次、7 种会议类型） |
| `scripts/check_docs.py` | 通过（70 个 Markdown 文件，断链/状态头/横幅/关键路径 0 问题） |
| `scripts/check_api_docs.py --strict` | 通过（39 应用路由 / 42 文档路由） |
| `/api/v1/health` | `status=ok`，`repository.backend=json`，`cache.layer=memory` |

## 7. 已知限制

1. **JSON 是当前默认且验证过的运行时**：`POLVIS_DATA_MODE=json` 直接读取 `dataset.json`。`SqlRepository` 与 `infra/initdb/01_schema.sql` 仍是旧省级表结构，不覆盖统一时态、中央机构、质量中心、维护与关系能力；`docker-compose.yml` 的 PostgreSQL 路径不能视为与 JSON 路径等价。
2. **缓存**：默认 Memory LRU（60s、最多 512 项），可选 Redis（`POLVIS_REDIS_URL`）；Redis 异常会自动降级。默认无 Redis。
3. **维护写入仅限本机**：维护服务只在非 `prod`、JSON 模式、使用默认数据路径时启用，且默认禁用写入；需显式设置 `POLVIS_MAINTENANCE_TOKEN`。详见 [term20-maintenance.md](term20-maintenance.md)。
4. **时态范围**：机构观察窗口自 `2015-11-24` 起；统一时态名册已覆盖 `cc:18`/`cc:19`/`cc:20`（`committee_terms` 2、`committee_actions` 821）；旧 `/central` 历史日期仍走 legacy 兼容投影；个人任职/事件与机构覆盖窗口仍按现有范围，M3–M5 资料与简历待补。
5. **数据完整性**：大量任职为未核验状态；`events` 无退休类型，退休筛选尚缺数据侧支持；部分人员字段缺失时页面显示「—」，不做推测填充；priority 1 仍有 5 项待官方任命日期或窗口口径确认（见 §3）。
6. **前端与接口**：地方机构适配器（province/prefecture/county/subordinate）尚未接入；质量中心全库审计已支持服务端分页，二十届问题清单仍整包返回（约 2.4k 条，已补请求取消）；部分评审建议仍未闭环，见 [roadmap.md](roadmap.md)。

## 8. 最近变更

最近一次验证基线同步见 [CHANGELOG.md](../CHANGELOG.md) 的「文档基线同步 — 2026-12-26（未发布）」「会议资料独立查看 — 2026-12-25（未发布）」「开发者审查建议收口 — 2026-12-25（未发布）」「军委归口、身份时间轴与地区空缺表达 — 2026-12-25（未发布）」「下一阶段：历史时点对比、地理迁移与性能基线 — 2026-12-25（未发布）」「质量中心 priority 1 首批核对 — 2026-12-25（未发布）」与「跨届时态统一迁移（M1b-2 + M1c）— 2026-12-25（未发布）」。本轮变更前基线已归档为 [archive/baselines/term20-before-dev-review-fixes-2026-12-25.json](archive/baselines/term20-before-dev-review-fixes-2026-12-25.json)，侧栏收口前基线见 [archive/baselines/term20-before-sidebar-cleanup-2026-12-25.json](archive/baselines/term20-before-sidebar-cleanup-2026-12-25.json)，军委归口前基线见 [archive/baselines/term20-before-cmc-parent-2026-12-25.json](archive/baselines/term20-before-cmc-parent-2026-12-25.json)，身份色带首轮前基线见 [archive/baselines/term20-before-identity-ui-2026-12-25.json](archive/baselines/term20-before-identity-ui-2026-12-25.json)，priority 1 核对前基线见 [archive/baselines/term20-before-priority1-2026-12-25.json](archive/baselines/term20-before-priority1-2026-12-25.json)，跨届时态迁移前基线见 [archive/baselines/term20-before-m1bc-2026-12-25.json](archive/baselines/term20-before-m1bc-2026-12-25.json)，当前检查基线为 [term20-current.json](term20-current.json)。
