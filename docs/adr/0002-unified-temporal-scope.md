# ADR-0002：统一时态分阶段验收，跨届迁移完成前不宣称完成

> **状态**：已采纳（跨届迁移已完成，2026-12-25）
> **日期**：2026-12-25
> **相关文档**：[../unified-data-model.md](../unified-data-model.md)、[../term20-execution-plan.md](../term20-execution-plan.md)、[../term18-19-execution-plan.md](../term18-19-execution-plan.md)、[../status.md](../status.md)

## 背景

统一时态模型（委员资格、机构沿革、关系、履历、字段级证据）已在二十届试点落地；十八届、十九届仍有大量名册位置未绑定、相关事实未迁移。历史上多次出现把“试点验收”误读为“全量完成”的表述。

## 决定

- 统一时态按阶段验收：先在二十届试点，再在隔离副本完成跨届迁移后扩大覆盖；跨届迁移未完成前不得宣称全量历史已切换。
- 2026-12-25 M1b-2 + M1c 联合迁移已验收，`/temporal` 已支持 `cc:18`/`cc:19`/`cc:20`；旧 `/central` 历史日期保留 legacy 兼容投影，当前覆盖与计数以 [../status.md](../status.md) 为准。
- 机构时态观察窗口自 `2015-11-24` 起；委员会/名册/人物资格窗口自 `2012-11-15` 起；运行时边界必须如实记录在 [../status.md](../status.md)。
- `temporal-model.sql` 仅为历史设计夹具，不是当前运行时契约。

## 后果

- 文档与页面必须区分“二十届试点”和“全量历史”。
- 跨届迁移任务需要单独列出并验收，不混入二十届已完成项。
- 状态数字只维护在 [../status.md](../status.md)，各计划文档引用而不复制。

## 替代方案

- **一次性迁移全部届次**：数据量、关联复核与验收风险大，暂不采纳。
- **把未完成项隐藏在长计划文档中**：容易高估完成度，不采纳；统一抽取到 [../roadmap.md](../roadmap.md)。

## 相关约束

- 见 [../term20-execution-plan.md](../term20-execution-plan.md) 与 [../term18-19-execution-plan.md](../term18-19-execution-plan.md) 顶部当前状态说明。
- 见 [../unified-data-model.md](../unified-data-model.md) 的落地下沉与边界。
