# 文档中心

本目录的文档按“当前事实 / 专题参考 / 历史归档”三层维护。开始阅读或修改前，请先看 [项目当前状态](status.md) 与 [当前路线图](roadmap.md)。

## 1. 先看哪几份

| 目的 | 文档 |
| --- | --- |
| 当前基线、覆盖率、质量、测试结果 | [status.md](status.md) |
| 当前优先级与统一待办 | [roadmap.md](roadmap.md) |
| 项目总览与快速开始 | [README.md](../README.md) |
| 部署、运维与发布 | [deployment.md](deployment.md)、[launch-checklist.md](launch-checklist.md) |
| 版本记录 | [CHANGELOG.md](../CHANGELOG.md) |
| 数据写入硬规则（摘要） | [AGENTS.md](../AGENTS.md) |
| 数据写入硬规则（完整） | [data-write-rules.md](data-write-rules.md) |
| 术语与关键决策 | [glossary.md](glossary.md)、[adr/README.md](adr/README.md) |
| Agent 任务路由 | [AGENTS.md](../AGENTS.md) 的「任务路由」 |

## 2. 阅读路径

- **第一次了解项目**：[根 README](../README.md) → [status.md](status.md) → [architecture.md](architecture.md) → [api.md](api.md) → [roadmap.md](roadmap.md)。
- **部署与上线**：[deployment.md](deployment.md) → [launch-checklist.md](launch-checklist.md) → [status.md](status.md)；术语见 [glossary.md](glossary.md)。
- **参与数据维护或补录**：[data-write-rules.md](data-write-rules.md) → [data-governance.md](data-governance.md) → [unified-data-model.md](unified-data-model.md) → [term20-maintenance.md](term20-maintenance.md) → [term20-profiles.md](term20-profiles.md)。
- **前后端开发**：[architecture.md](architecture.md) → [api.md](api.md) → [institution-detail-contract.md](institution-detail-contract.md) → [performance.md](performance.md)。
- **数据/功能验收**：[status.md](status.md) → [term20-execution-plan.md](term20-execution-plan.md) → [term18-19-execution-plan.md](term18-19-execution-plan.md) → [frontend-exploration-plan.md](frontend-exploration-plan.md) → [term20-profile-audit.md](term20-profile-audit.md)。
- **Agent 执行任务**：[AGENTS.md](../AGENTS.md) 的「任务路由」→ 对应必读文档 → 必跑校验。
- **追溯历史判断或旧数据**：先看 [archive/README.md](archive/README.md) 找到对应文档与旧路径；归档内容只作当时证据。

## 3. 活动文档

| 文档 | 审阅日期 | 作用 |
| --- | --- | --- |
| [status.md](status.md) | 2026-12-26 | **唯一当前事实来源**：基线、覆盖、质量、进度、验证与限制 |
| [roadmap.md](roadmap.md) | 2026-12-26 | 当前路线图与统一待办 |
| [deployment.md](deployment.md) | 2026-12-25 | 推荐部署拓扑、环境变量、启动、数据更新、回滚与安全边界 |
| [launch-checklist.md](launch-checklist.md) | 2026-12-25 | 上线前/上线后检查清单（含阻断项） |
| [glossary.md](glossary.md) | 2026-12-25 | 数据、时间、核验与机构术语解释 |
| [architecture.md](architecture.md) | 2026-12-26 | 当前系统架构、数据流、前端状态与部署限制 |
| [api.md](api.md) | 2026-12-25 | API 契约与全部当前路由 |
| [database.md](database.md) | 2026-12-25 | JSON 主数据与旧 SQL 原型/建表脚本的关系 |
| [performance.md](performance.md) | 2026-12-25 | 性能目标、缓存层级与当前实现边界 |
| [data-write-rules.md](data-write-rules.md) | 2026-12-25 | 数据写入与架构硬规则 v1.0 |
| [data-governance.md](data-governance.md) | 2026-12-25 | 来源分级、复核、版本、合规与纠错 |
| [unified-data-model.md](unified-data-model.md) | 2026-12-25 | 统一时态数据模型设计与落地状态 |
| [institution-detail-contract.md](institution-detail-contract.md) | 2026-12-25 | 机构详情统一契约与适配器状态 |
| [term20-execution-plan.md](term20-execution-plan.md) | 2026-12-25 | 二十届 16 项执行清单与历史验收记录 |
| [term18-19-execution-plan.md](term18-19-execution-plan.md) | 2026-12-25 | 十八/十九/二十届全量资料与简历计划 |
| [term20-profiles.md](term20-profiles.md) | 2026-12-25 | BIO-20 协调文档、批次记录与复现方式 |
| [term20-profile-audit.md](term20-profile-audit.md) | 2026-12-25 | BIO-20 逐人核查表（脚本生成，不手改） |
| [term20-maintenance.md](term20-maintenance.md) | 2026-12-25 | 二十届补充事实的本机维护流程 |
| [frontend-exploration-plan.md](frontend-exploration-plan.md) | 2026-12-25 | 前端体验改版实施计划与 UI 状态 |
| [product-feature-plans.md](product-feature-plans.md) | 2026-12-25 | 四项未来功能设计草案（地理迁移轨迹已基础实现，其余待实施） |

随活动文档保留的数据/基线/生成物：

- [term20-current.json](term20-current.json)：CI 使用的当前时态检查基线，勿随意覆盖。
- [term20-profile-audit.md](term20-profile-audit.md)：由 `scripts/audit_term20_profiles.py` 生成的 BIO-20 逐人核查表（约 100 KB），默认不在人工阅读路径中，**禁止手改**。
- [temporal-model.sql](temporal-model.sql)：统一时态模型的**历史 SQLite 设计夹具**（非生产、非当前契约），仅由设计测试在空内存库中运行，未接入运行时。

## 3.1 文件性质与编辑权限

| 路径 | 性质 | 是否可手改 | 产生/更新方式 | 校验 |
| --- | --- | --- | --- | --- |
| `backend/app/data/dataset.json` | 唯一运行时主数据 | 受控修改（脚本/原子替换） | 种子、导入、维护流程 | `scripts/validate_all.py` |
| `backend/app/data/central.json` | 构建产物 | **禁止手改** | `scripts/build_central.py` | `scripts/validate_central.py` |
| `backend/app/data/vocabulary.json` | 统一词汇表配置 | 受控修改 | 人工维护，需评审 | `validate_all.py`、前后端测试 |
| `docs/term20-current.json` | CI 时态检查基线 | 不随意覆盖 | 采集后审阅 | `scripts/check_term20.py` |
| `docs/term20-profile-audit.md` | 生成报告 | **禁止手改** | `scripts/audit_term20_profiles.py` | 重跑脚本后比对 |
| `docs/archive/baselines/*.json` | 历史基线快照 | 只读 | 归档 | 归档索引 |
| `docs/temporal-model.sql` | 历史设计夹具 | 不用于生产 | 设计测试输入 | `backend/tests/test_temporal_model_design.py` |
| `docs/reference/党代会与中央全会/中共十二大至十八大前会议资料汇编_1982-2012.md` | 脚本生成的专题汇编 | **禁止手改** | `资料底稿与来源归档/生成资料汇编_1982_2012.py` | `--check` |
| `docs/reference/党代会与中央全会/资料底稿与来源归档/归档清单.json` | 抓取归档清单 | 由脚本更新 | `资料底稿与来源归档/归档网页资料.py` | 清单与 `原始网页/`、`网页文本/` 对应 |
| `docs/archive/**` | 历史快照 | 原则只读 | 归档 | `scripts/check_docs.py` |
| `frontend/public/data/party-meetings.json` | 会议资料只读数据（260 场、7 种类型） | **禁止手改** | `scripts/build_party_meetings.py` 从 `docs/reference/党代会与中央全会/` 生成 | 生成脚本内置计数/日期/类型校验 |

## 3.2 关键决策（ADR）

- [ADR 索引](adr/README.md)：记录不可逆或易反复争论的决定（JSON 运行时、统一时态范围、归档不改写、文档分层与生成物边界）。

## 4. 专题参考

`reference/` 保存相对稳定的历史组织、会议与人事专题资料，仍可作为事实参考，但不承担“当前状态”入口。原根目录 `references/` 的研究资料与来源归档已合并到本目录，不再单独保留同名目录：

| 文档 | 主题 |
| --- | --- |
| [第十四届全国人大组织建制.md](reference/第十四届全国人大组织建制.md) | 十四届全国人大组织与专门委员会 |
| [第十四届全国政协组织建制.md](reference/第十四届全国政协组织建制.md) | 十四届全国政协组织 |
| [国务院任职核验记录.md](reference/国务院任职核验记录.md) | 国务院组成人员任命记录 |
| [国务院部门党政正职分设核对.md](reference/国务院部门党政正职分设核对.md) | 国务院部门党组书记 |
| [国务院组织结构与下属机构分类.md](reference/国务院组织结构与下属机构分类.md) | 国务院机构结构 |
| [2015年军队改革机构撤销重组与新建.md](reference/2015年军队改革机构撤销重组与新建.md) | 2015 年军队改革机构调整 |
| [十八届十九届中央委员会名册信源.md](reference/十八届十九届中央委员会名册信源.md) | 历史名册来源登记 |
| [十八大以来地方党委书记兼任情况核查_2012-2026.md](reference/十八大以来地方党委书记兼任情况核查_2012-2026.md) | 地方党委书记由其他干部兼任核查 |
| [二十届五中全会后中管干部审查调查报道_2026-10-30至2026-12-24.md](reference/二十届五中全会后中管干部审查调查报道_2026-10-30至2026-12-24.md) | 二十届五中全会后中管干部审查调查报道 |
| [十八大至二十届五中全会会议资料汇编_2012-2026.md](reference/党代会与中央全会/十八大至二十届五中全会会议资料汇编_2012-2026.md) | 十八大至二十届五中全会党代会与中央全会资料 |
| [中共八大以后全国代表会议资料.md](reference/党代会与中央全会/中共八大以后全国代表会议资料.md) | 中共八大以后党的全国代表会议（1985 年）单列资料（含结构化 JSON，首页 1 场） |
| [中共八大以来重要政治局会议与政治局扩大会议资料.md](reference/党代会与中央全会/中共八大以来重要政治局会议与政治局扩大会议资料.md) | 中共八大以来重要政治局会议与政治局扩大会议（54 条，首页按日期拆分 56 场） |
| [中共八大以来重要政治局常委会议与常委扩大会议资料.md](reference/党代会与中央全会/中共八大以来重要政治局常委会议与常委扩大会议资料.md) | 中共八大以来重要政治局常委会议、常委扩大会议（64 条，首页拆分 67 场），附文革特殊时期中央文革碰头会、小组会（6 场） |
| [中共八大以来重要中央工作会议资料.md](reference/党代会与中央全会/中共八大以来重要中央工作会议资料.md) | 中共八大以来重要中央工作会议（1958—2001，29 条） |
| [中共八大至十一届七中全会会议资料.md](reference/党代会与中央全会/中共八大至十一届七中全会会议资料.md) | 八大至十一届七中全会会议资料 |
| [中共八大至十一届七中全会会议总表.csv](reference/党代会与中央全会/中共八大至十一届七中全会会议总表.csv) | 八大至十一届七中全会会议总表 |
| [中共十二大至十八大前会议资料汇编_1982-2012.md](reference/党代会与中央全会/中共十二大至十八大前会议资料汇编_1982-2012.md) | 十二大至十八大前会议资料（脚本生成） |
| [资料底稿与来源归档/说明.md](reference/党代会与中央全会/资料底稿与来源归档/说明.md) | 会议资料底稿、生成脚本与网页归档说明 |

首页「会议资料」弹窗的只读数据由上述全国代表大会/中央全会、全国代表会议及三份专题参考经 `scripts/build_party_meetings.py` 汇总生成，共 260 场、7 种会议类型；这些参考资料仍各自独立维护，不进入主数据、后端 API 或主时间轴。

## 5. 归档

`archive/` 保存历史评审、阶段验收、旧基线和已被合并/替代的文档。归档文档顶部带历史快照横幅，不代表当前状态：

- [归档索引与旧路径映射](archive/README.md)
- [归档日期基线 JSON](archive/baselines)

## 6. 维护约定

1. **当前事实只写在 `status.md`**：活动文档需要的易变数字，引用 `status.md` 或实时 API，不再复制一份。
2. **状态头**：活动文档顶部注明 `状态`、`审阅日期`；状态分为「活动」「参考」「归档」。
3. **历史不改写**：评审与验收文档原样归档，保留当时数字；需要抽取仍未闭环的事项时，写入 `roadmap.md` 并在归档索引注明“已抽取”。
4. **链接**：文档间使用相对路径；移动或改名前先查 `archive/README.md` 的路径映射，并运行 `python scripts/check_docs.py`（检查断链、状态头、归档/参考横幅与关键路径）。
5. **数据规则**：修改数据、ID 或时态结构前先读 [AGENTS.md](../AGENTS.md) 与 [data-write-rules.md](data-write-rules.md)。数据变更同步刷新 [status.md](status.md)、`CHANGELOG.md`，必要时更新 `term20-current.json`。可手改范围见上文「文件性质与编辑权限」。
6. **生成物不手改**：[term20-profile-audit.md](term20-profile-audit.md)、`central.json` 由脚本生成；需要更新时改脚本或数据源后重跑。
7. **验证**：文档更新后运行 `python scripts/check_docs.py`；修改 API 路由/文档后另可运行 `python scripts/check_api_docs.py`（默认仅报告差异，`--strict` 才返回失败）；数据或代码变更后按 `AGENTS.md` 执行完整校验；上线前按 [launch-checklist.md](launch-checklist.md) 执行。
