# ADR-0004：文档三层结构与生成物/手写文档边界

> **状态**：已采纳
> **日期**：2026-12-25
> **相关文档**：[../README.md](../README.md)、[../../AGENTS.md](../../AGENTS.md)、[../launch-checklist.md](../launch-checklist.md)

## 背景

文档数量增长后出现三类风险：

1. 多种“当前状态”并存，数字互相矛盾；
2. Agent 误改构建产物/生成报告/CI 基线；
3. 上线人员缺少部署、检查清单与术语入口。

## 决定

- 文档按三层维护：
  1. **活动文档**（`docs/` 根目录）：当前事实、设计规则、执行计划；顶部带状态与审阅日期；易变数字引用 [../status.md](../status.md)。
  2. **专题参考**（`docs/reference/`）：相对稳定的组织/会议/人事专题资料，不作为当前状态入口。
  3. **历史归档**（`docs/archive/`）：历史评审、验收与基线快照，只读证据。
- **唯一当前事实来源**：[../status.md](../status.md)；**唯一当前路线图**：[../roadmap.md](../roadmap.md)。
- 文件性质与是否可手改集中在 [../README.md](../README.md) 的「文件性质与编辑权限」，包括：
  - 唯一主数据 `dataset.json`（受控修改）；
  - 构建产物 `central.json`、生成报告 `term20-profile-audit.md`（禁止手改）；
  - CI 基线 `term20-current.json`（不随意覆盖）；
  - 历史夹具 `temporal-model.sql`（非生产）。
- 任务执行入口由 [../../AGENTS.md](../../AGENTS.md) 的「任务路由」给出；文档检查由 `scripts/check_docs.py` 自动化。
- 上线说明以 [../deployment.md](../deployment.md) 与 [../launch-checklist.md](../launch-checklist.md) 为准；术语以 [../glossary.md](../glossary.md) 为准；关键决策以 `docs/adr/` 为准。
- 为保持路径稳定，**不轻易移动**已被脚本、测试或 CI 引用的文件；确需移动时必须同步所有引用、旧路径映射与文档检查。

## 后果

- Agent 与人类都能快速定位入口并知道修改边界。
- 文档检查纳入 CI，防止断链、状态头缺失或归档横幅缺失。
- 根目录文档仍偏多，但路径稳定优于频繁迁移；后续若继续增长再评估子目录分组。

## 替代方案

- **继续把所有文档混放根目录**：易出现重复事实与误改生成物，不采纳。
- **立即把所有活动文档迁入多级子目录**：会破坏脚本/测试/外部链接依赖，暂不采纳；等文档规模继续增长后按 ADR 重新评估。

## 相关约束

- 见 [../README.md](../README.md)「文件性质与编辑权限」与「维护约定」。
- 见 [../launch-checklist.md](../launch-checklist.md) 中的文档校验项。
