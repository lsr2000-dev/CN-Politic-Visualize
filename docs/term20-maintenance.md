# 二十届补充事实维护

> **状态**：活动  
> **审阅日期**：2026-12-25  
> **当前基线**：见 [status.md](status.md)。`docs/temporal-model.sql` 只是 SQLite 历史设计夹具/测试输入，**不是**当前运行时契约；当前字段证据枚举与委员会动作以 `backend/app/temporal/evidence.py`、`committees.py` 及本文为准。  
> **一句话**：说明二十届补充事实的本机草稿、预览、审核、发布、回滚流程与启用边界。  
> **适用场景**：本机开发/测试环境维护二十届字段证据、简历、委员动作等补充事实。  
> **不适用/边界**：仅非 `prod` + JSON 默认数据路径 + 单进程本机可用；生产禁用，基础名册/岗位/原始任职仍走种子导入。  
> **相关文档**：[unified-data-model.md](unified-data-model.md)、[data-write-rules.md](data-write-rules.md)、[deployment.md](deployment.md)、[api.md](api.md)。

在项目根目录激活虚拟环境，运行 [maintain_term20.py](../scripts/maintain_term20.py)。操作只涉及二十届时间窗口内的补充事实。基础名册、中央机构与任职仍按既有种子和导入流程维护。

## 可视化维护

进入“质量 → 数据维护”。页面只操作二十届补充事实，引用已登记的人员、机构、岗位、任职和委员资格。基础人员建档、新增岗位、原始任职和初始名册仍走种子导入。使用本机 JSON 部署、同源前端代理和单个后端进程。生产模式、自定义数据路径、缺少构建脚本时不提供维护服务。

1. 默认关闭写入。选择集合，核对稳定 ID，点击“加入草稿”。草稿按浏览器站点保存，未加入的表单输入不会自动保存。导入和导出沿用下方命令行格式，可在“本地差异”逐条对照。发现版本过期时先导出备份，重新取稿后逐项迁移变更，不要替换旧稿的版本摘要。
2. 需要发布时，在本机后端启动环境设置随机密钥 `POLVIS_MAINTENANCE_TOKEN` 并重启后端。只在本机使用，勿将密钥写入仓库。前端通过同源代理访问，进入维护页输入密钥，退出该页即清除输入。所有审核操作共用一个维护权限，没有独立审核人账号或双人签署。CLI 仍由本机文件权限控制。
3. 从“本地差异”点击“隔离校验并提交待核”。服务器重建并校验后保存独立的审核版本。可从“审核记录”重新打开，核对前后值、来源链接和证据原文，填写审核意见。若需改动，回到草稿修改后重新提交，旧审核版本不会随之变化。
4. 审核通过后点击“重新校验并发布”。服务复核版本摘要，并要求重建结果与预览一致。三个文件逐个原子替换，主数据最后写入。写入或保存审核结果出现异常时尝试恢复原文件。断电或进程强制退出不具备跨文件事务保证。发布后刷新页面，执行下方第 5 步的回归检查。
5. 从“审核记录”打开已发布版本，点击“回滚本次发布”。只能回滚与当前文件完全匹配的发布。审核记录在本机 `.scrape/term20-reviews/`，凭据在 `.scrape/term20-history/`。清理临时目录前应备份两者，勿将其作为公开静态目录。

## 命令行操作

1. 运行 `python scripts/maintain_term20.py export draft.json`。导出会拒绝覆盖已有文件。草稿中 `base` 是当前版本摘要，`facts` 是补充事实的完整清单，不含由法规批量生成的关系。
2. 只编辑 `facts`。字段证据和信源登记只允许在末尾追加记录，证据订正和撤回见下文。其他集合可保留 ID 订正，移除一行表示撤回该事实。不要丢弃其他记录或更改 `base`。可引用已有来源或同一份草稿中新登记的来源。
3. 运行 `python scripts/maintain_term20.py preview draft.json` 查看逐 ID 的前后差异。存在变化时，独立目录会执行中央构建、导入和三项数据校验。无变化时返回空列表。
4. 运行 `python scripts/maintain_term20.py apply draft.json`。工具会重新校验，拒绝过期草稿和影响其他数据的变更。经校验的种子、构建产物和主数据逐个原子替换，主数据最后发布。返回值 `receipt` 是回滚凭据路径。
5. 在仓库根目录运行 `python scripts/validate_all.py`，再分别在 backend 运行 `python -m pytest -q`、在 frontend 运行 `pnpm build`。
6. 如需回滚，运行 `python scripts/maintain_term20.py rollback <凭据文件路径>`。工具要求当前版本与该次发布一致，并要求重新构建后的三个文件与旧版本摘要一致。已发生其他变更时应重新导出并审阅。凭据保存在本地 `.scrape/term20-history/`，不替代备份。

## 可编辑的集合

所有条目需提供字符串 `id`、整数 `source_id`。引用材料的事实标记 `verified: true` 还须填写原文位置 `locator`，且来源为已核验的官方或官方媒体 HTTPS 链接。工具检查格式和来源登记，网站归属、材料真伪及是否支持事实均需人工核对。

信源登记使用新编号，`source_type` 取 `official`、`official_media` 或 `unverified`。未核实的材料保留 `verified: false`。信源本身不填原文位置，由各条引用事实填写。新来源通过中央种子构建和导入进入主数据的 `sources`，不会在时态集合复制一份。发布前应特别核对网址、发布机构、公开日和查阅日。

| 集合 | 主要字段 |
| --- | --- |
| source_entries | source_id、publisher、title、url、published_at、retrieved_at、source_type、verified。编号和 HTTPS 原文 URL 不得重复 |
| organization_changes | organization_id、effective_on、kind、fields。可订正名称、简称、类别、级别、别名 |
| position_changes | position_id、effective_on、kind、fields。可变更 organization_id、title、rank_level、is_singular。不得更改岗位和席位标识 |
| organization_relations | from_org、to_org、kind、scope、start_date、end_date、start_basis。方向从施加管理、领导、指导、监督或代管的一方指向接受方 |
| successions | from_org、to_org、scope、effective_on、change_id。kind 可选 merge、split、absorb、transfer。按职能和方向逐条写，同一批可共用 change_id |
| resume_entries | officer_id、kind、reported_text、start_date、end_date，可选 organization_id、start_precision、end_precision、end_state 以及下述领域字段 |
| committee_terms | organization_id、ordinal、start_date、locator。可选 end_date 和 end_source_id，届次 id 供变动记录引用 |
| committee_actions | term_id、mandate_id、kind、effective_on、locator。按动作填写 role、officer_id、reason 或 replaces_id |
| field_evidence | subject、subject_id、field、stance、locator。按操作填写 value、supersedes、reason。各字段单独举证 |

### 字段证据与订正

先在[证据查询](api.md#二十届时点查询)中确认对象 ID、原值和已有引用。每行使用独立的字符串 `id`、已登记的 `source_id` 和可供复核的原文位置 `locator`。位置应指向具体条款、段落或名单序号。只有已核验、带发布日期和 HTTPS 地址的官方或官方媒体材料才可填写 `verified: true`。来源登记不能替代人工核对原文。

| subject | subject_id | 可举证的 field | value |
| --- | --- | --- | --- |
| tenure | 整数任职 ID | start_date、end_date | 窗口内的 YYYY-MM-DD，结束日期包含当日 |
| tenure | 整数任职 ID | end_reason、destination | 离任原因代码或原文明确记载的去向，分别引用 |
| mandate | 字符串资格 ID | officer_id | 已登记的整数人员 ID。已有候选争议时只能选择其中一人 |

- `stance=support` 表示材料支持该值，同一字段可以引用多份材料。`stance=refute` 的 `value` 必须是被反驳的具体值。未核验的新增记录只作线索。
- 订正时追加新记录，填写 `supersedes` 指向同一对象同一字段的原证据 ID，填写 `reason` 说明依据。原始导入值用保留标识 `base`。只撤回某条引用时使用 `stance=withdraw`，填写 `supersedes` 和 `reason`，省略 `value`。订正或撤回须有已核验材料，发布日期不得早于被订正材料。
- 每次只替代一条引用。仍有其他依据时继续按其判定。不能直接删除、改写或重排已发布的证据。按发布凭据恢复整批版本与逐条撤回分开处理。
- 多个有效支持值相互冲突，或存在针对支持值的已核验反证时，字段标为 `disputed`。起任无法确认时从任职查询移除，仍可查询证据历史。离任无法确认时标为边界待核，不推断仍在任。资格绑定撤回后仍计资格，人员档案不自动合并。离任原因和去向仅在离任成立且相应字段有依据时显示在任职上。

### 委员会变动

1. `cc:20` 已由中央名册导入。其他机构在观察窗口内独立编届，同一机构各届首尾不能重叠，届序须递增。届末日包含当日。若结束日期另有依据，填写 end_source_id。没有结束日期的届次保留开放状态。
2. 初选 elect、连任 reelect、任命 appoint、增选 co_opt、补选 by_elect 均建立新资格，填写全局唯一的 mandate_id 和角色 member 或 alternate。跨届连任另建资格。已确认档案才填写 officer_id，否则省略。补选可用 replaces_id 指明同届同角色已离任资格。离任和补选可同日生效。
3. 变动沿用原 mandate_id。递补 promote 将候补转为委员，change_role 记录其他角色变动。暂停 suspend 和恢复 resume 只改变履职状态。离任 leave 的 reason 可为 resigned、dismissed、recalled、terminated、deceased、removed 或 expelled。离任日为首个不在册日。每个资格每日限一次动作，离任后不可追加。每个动作都要有独立事实 id、来源及原文位置。
4. 既有 `cc:20` 资格可在 committee_actions 追加变动。时态查询、旧版名册及统计均读取新增动作。供回滚比对的旧数据包仍按导入时的原始格式还原。

### 履历条目

- `education`、`training` 允许 school、program、degree、education_level 和布尔型 in_service。在职学习可与任职并行，不能从任职推定学历。
- `work`、`secondment`、`temporary_assignment` 分别表示工作、借调和挂职。未定位到岗位时仅保留原文。已定位时使用不重复的整数数组 `tenure_ids`，每段任职必须属于同一人、时间相交且与已填写的单位一致。兼任、代理、多人岗以任职表标记为准。
- `mapping=full` 表示全文已拆入任职，保留原文供追溯。部分拆分用 `mapping=partial`，还须给出原文中尚未拆分的完整片段 `unmapped_text`。没有任职关联时不填这两个字段。
- `personal_rank` 单独记录个人职级，要求 `rank_system` 与词汇表已登记的 `rank_code`。不能将岗位级别直接填为个人职级。其他经历用 `other`。
- 本轮录入时至少有一个明确的日期端点。日期精度为 day、month 或 year。缺失结束日而无法确认延续时使用 `end_state=unknown`。没有任何日期依据的简介仍保留在原档案中。

日期使用 YYYY-MM-DD，末日包含当日，空结束日期仅在覆盖期内开放。导入时通过 [central_seed.py](../scripts/central_seed.py) 中的 TERM20_FACTS 维护，禁止直接修改生成的 JSON。工具不会把机构承继推断成人员任免。每个文件单独原子写入，普通写入异常会还原已写文件，断电等进程外故障不保证跨文件事务性。
