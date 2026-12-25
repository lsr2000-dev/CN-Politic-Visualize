# ADR-0003：历史评审、验收与基线以不可改写的归档快照保留

> **状态**：已采纳
> **日期**：2026-12-25
> **相关文档**：[../archive/README.md](../archive/README.md)、[../README.md](../README.md)、[../data-governance.md](../data-governance.md)

## 背景

历史评审、验收记录与基线 JSON 中包含当时的数字、结论甚至已修正的矛盾（例如早期覆盖口径冲突、旧人数）。如果随现状改写，会丢失审计证据；如果直接删除，又无法追溯当时的判断依据。

## 决定

- 历史评审、验收记录、旧路线图与旧基线统一移入 `docs/archive/` 与 `docs/archive/baselines/`，保留当时内容与数字。
- 归档文档顶部统一加「归档（历史快照）」横幅，并指向当前事实 [../status.md](../status.md) 与文档中心。
- 历史文档中原有的矛盾/过时表述不改写原文，只在其附近补充简短的「历史注记」说明其性质。
- 当前事实只写在 [../status.md](../status.md)；仍需要追踪的未闭环事项抽取到 [../roadmap.md](../roadmap.md)，并在 [../archive/README.md](../archive/README.md) 的旧路径映射中注明。
- 归档目录原则只读；不因代码重构、链接变化之外的理由重写归档数字。

## 后果

- 活动文档更短、更准确；历史证据可追溯。
- 归档中的旧数字可能被误读，需要横幅、索引与链接检查（[../../scripts/check_docs.py](../../scripts/check_docs.py)）共同约束。
- `docs/archive/baselines/*.json` 仅作历史比对，不覆盖 `docs/term20-current.json` 当前 CI 基线。

## 替代方案

- **直接删除旧文档**：失去审计与追溯依据，不采纳。
- **就地更新历史文档到当前数字**：篡改当时证据、破坏评审可信度，不采纳。

## 相关约束

- 见 [../archive/README.md](../archive/README.md) 的归档索引与旧路径映射。
- 见 [../../AGENTS.md](../../AGENTS.md) 的文档入口与任务路由。
