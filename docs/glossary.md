# 术语表

> **状态**：活动（术语参考）  
> **审阅日期**：2026-12-25  
> **一句话**：统一解释数据模型、时间、核验、机构与界面中的常用术语。  
> **适用场景**：新人阅读文档、评审口径、Agent 修改数据/API 前确认概念。  
> **不适用/边界**：本文只做解释，不替代机器可读标准；届次、身份、级别、状态的标签与映射以 [vocabulary.json](../backend/app/data/vocabulary.json) 和 `GET /api/v1/meta/vocabulary` 为准，不在文档另造一套中文映射。  
> **相关文档**：[data-write-rules.md](data-write-rules.md)、[unified-data-model.md](unified-data-model.md)、[term20-maintenance.md](term20-maintenance.md)、[api.md](api.md)。

## 1. 标识与岗位

| 术语 | 含义 |
| --- | --- |
| `officer.id` | 人员唯一、稳定 ID；同名不同人不得合并。 |
| `officer.slug` | 人员稳定 URL 标识，唯一。 |
| `position_uid` | 岗位全局唯一、稳定的发布标识（省级形如 `110000:party_secretary`，中央形如 `central:...:seat:...`）；发布后不可改。 |
| `seat_key` / `code` | 岗位的机器标识或席位键，用于构造/定位岗位，不单独承担全局身份。 |
| `seat_id` | 完整岗位的稳定标识（中央机构席位）；不等同于 `seat_type`。 |
| `seat_type` | 席位类型（如 principal/commander/minister 等），不能作为身份键。 |
| `position_equivalences` | 岗位等价关系表，用于表达一个机构两块牌子、合署/更名等对应关系。 |
| `tenure` | 一条任职事实：一人一岗一段连续任职；`start_date`/`end_date` 均含当日。 |
| `tenure_id` | 任职记录主键。 |
| `is_acting` | 代理任职（代省长/代理书记/主持工作等），独立记录，不污染正式任职。 |
| `is_concurrent` | 兼任标记（如书记兼人大主任），保留但不参与席位排他约束。 |
| `is_plural` | 多成员岗位标记（常委/副职等），用于排除“同一席位唯一”约束。 |
| `is_singular` | 岗位侧“是否单一席位”标记；与任职侧 `is_plural` 是不同字段。 |

## 2. 时间与查询

| 术语 | 含义 |
| --- | --- |
| `as_of` / `date` | 观察日；查询该时刻仍在任（含代理与兼任按接口语义）的记录。 |
| `coverage_start` / `coverage_end` | 数据覆盖起止日期；超出范围时按 API 约定返回最后已知状态并标记或返回 422（见 [api.md](api.md)）。 |
| `start_precision` / `end_precision` | 日期精度；目标枚举为 `day` / `month` / `year` / `snapshot`，当前 JSON 主要使用 `day`/`month`。 |
| `snapshot` 精度 | 仅据现任名单补齐、起始日待考；不反推历史。 |
| `plenum_date` | 最近一次相关全会闭幕日（元信息字段）。 |
| 闭幕日 | 时间轴节点统一使用的会议结束日；不得使用开幕日。 |
| `term` / `term_label` | 届次编号与显示标签；具体映射来自词汇表，不由页面自拼。 |

## 3. 核验与来源

| 术语 | 含义 |
| --- | --- |
| `verified` | 布尔核验状态；`verified=true` 必须由官方/官方媒体且 `confidence=verified` 的 HTTPS 来源支撑（见 `scripts/validate_dataset.py`）。 |
| `confidence` | 来源置信度：`verified` / `provisional`。 |
| `source_type` | 来源类型：`official`、`official_media`、`curated`、`media`、`unverified`。 |
| `provisional` | 暂定/待复核状态；不得当作已核验结论。 |
| `unverified` | 未核验来源；不进入正式统计。 |
| `profile_evidence` | 人员字段级证据引用列表（字段 → 来源与定位）。 |
| `evidence` / `locator` | 统一时态事实的证据记录与原文定位（如段落、页码、名单位置）。 |
| `source_url` 失效 | 来源不可访问时补新来源/备注；`archive_url` 为目标字段，当前尚未落地。 |

## 4. 机构与时态

| 术语 | 含义 |
| --- | --- |
| `organization` | 机构/组织节点；`organization.id` 稳定，改名不换 ID。 |
| `organization_life` | 机构存续区间等生命周期记录（`temporal.organization_lives`）。 |
| `organization_change` | 机构建立（`establish`）、撤销（`abolish`）等变动事件。 |
| `succession` | 机构职能承继/拆分/转移关系（前身 → 后继）。 |
| `organization_relation` | 机构间权责/领导/管理关系（`temporal.organization_relations`）。 |
| `mandate` | 统一时态的委员资格事实（选任、递补、增选、离任、审查等动作的容器）。 |
| `committee_term` / `committee_action` | 委员会届次与成员变动动作集合；当前运行时已写入 `cc:18`/`cc:19` 的 `committee_terms`（2 条）与 `committee_actions`（821 条），`cc:20` 由默认届次合成（见 [status.md](status.md)）。 |
| `resume_entry` | 统一时态的履历条目（工作/教育/借调等）；与 `tenures` 相互关联但不等同。 |
| `position_version` / `position_view_aliases` | 岗位版本与展示别名（统一时态辅助集合）。 |

## 5. 状态与界面口径

| 术语 | 含义 |
| --- | --- |
| 在任 | 观察日在任职区间内的记录。 |
| 主持工作 | 正职空缺期间由副职主持工作的标注；不得伪造成正职，也不得自动填充真实空档。 |
| 空缺（当前无人担任） | 已收录该席位/班子的历史任职，但观察日无在任者；页面与「暂未收录」区分。 |
| 席位空档 | 同一席位两段任职之间超过 30 天无记录，页面显示「空缺 N 天」；可能是真实空缺或数据缺失，不自动补人。 |
| 尚未到任 | 机构详情在历史时点保留未来任职记录时的显示标记（虚线/低透明度），不代表当前在任。 |
| 可出席 | 现任委员会成员减去审查中人员后的估算人数，不等于实际到会人数。 |
| 审查中 / 处分 / 离任 | 委员会资格的动作或状态；与任职区间不是同一概念，后续事件不自动作为任期结束原因。 |
| `status=demo` | 数据集状态：演示/研究数据，不是权威档案。 |

## 6. 运行时与文档

| 术语 | 含义 |
| --- | --- |
| JSON 运行时 | 默认且已验证的运行时：后端读取 `backend/app/data/dataset.json`，Memory LRU + 可选 Redis。 |
| SQL/PostgreSQL 路径 | 旧省级表结构与目标设计，当前未对齐统一时态/中央/质量能力，不作为生产等价路径。 |
| 归档（archive） | 历史评审/验收/基线的只读快照，不代表当前状态。 |
| 专题参考（reference） | 相对稳定的组织/会议/人事专题资料，不作为当前状态入口。 |
| 生成物 | 由脚本生成、禁止手改的文件：`central.json`、`term20-profile-audit.md` 等。 |
