# 架构与数据决策记录（ADR）

> **状态**：活动（ADR 索引，见下）
> **审阅日期**：2026-12-25
> **说明**：记录不可逆或容易反复争论的关键决定，避免后续成员和 Agent 重复讨论。历史评审与验收记录仍在 [../archive/README.md](../archive/README.md)，不在此重写。

| 编号 | 决定 | 状态 | 文档 |
| --- | --- | --- | --- |
| 0001 | 当前运行时以 JSON 主数据为唯一事实源，PostgreSQL/SQL 为历史/目标路径 | 已采纳 | [0001-json-primary-runtime.md](0001-json-primary-runtime.md) |
| 0002 | 统一时态模型分阶段验收，跨届迁移完成前不宣称全量历史完成（2026-12-25 已验收 `cc:18`/`cc:19`/`cc:20`） | 已采纳（已完成） | [0002-unified-temporal-scope.md](0002-unified-temporal-scope.md) |
| 0003 | 历史评审、验收与基线以不可改写的归档快照保留 | 已采纳 | [0003-archive-immutable-snapshots.md](0003-archive-immutable-snapshots.md) |
| 0004 | 文档分三层（活动/专题参考/历史归档），生成物与手写文档边界明确 | 已采纳 | [0004-doc-layers-and-generated-boundaries.md](0004-doc-layers-and-generated-boundaries.md) |

## 维护约定

- 新增决定使用下一个四位编号，文件名 `NNNN-短标题.md`。
- 每篇包含：背景、决定、后果、替代方案、相关文档。
- 已被替代的决定不删除，改为「已替代」，并链接新决定。
- 决定涉及数据/架构规则时，同时更新 [../../AGENTS.md](../../AGENTS.md) 与 [../data-write-rules.md](../data-write-rules.md)。
