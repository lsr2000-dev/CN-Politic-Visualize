# 数据写入与架构规则 v1.0

> **状态**：活动（规则基线）  
> **审阅日期**：2026-12-25。当前基线数字见 [status.md](status.md)，文档入口见 [README.md](README.md)。

> **2026-12-22 开发说明**：本文件仍是人物、机构、岗位、任职、身份与来源的基础写入规则。
> 二十届时态试点、简历条目、字段级证据、维护后台和回滚流程见
> [统一数据模型](unified-data-model.md)、[二十届执行计划](term20-execution-plan.md)和
> [二十届维护说明](term20-maintenance.md)。历史数据写入不得绕过这些规则。

本规则是项目的数据写入、导入、迁移和发布基线。  
`AGENTS.md` 是摘要，本文件是完整说明。

## 1. 单一主数据

唯一运行时主数据：

```text
backend/app/data/dataset.json
```

必须包含：

```text
officers
organizations
positions
tenures
identities
sources
position_equivalences
regions
```

`central.json` 是构建产物，不是手工维护文件。

## 2. 数据所有权

| 数据 | 来源 |
|---|---|
| 人员 | dataset.json |
| 省级机构/岗位/任职 | dataset.json |
| 中央机构结构 | scripts/central_seed.py → central.json → dataset.json |
| 中央岗位/任职 | scripts/central_seed.py → central.json → import → dataset.json |
| 党内身份 | dataset.json identities |
| 信源 | dataset.json sources |

禁止直接编辑 `central.json`。

## 3. 标准构建顺序

```bash
python scripts/build_central.py
python scripts/import_central_officers.py
python scripts/validate_dataset.py
python scripts/validate_central.py
cd backend && pytest -q
cd ../frontend && pnpm build
```

顺序不可颠倒。

- 只改省级数据：允许直接改 dataset，但必须跑校验和测试。
- 改中央机构：必须改 `central_seed.py`，然后 build + import。
- import 会重建中央岗位、任期、身份，并覆盖手改内容。

## 4. 标识符

### 人员

- `officers.id` 全局唯一、永不复用。
- `officers.slug` 全局唯一、稳定。
- 姓名不是身份键；禁止按姓名合并人员。

### 岗位

- `positions.position_uid` 全局唯一。
- 省级格式：`{region_code}:{seat_key}`。
- 中央格式：`central:{institution_id}:seat:{hash}`。
- 发布后不可修改、不可复用。

### 中央席位

- `seat_id` 表示完整岗位。
- 部长、党组书记、党委书记必须是不同 seat。
- 禁止用 `seat_type` 作为岗位唯一键。

### 机构

- `organization.id` 稳定。
- 改名不换 ID。
- 撤并保留 ID，设置 `valid_to`、`status`；继承/拆分关系写入 `temporal.successions`（机构对象当前没有 `successor_id` 字段）。

## 5. 时间与任期

- 日期统一 `YYYY-MM-DD`。
- `end_date` 包含当日。
- 禁止 `start_date > end_date`。
- 同一人同一岗位禁止重叠。
- 允许连续任期；展示层可合并。
- 空缺不得伪造人员。
- 代理、兼任、多人岗位必须标记：

```text
is_acting
is_concurrent
is_plural
```

### 时间节点

- 党代会、全国人大会议、中央全会等时间轴节点，统一使用**闭幕日**。
- 当前时间轴不加入党代会节点；保留中央全会节点，并加入各届全国人大第一次会议节点。
- 全国人大节点使用 `type: "npc"`；中央全会使用 `type: "plenum"`，前端必须用不同样式区分。
- 不再加入七中全会节点。
- 禁止使用开幕日作为 `TIMELINE_EVENTS` 的 `date`。
- 新节点必须记录完整会期，并在描述中写明“闭幕”。
- 中央领导机构换届必须在大会一中全会闭幕日之后；二十届领导机构任期自 `2022-10-23` 起算。
- 中央机构届次按系统编号，映射与锚点统一取自统一词汇表的 `central_term_series` / `central_team_terms`：中共中央、中央军委为十八/十九/二十届（一中全会闭幕日 `2012-11-15`、`2017-10-25`、`2022-10-23`）；全国人大、国务院、国家主席系统为本系统十二/十三/十四届（全国人大一次会议闭幕日 `2013-03-17`、`2018-03-20`、`2023-03-13`）；全国政协为本系统十二/十三/十四届（`2013-03-11`、`2018-03-16`、`2023-03-12`）。页面与服务不得另写一套中文届次映射。
- 中央机构详情在任一历史时点必须保留尚未到任的任职记录，但标记 `尚未到任`，并使用虚线/低透明度 UI 与在任记录区分；在任时长截至当前时间节点。
- 任职起止日期必须显示数据中的明确日期，不得因时间轴切换而改成“至今”或未来日期；只有缺失结束日期时才显示“至今”。
- 党代会节点当前不加入时间轴；若未来规则调整允许加入，也只能使用闭幕日（例如二十大 2022-10-16 开幕、10-22 闭幕，节点只能取 `2022-10-22`），不得使用开幕日。

## 6. 新增人员

流程：

1. 按姓名、出生年、籍贯查重；
2. 确认不是已有人员；
3. 分配新 `id` 和唯一 `slug`；
4. 写 officers；
5. 再写任职。

必填：

```text
id, slug, name, birth_year, native_place
```

出生年份必须在 `1920–2000`，籍贯必须是非空中文地名。

禁止：

- 用空 ID 占位；
- 修改已有人员 ID；
- 删除仍有关联任职的人员；
- 同名自动合并。

## 7. 新增岗位

当前 JSON `positions` 实际字段：

```text
id, title, position_uid, category, rank, rank_level, team_group
is_singular, is_leader, seat_key/code
region_code（省级）或 organization_id（中央/机构）
full_title, org_name（可选）
```

必填约束（以 `scripts/validate_schema.py` 为准）：

- `id`、`title`、`position_uid` 必填，`position_uid` 唯一；
- `region_code` 与 `organization_id` 至少一项存在；
- `code` 与 `seat_key` 至少一项存在；
- 岗位改名不换 `position_uid`；标题变化通过显示标题/别名/`position_equivalences` 处理。

以下为设计/规划字段，**当前 JSON 未落地**（其中 `valid_from`、`valid_to`、`parent_position_id` 仅存在于旧 SQL DDL），不得当作现有必填字段：

```text
position_kind: leadership_singleton / leadership_collective / functional / committee_membership / honorary
is_principal
valid_from
valid_to
display_order
parent_position_id
```

- `is_plural` 属于任职 `tenures` 的多成员标记，不在 `positions` 上；SQL 的岗位侧字段是 `is_singular`。
- 一个完整岗位一个 UID。
- 一个机构两块牌子只建一个机构，用别名或 `position_equivalences` 表达。

## 8. 新增任职

任职必须包含：

```text
officer_id
position_id
start_date
end_date
source_id
```

禁止：

- 用姓名代替 officer_id；
- 用 seat_key 代替 position_id；
- 无 source_id 写入；
- 同一人同一岗位重叠；
- 无来源标 verified。

## 9. 党内身份

身份单独写入 `identities`：

```text
person_id
term
term_label
role
label
start_date
end_date
source
```

规则：

- 按届次区分；
- 同一届同一角色不能重复；
- 身份变化关闭旧身份、新增新身份；
- 不得用岗位名称代替身份；
- 政治局常委、委员、书记处书记分别记录。

## 10. 机构

当前 JSON 机构记录分两类，均以 `id`、`name`、`team`、`institution_type`、`verification_status` 为基本字段：

- 中央/机构节点常用：`parent_id`、`group_type`、`short_name`、`aliases`、`institution_rank`、`level`、`sort_order`、`status`、`valid_from`、`valid_to`、`source_id`/`source_ids`；
- 省级组织节点常用：`scope`、`region_code`、`party_organization` 等；当前省级节点可缺 `valid_from`、`valid_to`、`status`。

以下为尚未落地的设计字段，不得当作现有必填字段：

```text
category
rank
successor_id
```

规则：

- 改名不换 ID；
- 撤并保留 ID 并设置生命周期/状态；继承或拆分的职能写入 `temporal.successions`，关系写入 `temporal.organization_relations`；
- 未成立前不得有任职；
- 一个机构两块牌子只建一个机构，用别名表达；
- 合署办公明确主机构和别名；
- 禁止重复建节点。

## 11. 信源

当前 `sources.source_type` 取值为 `official`、`official_media`、`curated`、`media`、`unverified`；`sources.confidence` 取值为 `verified`、`provisional`。对应规则档位：

| 档位 | source_type | 规则 |
| --- | --- | --- |
| A | `official` | 官方来源；可作任职依据与最终确认 |
| B | `official_media` | 官方媒体；可作依据，建议与 A 交叉核对 |
| C | `media` / `curated` | 商业媒体、转载或演示整理；只作线索，默认 `provisional`；`curated` 目前仅用于演示数据集基础来源 |
| D | `unverified` | 未核验；不进入正式统计 |

规则：

- `verified=true` 必须同时满足：`source_type` 为 `official` 或 `official_media`、`confidence=verified`、URL 为 `https://`（由 `validate_dataset.py` 强制）；
- Wikipedia 只作线索，不作为 `source_type`，不得支撑 `verified=true`，必须回溯官方/官方媒体原始来源；
- `sources.archive_url` 尚未落地，链接失效时先补新来源或记录说明；
- 修改任期保留旧源。

禁止编造任职、日期、出生年、籍贯。

## 12. 热更新

写入必须原子替换：

```text
临时文件 → fsync → os.replace
```

API 行为：

```text
mtime 变化
→ dataset_version 更新
→ 重新加载
→ 缓存键变化
→ 旧缓存失效
```

响应头：

```text
X-Data-Version
Cache-Control: no-cache, max-age=0, must-revalidate
ETag / If-None-Match
```

验收接口：

```text
官员详情
中央机构详情
履历
名册
搜索
```

都要立即返回新数据。

## 13. 校验

每次写入必须通过：

```text
officer id 唯一
slug 唯一
position_uid 唯一
tenure 外键存在
source_id 存在
start <= end
同人同岗位无重叠
机构父子存在
机构生命周期合法
中央负责人有 officer_id / position_uid
岗位等价 UID 存在
```

脚本：

```bash
python scripts/validate_all.py
```

它依次执行：

```text
validate_schema.py
validate_dataset.py
validate_central.py
```

CI 配置：

```text
.github/workflows/ci.yml
```

## 14. 前端

禁止：

- 按标题去重；
- 按姓名匹配；
- 前端拼接岗位名；
- 前端判断政治局层级；
- 前端本地缓存覆盖 API。

只使用：

```text
officer_id
position_uid
seat_id
tenure_id
```

## 15. 禁止事项

```text
直接编辑 central.json
修改已发布 position_uid
修改 officer.id
按姓名合并人员
按标题删除岗位
删除仍有关联任职的岗位
新增无 source_id 的任职
新增 start > end 的任期
用 seat_type 代替岗位 ID
import 后手改中央岗位
绕过校验直接改数据
```

## 16. 提交检查表

- [ ] 未直接编辑 central.json
- [ ] 新人员有唯一 id/slug
- [ ] 新岗位有唯一 position_uid
- [ ] 新任职有 officer_id/position_id/source_id
- [ ] 任期合法且不重叠
- [ ] 机构生命周期合法
- [ ] 未按姓名/标题合并
- [ ] 中央数据已 build + import
- [ ] validate_dataset.py 通过
- [ ] validate_central.py 通过
- [ ] 后端测试通过
- [ ] 前端构建通过
- [ ] 热更新验证通过

## 17. 当前基线

当前数量、覆盖率、质量与测试结果统一维护在 [status.md](status.md)，本文不再复制易变数字。写入完成后至少确认：

```text
validate_all.py：0 个结构问题
任期无重叠、position_uid 无缺失/重复
backend pytest 与 frontend test/build 全部通过
check_term20.py docs/term20-current.json 通过
```

规则变更必须更新本文件与 `AGENTS.md`，并经过测试与评审。
