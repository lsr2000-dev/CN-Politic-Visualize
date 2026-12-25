# 功能正确性修复记录（2026-12-24）

> **状态**：归档（历史快照）  
> **归档日期**：2026-12-25  
> **注意**：本文保留当时的记录与数字，不代表当前状态。当前事实请看 [../status.md](../status.md)；文档中心见 [../README.md](../README.md)；归档索引见 [README.md](../README.md)。

> 对应评审：[functional-correctness-review.md](functional-correctness-review.md)（修复前快照）。  
> 验证截点：2026-12-24 21:24（Asia/Shanghai）。仍为未发布工作树，未提交；修复前的备份不属于交付。  
> 数据摘要：`dataset.json` SHA-256 `D500886C67DB2526EDA99CEFB51F7190383CA72F71A7841E7B60E426EC4D3C6B`，`central.json` `1AB6D44E04B766E786DC11353FD9101342BBDA9349085C0118C46E6F799634C1`。

## 1. 逐项关闭情况

| 编号 | 状态 | 本次改动与当前证据 |
| --- | --- | --- |
| FC-01 出生年错误/未核验被当事实 | **已修复** | 以 6 份官方简历更正温家宝 #516、张克俭 #581、张毅 #207、王侠 #618、周波 #255、程凯 #472 的出生年月；新增来源 #1667–1672 和字段级证据。全部 1133 人归一化为：278 人有“来源为官方/官方媒体且字段确含 `birth_year`”的证据；855 人 `birth_year_verified=false`，接口返回 `birth_year:null`，页面显示“出生年待核”，不再显示错误年龄。质量中心将“有值但无字段依据”列入“出生年待核验”（855 人）。 |
| FC-02 机构漏正职/假缺口 | **已修复** | 在 `temporal.position_view_aliases` 及顶层持久保存显式显示别名：`government:state_office` 复用任期 #941（吴政隆），`other:cyber_office` 复用 #826（庄荣文）。这只是同一任期的第二展示入口，不新增岗位/任期、不重复计人。`/central/institutions/government:state_office` 有 leader；时态机构、沿革、关系图谱 `assignments` 均含同一 `tenure_id`。总览由 `missing=21` 改为 `19`。 |
| FC-03 未核实死亡当作确定 | **已修复（后获官方讣告补证）** | 先加入“不凭无证据动作断言已故”的通用规则：无证据离任只能显示 `review_pending`，原始原因保留为 `claimed_status`。用户随后提供[海关总署讣告](https://www.customs.gov.cn/customs/2024-12/11/article_2025121223354549622.html)（2024-12-11 发布，载明 2024-12-10 逝世）；已登记为官方来源 #1673，为委员离任动作及海关总署署长任期 #1069 补入来源与正文定位。现在各入口一致显示“已故/病逝”，委员资格止于 2024-12-09（任职日语义），署长任期含逝世日止于 2024-12-10；`is_deceased=true`，个人逝世事件 #26 为已验证。`deceased_members=1`、`unverified_exit_members=0`、`action_leave` 清零。 |
| FC-04 名册最后职务排序错 | **已修复** | 对已结束任职按 `(end_date,start_date,-id)` 取最后结束者，并优先非兼任主职；历史“上任前”仅取在本次起任前已结束的职务。秦刚实页现为“当前/最后职务：国务委员，2023.03—2023.10；上任前：外交部部长”。回归遍历全部当前已卸任记录，确认返回结束日等于该人最长结束日。 |
| FC-05 机构“已核验”无依据 | **已修复** | `build_central.py` 不再把非党的机构默认写成 `verified`；重建后 399 个机构均为 `provisional`（原有 verified 的 225 个归零，party 的 45 个原本就为 provisional）。界面显示“待核验”。发布规则与测试要求 verified 至少具备机构/设立依据。 |
| FC-06 问题原文链接/存档 | **部分修复** | #1532 从 404 的旧页换为当前 CAMS 官方页（赵玉沛，同时更正籍贯为“吉林省怀德县”）；#1664 从证书主机名不匹配的 HTTPS 改为可打开的官方 HTTP 页面。应用校验允许 http/https 官方来源；显示组件接受两种协议。全量历史网页存档仍需单独补录，见第3节。 |
| FC-07 履历覆盖未说明 | **已修复（呈现）** | `/temporal/officers/{id}/dossier` 新增 `resume_coverage={covered_officers:63,total_officers:1133}`；档案默认空态显示“独立履历仍在分批补录，未补录不代表没有公开经历”，并持续显示“独立履历已补录 63/1133 人”。全部历史人物履历的内容补录是长期数据工程，不再隐藏在“暂无”里。 |
| FC-08 搜索静默截断/异体不可发现 | **已修复** | `/officers` 保持数组响应兼容，新增响应头 `X-Total-Count`；搜索弹层显示“共匹配85位，当前显示前12位”和“在全国名册查看全部85位”，点击后带着查询打开名册。`#825` 加检索别名“王庭凯”（不合并 ID）；`q=王庭凯` 返回 #836、#825，后者标记“别名匹配”。名册筛选同时支持别名。 |
| FC-09 plenum_date 错 | **已修复** | `/meta.dataset.plenum_date` 和 `/coverage.plenum_date` 改读主数据 `meta.plenum_date=2026-10-29`；`coverage_end` 保持2026-12-24，两者语义分离。 |
| FC-10 文档/示例错人 | **已修复** | `docs/api` 的李强示例改为真实 ID67、真实日期/来源计数/验证字段；meta/health/coverage窗口示例同步；README 计数改为 officers1133、positions359、tenures1573、events25、sources857、organizations399、resume_entries1081，测试数更新224/54。CHANGELOG 新增本次未发布修复条目。 |
| FC-11 首页数字无单位 | **已修复** | 中央机构卡显示“45 个机构”“78 个机构”，其他组也带“个”；避免把机构数读为人数。未改变原始 `count` 语义。 |

## 2. 同时关闭的既有复现项

- **名册日期不随观察日**：目录 store 现在传 `timeline.currentDate`，打开名册及时间轴变化时重载。实际打开 `/?date=2024-12-11&directory=1` 显示“截至 2024.12.11”“24/31省四套正职覆盖”，不再仍是2026快照；点行也用同一 `timeline.currentDate`。
- **名册来源列恒0**：从该人全部任期的起任/结束来源中去重、排除演示源 #1；当前129人有至少一个可追溯来源，最高5个，其余1004人显示“待补”。原先有核验任期的李强现在来源为1，不再“全库来源0”。
- **“同步于00:00”误导**：移除虚假的零点同步时间，改为“数据日 YYYY.MM.DD”，列头也改“数据日”；观察日/数据日分别显示。
- **只能导出当前页**：保留“导出本页 CSV”，新增“导出全部筛选结果”，以 `page_size=200` 循环拉完并校验行数、唯一 `officer_id` 数与接口 `total` 一致后才下载。日期和筛选条件一并传给后端。
- **人物种子与主数据漂移**：六个由规范化产生的旧籍贯值（#10/#338/#339/#410/#11/#194）同步进 `term20_profiles.json`，CI 的 `apply_term20_profiles.py` 只校验不再漂移；这是既有问题，不是本次事实变更。

## 3. 明确剩余的数据工作（不再伪装为功能已完成）

1. **全量网页存档**：#1532、#1664 的当前可达地址已修，但其余来源并未全部取得第三方存档或本地内容快照，850+来源没有全量 `archive_url` 回填。需要网络档案采集与版权/容量评估；在此之前不要把“有URL”展示为“已永久可复核”。
2. **完整履历内容**：仅63人有独立履历是数据覆盖，不是本轮可以靠编造补齐的事实。当前界面已明确披露覆盖；补录应沿已有维护流程，先重点人物后全员。
3. **退休/病逝的全量个人状态**：本次只修复“未核实死亡不得变成已故”的错误推断，并按官方讣告确认了俞建华逝世及相应任期边界；对确已病逝的其他历史人物仍需要逐条权威讣告，不能从年龄或 `is_deceased` 推定。数据中仍没有足够证据填满退休/病逝筛选，故不编造。
4. **全量外部事实复核**：本轮对6个高关注出生年做了官方原文核验并修复全部发现错误的样本，不宣称对1133人完成外部逐一审计。未核字段现在不会被当成已核事实；后续可按质量中心855条待核线索分批处理。

## 4. 实现入口与兼容性

- 数据修复种子/脚本：[apply_functional_correctness_fixes.py](../../scripts/apply_functional_correctness_fixes.py)（幂等，`--apply` 才原子写主数据）；同一事实值同步到[seed_source.py](../../scripts/seed_source.py)与[central_seed.py](../../scripts/central_seed.py)。
- 重建链：`build_central.py` → `import_central_officers.py` → `validate_all.py`。生成器的机构核验默认值、来源检索日期保留、机构显示别名已纳入重建与维护预览/回滚；重建前后对账不再出现无关差异。
- 读模型：[query.py](../../backend/app/services/query.py)、[temporal/query.py](../../backend/app/temporal/query.py)、[temporal/model.py](../../backend/app/temporal/model.py)、[temporal/roster.py](../../backend/app/temporal/roster.py)、[organization_graph.py](../../backend/app/services/organization_graph.py)、[dossier.py](../../backend/app/services/dossier.py)。
- 前端：`DirectoryView`（同步日期、状态/来源/导出）、`OfficerDrawer`（出生待核、空履历说明）、`TermDossier`（覆盖显示）、`SearchPalette`（总数/别名/去名册）、`CentralBlock`（机构单位）、机构来源链接接受 HTTP(S)。
- 快照：旧 `docs/term20-current.json` 保存为 `docs/term20-pre-functional-fixes.json`；新82项基线按实际修复后数据重新采集，旧值未被悄悄覆盖。

## 5. 实际验证

**自动验证**

```text
validate_schema.py: schema_errors 0
validate_dataset.py: problems 0
validate_central.py: problems 0
backend pytest: 224 passed, 2 warnings
frontend node tests: 54 passed
vue-tsc --noEmit: passed
vite build: passed
apply_term20_profiles.py: checked
apply_functional_correctness_fixes.py: checked（幂等）
check_term20.py docs/term20-current.json: 82 checks passed
check_term20.py --live 8011 --live 5173: 后端/前端代理各13项 live checks passed
```

新增 [test_functional_correctness.py](../../backend/tests/test_functional_correctness.py) 9 项，覆盖：六个官方出生年/核验可见、未核出生年不输出、两机构别名同一任期只计一次、海关总署讣告对六个入口的补证与任期边界、移除证据的隔离样本仍保持待核、名册最后职务全量属性、机构 verified 必须有依据、搜索总数/异体候选、`plenum_date`/履历覆盖元数据。

**实际页面（真实 Chrome，桌面环境）**

- `/?date=2026-12-24&officer=516`：温家宝“84 岁 / 1942 年 9 月 / 资料出处1条”；“个人履历”明确显示覆盖63/1133和未补录说明。
- `/?date=2026-12-24&panel=graph&root=government:state_office&team=government`：详情显示“在设 待核验 / 当日在任·1 / 吴政隆 ↗ 国务院秘书长 · 兼任”，不再是在任0或已核验。
- `/?date=2024-12-11&directory=1`：页头“截至2024.12.11 / 数据日2026.12.24”，并显示全量导出按钮。
- 名册搜“俞建华”：官方讣告补证后显示状态“病逝”、署长任期为2023.03—2024.12（日边界数据为2024-12-10）且来源数1；徽章为“原二十届中央委员·已故”。2024-12-09仍计为委员，2024-12-10起不再计为委员；旧委员接口、时态档案和机构任期一致。
- 名册搜“秦刚”：当前/最后职务“国务委员”、任职起止2023.03—2023.10、上任前“外交部部长”。
- 人物搜索输入“李”：完整显示“共匹配85位，当前显示前12位”和“在全国名册查看全部85位”；三类同名李伟分列。

**验收结论**：功能缺陷（错误认定、漏人、错序、无依据核验、静默截断、错误日期字段、误导单位/计数）已修复并锁定测试；可浏览器核验的坏链已修复。仍属长期数据工程的全量存档、履历与死亡状态补录已明确标注，不用占位、猜测或默认核验掩盖。
