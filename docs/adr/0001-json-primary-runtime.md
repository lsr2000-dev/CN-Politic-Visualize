# ADR-0001：JSON 主数据作为当前唯一运行时

> **状态**：已采纳
> **日期**：2026-12-25
> **相关文档**：[../architecture.md](../architecture.md)、[../database.md](../database.md)、[../status.md](../status.md)、[../../AGENTS.md](../../AGENTS.md)

## 背景

项目同时存在两种数据访问路径：

- `JsonRepository`：读取 `backend/app/data/dataset.json`，零数据库依赖；
- `SqlRepository`：读取 PostgreSQL/PostGIS 旧省级表结构（`infra/initdb/`）。

统一时态、中央机构、质量中心、维护与机构关系等能力主要在 JSON 路径实现；`SqlRepository` 缺少 `reload_if_changed()`、`dataset_version`，且中央/质量/时态服务直接读取 JSON 索引，SQL 路径未对齐。`docker-compose.yml` 虽设置 `POLVIS_DATA_MODE=postgres`，但不能视为等价部署。

## 决定

- 当前唯一运行时主数据是 `backend/app/data/dataset.json`。
- 默认且推荐的运行模式是 `POLVIS_DATA_MODE=json`。
- PostgreSQL/SQL 路径定位为**旧省级表结构设计参考 / 未来目标态**，不能宣称与 JSON 路径等价；若恢复 SQL 运行时，必须先完成统一时态、中央、质量等能力对齐与双读测试。
- `central.json` 是构建产物，由 `scripts/build_central.py` 生成，禁止手改。

## 后果

- 部署无需数据库，开发与上线门槛低；数据热更新依赖原子替换 JSON 与版本化缓存 key。
- 数据规模扩大（地市/县级、全量履历）后需要评估迁移，但迁移前必须先补齐契约。
- 文档、CI、Compose 说明必须明确标注 SQL 路径当前边界，避免运维误用。

## 替代方案

- **立即切换到 PostgreSQL 生产路径**：需要先补齐所有服务接口、统一时态与双读验证，成本高且风险大，暂不采纳。
- **同时维护 JSON 与 SQL 双主数据**：会出现事实源冲突，违背单一主数据规则，不采纳。

## 相关约束

- 见 [../../AGENTS.md](../../AGENTS.md) 的「唯一主数据」「生成数据」「任务路由」。
- 见 [../database.md](../database.md) 的「边界与后续」。
