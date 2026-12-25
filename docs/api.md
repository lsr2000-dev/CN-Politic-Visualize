# API 规范

> **状态**：活动  
> **审阅日期**：2026-12-25  
> **当前基线**：见 [status.md](status.md)。下文示例中的日期、计数与 `generated_at` 仅示意响应结构，不代表当前快照；实时值以接口返回为准。  
> **一句话**：当前 API 的约定、响应/错误结构、缓存头与端点总表。  
> **适用场景**：对接 API、核对路由/查询语义、排查状态码与缓存头。  
> **不适用/边界**：实际路由以 `/openapi.json` 与源码为准；本文手写部分负责语义与注意事项，不保证与每个实现细节逐字同步。  
> **相关文档**：[architecture.md](architecture.md)、[institution-detail-contract.md](institution-detail-contract.md)、[performance.md](performance.md)、[term20-maintenance.md](term20-maintenance.md)。  
> **路由对照**：可运行 `python scripts/check_api_docs.py` 将本文件端点表与 FastAPI 实际路由做差异检查（默认报告差异，`--strict` 失败退出）。

Base URL：`http://127.0.0.1:8000/api/v1`（前端开发由 Vite 代理 `/api`；Docker 中由 Nginx 反代到同源 `/api/v1`）  
交互式文档：`/docs`（Swagger UI）、`/redoc`、`/openapi.json`

## 本机二十届数据维护

路径前缀为 `/api/v1/maintenance/term20`。仅本机开发或测试环境的默认 JSON 数据文件可用。所有 POST 请求需要 `Authorization: Bearer <密钥>`，默认禁止写入。见[维护说明](term20-maintenance.md)。

| 方法与相对路径 | 请求与输出 |
| --- | --- |
| GET 根路径 | 当前摘要、补充事实、字段清单、稳定 ID 选项、信源目录和写入开关 |
| POST /preview | 提交 `{base, facts}`。隔离重建、校验，返回待核记录、差异和候选摘要 |
| POST /history | 返回审核编号、时间和状态清单 |
| POST /{key}/view | 提交空对象，读取审核内容、差异及审核意见 |
| POST /{key}/approve | 提交 `{"note":"审核意见"}`，仅待核版本可通过 |
| POST /{key}/publish | 提交空对象，重建结果须匹配已批准版本，成功后返回凭据文件名 |
| POST /{key}/rollback | 提交空对象，服务端自行读取匹配的凭据并校验恢复摘要 |

审核编号由服务生成，固定为 32 位小写十六进制。未授权返回 401，写入关闭或非本机访问返回 403，部署不提供维护时返回 404，底稿过期、状态冲突或并发操作返回 409，数据校验失败返回 422。

## 1. 约定

### 日期

- 所有日期参数/字段为 `YYYY-MM-DD`（ISO 8601）。
- 常规地图/名册接口：`_ensure_day()` 要求日期在 `2012-11-08` 至服务端当天之间；早于最早日期返回 `422 date_out_of_range`，晚于今天返回 `422 date_in_future`（不是静默 clamp）。
- 统一时态接口有自己的窗口校验：委员会/名册/人物资格窗口为 `2012-11-15` 起（`cc:18`–`cc:20`），个人任职/事件仍以二十届窗口为主，机构/岗位/关系窗口 `2015-11-24` 起；超出返回 `422 outside_temporal_coverage`。
- 时间语义：**查询 `as_of` 当日在任**。包含代理与兼任；结束日期为 NULL 视为仍在任。
- 当查询日期位于 `coverage_end` 与今天之间时，状态查询仍用请求日：返回最后已知状态，`coverage.beyond_coverage=true`，在任记录 `is_provisional=true`；在任时长由 `effective_as_of()` 截到 `coverage_end`。服务层对 `region_timeline` / `career` 的 `to` 另做 `min(to, coverage_end)` clamp。

### 响应

成功响应直接返回资源对象，不额外套 `{data:...}`。错误响应当前有两种结构，调用方需同时兼容：

1. 领域异常与服务层校验错误由 `main.py` 的异常处理器包装为 `{"error": {...}}`：

```json
{
  "error": {
    "code": "not_found",
    "message": "region 999999 not found"
  }
}
```

FastAPI 请求参数校验（`RequestValidationError`）也使用 `{"error": {"code": "validation_error", ...}}`：

```json
{
  "error": {
    "code": "validation_error",
    "message": "请求参数不合法",
    "details": [{"loc": ["query", "date"], "msg": "..."}]
  }
}
```

2. 路由内 `HTTPException`（如日期越界、未知分类、统一机构适配器缺失、时态版本冲突、维护鉴权）返回 FastAPI 默认的 `{"detail": ...}`，其中 `detail` 可能是字符串或带 `code` 的对象：

```json
{"detail": {"code": "date_in_future", "message": "不能查询未来日期"}}
```

```json
{"detail": {"code": "institution_adapter_not_available", "message": "province 机构适配器尚未接入统一数据源"}}
```

### 缓存

| Header | 说明 |
| --- | --- |
| `ETag` | 响应体 SHA-1 前 20 位强校验；支持 `If-None-Match` → `304` |
| `Cache-Control` | `no-cache, max-age=0, must-revalidate`（`_ok()` 固定设置） |
| `X-Cache` | 缓存命中/未命中/静态响应标记；当前代码混用 `HIT`、`MISS`、`miss`、`STATIC`，调用方应按大小写不敏感处理 |
| `X-Data-Version` | 中间件在仓储提供 `dataset_version` 时附加（JSON 路径为文件 mtime_ns） |

前端对快照按日期缓存 ETag（最多 48 条）；重复访问同一日期只传 304。`_ok()` 仅用于返回 JSON 的路由；部分路由直接返回 dict 或 `Response`，不会带上述缓存头。

### 状态码

| 状态码 | 场景 |
| --- | --- |
| 200 | 成功 / 条件请求返回数据 |
| 304 | ETag 命中 |
| 401 | 维护接口缺少或错误的 Bearer 密钥 |
| 403 | 维护写入关闭、非本机/跨源或非生产配置 |
| 404 | 省、官员、席位、机构或适配器不存在 |
| 409 | 重名/版本冲突、维护审核状态冲突 |
| 422 | 日期越界、分类非法、比较省份过多/为空、数据校验失败 |
| 503 | 统一时态模型未装载等 |
| 500 | 未捕获异常 |

## 2. 端点总表

路径均相对 `/api/v1`。除维护写接口外均为 GET。缓存列为响应缓存语义（Memory LRU 默认 60s，可选 Redis）。实际路由以 `backend/app/api/v1.py`、`api/temporal.py`、`api/maintenance.py` 与 `/openapi.json` 为准；应用还提供根路径 `GET /`（服务名、文档、API 前缀与数据模式）和 `GET /healthz`（`{"status":"ok"}`），均不在 `/api/v1` 下。

### 2.1 基础、地图与省级

| Method | Path | 缓存 | 说明 |
| --- | --- | --- | --- |
| GET | `/meta` | ✅ | 数据集、分类、指标、时间轴节点、GeoJSON 地址 |
| GET | `/meta/vocabulary` | ✅ | 统一词汇表与 `temporal_scope` |
| GET | `/events` | ✅ 静态 | 时间轴里程碑 |
| GET | `/regions` | ❌ | 行政区划列表，可按 `level` / `parent_code` 过滤 |
| GET | `/map/snapshot` | ✅ | 31 省四套班子时点快照 |
| GET | `/regions/{region_code}/leaders` | ✅ | 单省时点详情 |
| GET | `/regions/{region_code}/timeline` | ✅ | 单省全部席位更替 |
| GET | `/regions/{region_code}/seats/{seat_key}/history` | ✅ | 单席位历任 |
| GET | `/officers` | ❌ | 官员检索 |
| GET | `/officers/{officer_id}` | ❌ | 档案 + 当前职务 |
| GET | `/officers/{officer_id}/career` | ✅ | 履历甘特图数据 + 状态事件 + 前后岗位 |
| GET | `/directory` | 30s | 官员名册表格（筛选/分页） |
| GET | `/coverage` | 60s | 当前/历史覆盖率与确认空缺 |
| GET | `/compare` | ✅ | 多省并置 |
| GET | `/health` | ❌ | 仓储与缓存健康检查 |

### 2.2 中央机构与统一机构详情

| Method | Path | 说明 |
| --- | --- | --- |
| GET | `/central/overview?date=` | 中央四套/军委/政协及 `other` 板块概览、届次、覆盖率 |
| GET | `/central/org?team=&date=` | 中央机构组织架构（`team` 默认 `party`；党中央序列含中央军委，作为中央委员会下设“军事机关”） |
| GET | `/central/snapshot?team=&date=` | 指定板块的概览 + 组织架构组合快照 |
| GET | `/central/institutions/{inst_id}?date=` | 旧版中央机构详情（继续保留） |
| GET | `/institutions/{entity_type}/{inst_id}?date=` | 统一机构详情；当前 `entity_type=central` 可用，其他适配器未接入返回 404 |
| GET | `/central/committee?officer_id=&name=&date=` | 官员中央委员身份与党内角色 |

`/institutions/central/{inst_id}` 返回 `sections[]`（`key` / `label` / `available`），前端仅按 `available` 显示页签；`history.available` 受统一时态覆盖范围约束。领导人条目附带后端解析的 `rank_level` / `rank_label`，前端不再自行判断政治局或军委层级。

### 2.3 质量与审计

| Method | Path | 说明 |
| --- | --- | --- |
| GET | `/quality` | 全库审计（一次性读取当前 dataset） |
| GET | `/quality/term20?as_of=` | 二十届九类问题清单、检查与来源统计 |

### 2.4 统一时态

均要求 `as_of`；可选 `known_at`、`dataset_version`。详见[二十届时点查询](#二十届时点查询)。

| Method | Path | 范围 | 说明 |
| --- | --- | --- | --- |
| GET | `/temporal/officers/{officer_id}` | 统一时态窗口（委员资格 cc:18–cc:20） | 任职、身份、事件、其他经历、委员资格、统一 timeline |
| GET | `/temporal/officers/{officer_id}/dossier` | 统一时态窗口（委员资格 cc:18–cc:20） | 人物详情甘特图、原文、字段依据与争议记录 |
| GET | `/temporal/positions/{position_uid}` | 机构窗口 | 岗位版本、席位、历任、精度与疑点 |
| GET | `/temporal/organizations/{organization_id}` | 机构窗口 | 存续、版本、承继、岗位、历任与当日在任 |
| GET | `/temporal/organizations/{organization_id}/relations` | 机构窗口 | 目录边与权责边 |
| GET | `/temporal/organizations/{organization_id}/history` | 机构窗口 | 机构沿革、变更、岗位归属与人员历任 |
| GET | `/temporal/organization-graph` | 机构窗口 | 全量机构节点、权责、目录与依据 |
| GET | `/temporal/regions/{region_code}/organizations` | 机构窗口 | 省级机构目录与班子代码 |
| GET | `/temporal/committee` | 委员会窗口（cc:18–cc:20） | 资格、人数与争议标记（`term_id` 默认 `cc:20`） |
| GET | `/temporal/committee/evolution` | 委员会窗口（cc:18–cc:20） | 委员演变面板数据与 timeline |
| GET | `/temporal/diff` | 统一时态窗口 | 两个观察日的省级班子、委员、机构、关系与任职差异 |
| GET | `/temporal/evidence/{subject}/{subject_id}` | 统一时态窗口 | 字段级证据历史（`subject` 如 `tenure`、`mandate`） |

### 2.5 本机二十届维护

前缀 `/maintenance/term20`，POST 需 `Authorization: Bearer <POLVIS_MAINTENANCE_TOKEN>`，且仅本机、非生产、JSON 默认数据路径可用。详见上文维护小节与 [term20-maintenance.md](term20-maintenance.md)。

| Method | Path | 说明 |
| --- | --- | --- |
| GET | `/maintenance/term20` | 当前摘要、事实、字段清单、稳定 ID 选项、信源目录、写入开关 |
| POST | `/maintenance/term20/preview` | 提交 `{base, facts}`，隔离重建校验并返回待核记录/差异/摘要 |
| POST | `/maintenance/term20/history` | 返回审核编号、时间和状态清单 |
| POST | `/maintenance/term20/{key}/view` | 读取审核内容、差异与审核意见 |
| POST | `/maintenance/term20/{key}/approve` | 提交审核意见，仅待核版本可通过 |
| POST | `/maintenance/term20/{key}/publish` | 重建结果匹配已批准版本后发布 |
| POST | `/maintenance/term20/{key}/rollback` | 校验并回滚匹配的发布 |

---

## 3. `GET /meta`

无参数。返回前端启动所需的全部元信息。

```json
{
  "dataset": {
    "id": "2026.10",
    "coverage_start": "2012-11-08",
    "coverage_end": "2026-12-24",
    "plenum_date": "2026-10-29",
    "status": "demo",
    "counts": {"regions": 32, "officers": 1150, "positions": 372, "tenures": 1645, "events": 42}
  },
  "categories": [
    {"key": "party", "label": "党委", "order": 1, "accent": "#c0392b"}
  ],
  "metrics": [
    {"key": "party_days", "label": "党委书记在任天数", "unit": "天", "kind": "continuous"}
  ],
  "events": [
    {"date": "2012-11-15", "type": "plenum", "label": "十八届一中全会", "description": "..."},
    {"date": "2026-10-29", "type": "plenum", "label": "二十届五中全会", "description": "..."}
  ],
  "geo": {"geojson": "/geo/china-provinces.json", "adcode_property": "adcode", "name_property": "name"},
  "timezone": "Asia/Shanghai",
  "generated_at": "2026-12-25T10:00:00"
}
```

> `generated_at` 为服务端生成该响应时的当前时间（`datetime.now().isoformat(timespec="seconds")`），不是数据集发布日期；示例值仅示意。

## 4. `GET /map/snapshot`

地图主数据源。一次返回 31 省，点击省份无需再请求。

**Query**

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `date` | date | 否 | 默认今天 |
| `regions` | string | 否 | 逗号分隔 6 位代码，如 `110000,310000` |
| `categories` | string | 否 | `party,congress,government,cppcc` 子集 |

**Response（截断）**

```json
{
  "as_of": "2017-10-25",
  "coverage": {
    "dataset_id": "2026.10",
    "coverage_start": "2012-11-08",
    "coverage_end": "2026-12-24",
    "beyond_coverage": false,
    "status": "demo",
    "disclaimer": "本项目内置数据为产品演示用样例……"
  },
  "stats": {"region_count": 31, "member_count": 70, "acting_count": 2, "regions_with_gaps": 27},
  "regions": [
    {
      "region_code": "310000",
      "region_name": "上海市",
      "short_name": "上海",
      "level": "province",
      "centroid": [121.4737, 31.2304],
      "teams": {
        "party": {
          "key": "party",
          "label": "党委",
          "vacant": false,
          "members": [
            {
              "tenure_id": 128,
              "officer": {"id": 64, "name": "李强", "slug": "p064", "gender": "M", "birth_year": 1959},
              "title": "上海市委书记",
              "category": "party",
              "seat_key": "party_secretary",
              "seat_rank": 1,
              "region_code": "310000",
              "region_name": "上海市",
              "rank_level": "provincial_principal",
              "rank_label": "副国级",
              "is_acting": false,
              "is_concurrent": false,
              "is_plural": false,
              "start_date": "2017-10-01",
              "end_date": "2022-09-30",
              "start_precision": "month",
              "duration_days": 25,
              "is_incumbent": false,
              "is_provisional": false,
              "is_roster_snapshot": false,
              "status": "left",
              "status_label": "已离任",
              "exit_reason": "transfer",
              "exit_reason_label": "调任",
              "verified": false
            }
          ]
        },
        "congress": {"key": "congress", "label": "人大", "members": [], "vacant": false},
        "government": {"key": "government", "label": "政府", "members": [], "vacant": true},
        "cppcc": {"key": "cppcc", "label": "政协", "members": [], "vacant": false}
      },
      "headline": {
        "party": {"officer": {"name": "李强"}, "duration_days": 25},
        "government": {"officer": {"name": "应勇"}, "duration_days": 298},
        "congress": {"officer": {"name": "殷一璀"}, "duration_days": 1759},
        "cppcc": {"officer": {"name": "吴志明"}, "duration_days": 1759}
      },
      "filled": 4,
      "member_count": 4,
      "acting_count": 0,
      "metrics": {
        "party_days": 25,
        "governor_days": 304,
        "party_count": 2,
        "governor_count": 3,
        "filled": 4,
        "acting": 0
      }
    }
  ]
}
```

> `teams[category].vacant` 仅在空班子且该席位已有任职记录时为 `true`（明确空缺）；无任何历史记录时为 `false`（暂未收录/数据缺口）。页面据此区分“空缺（当前无人担任）”与“暂未收录”，并分别展示 `is_acting=true` 的代理职务。
>
> `duration_days` 是**截至 `as_of`** 的在任天数，不是完整任期长度。完整任期在
> `/officers/{id}/career` 与席位历史中返回。

**curl**

```bash
curl -s "http://127.0.0.1:8000/api/v1/map/snapshot?date=2017-10-25&regions=310000" | jq
```

## 5. `GET /regions/{code}/leaders`

与快照中的单个 region 对象相同，外层包 `as_of / coverage / region`：

```json
{"as_of": "2017-10-25", "coverage": {...}, "region": { /* 同上 */ }}
```

## 6. `GET /regions/{code}/timeline`

该省所有席位在区间内的更替，用于全屏「四套班子席位更替」条带。

| 参数 | 说明 |
| --- | --- |
| `from` | 默认 `2012-11-08` |
| `to` | 默认服务端当天；晚于今天由 `_ensure_day()` 返回 422，晚于数据覆盖截止日时服务层截到 `coverage_end` |

```json
{
  "region_code": "310000",
  "region_name": "上海市",
  "from": "2012-11-08",
  "to": "2026-10-29",
  "lanes": [
    {
      "key": "party_secretary",
      "category": "party",
      "title": "市委书记",
      "label": "党委 · 市委书记",
      "rank": 1,
      "spans": [
        {"tenure_id": 126, "officer_name": "韩正", "start_date": "2012-11-01", "end_date": "2017-09-30", "duration_days": 1795, "is_acting": false}
      ]
    }
  ]
}
```

## 7. `GET /regions/{code}/seats/{seat_key}/history`

单个席位的完整任职序列，包含代理与空档。`seat_key` 取值：
`party_secretary` / `governor` / `congress_chair` / `cppcc_chair`。

**Query**：`date`（计算时长与现任的参照日）。

```json
{
  "region_code": "110000",
  "region_name": "北京市",
  "seat_key": "governor",
  "title": "市长",
  "category": "government",
  "as_of": "2026-10-29",
  "spans": [
    {
      "tenure_id": 12,
      "officer": {"id": 9, "name": "王安顺"},
      "title": "北京市市长",
      "start_date": "2012-07-01",
      "end_date": "2016-10-31",
      "duration_days": 1584,
      "is_acting": false,
      "gap_before_days": 0
    },
    {
      "tenure_id": 14,
      "officer": {"id": 7, "name": "蔡奇"},
      "title": "代市长",
      "start_date": "2016-10-01",
      "end_date": "2016-12-31",
      "duration_days": 92,
      "is_acting": true
    }
  ],
  "holder_count": 4,
  "acting_count": 4,
  "vacant": false,
  "incumbent": {
    "tenure_id": 12,
    "officer": {"id": 9, "name": "王安顺", "slug": "p009", "gender": "M", "birth_year": 1955},
    "title": "北京市市长",
    "category": "government",
    "seat_key": "governor",
    "position_uid": "110000:governor",
    "region_code": "110000",
    "region_name": "北京市",
    "rank_level": "provincial_principal",
    "rank_label": "正部级",
    "start_date": "2012-07-01",
    "end_date": "2016-10-31",
    "start_precision": "day",
    "is_acting": false,
    "is_concurrent": false,
    "is_plural": false,
    "status": "left",
    "status_label": "已离任",
    "verified": true
  }
}
```

> 席位史的 `incumbent` 是完整的 `_member()` 结构（示例截取了主要字段）；无在任者时为 `null`，同时 `vacant=true`。页面在已有历任记录但无现任时明确显示“空缺（当前无人担任）”，与完全未收录的席位区分。`duration_days` 是该段**完整任期**，不按查询日期截断；查询日期晚于某段结束时显示完整长度。若后继者在查询日期尚未到任，`is_future=true`，UI 显示“此后任职/尚未到任”，不再出现“不足 1 天”。`holder_count` 也只统计截至查询日已到任的正式任职。

## 8. `GET /officers`

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `q` | 空 | 姓名或籍贯模糊匹配，最长 32 字符 |
| `limit` | 20 | 1–50 |

返回 `Officer[]`（不含任职）。用于搜索面板。

## 9. `GET /officers/{id}`

**Query**：`date`（默认今天），返回该时点的当前职务。

```json
{
  "officer": {
    "id": 64, "name": "李强", "birth_year": 1959,
    "native_place": "浙江瑞安", "party_join_date": "1983-04-01",
    "work_start_date": "1976-07-01", "education": "研究生",
    "degree": "硕士", "bio": "曾任浙江省长、江苏省委书记、上海市委书记；2023年任国务院总理。"
  },
  "current": [{"title": "国务院总理", "region_code": null, "start_date": "2023-03-12"}],
  "identity_bands": [
    {"label": "中央政治局常委", "kind": "identity", "role": "politburo_standing",
     "term_labels": ["二十届"], "start_date": "2022-10-23", "end_date": null,
     "bounds": ["2022-10-23", "2022-10-23", null, null], "status": "active"}
  ],
  "stats": {"position_count": 5, "province_count": 3, "acting_count": 0,
            "first_start": "2012-12-01", "latest_end": "2026-10-29"},
  "as_of": "2026-10-29",
  "coverage": {...}
}
```

`current`、`previous`、`next` 与 `stats.position_count` 只统计岗位任职；政治局常委、政治局委员、中央委员等党内身份不进入职务列表，统一放在 `identity_bands`（连续色带，可跨届合并）。

## 10. `GET /officers/{id}/career`

履历甘特图数据。按「地区/中央机构」分轨，每条 span 保留原始起止与时长。

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `from` | `2012-11-08` | |
| `to` | 服务端当天 | 晚于今天返回 422；晚于数据覆盖截止日时服务层截到 `coverage_end` |

```json
{
  "officer": {"id": 64, "name": "李强"},
  "range": {"from": "2012-11-08", "to": "2026-10-29", "coverage_end": "2026-10-29", "requested_to": null},
  "lanes": [
    {"key": "330000", "label": "浙江", "full_label": "浙江省", "order": 0,
     "spans": [{"tenure_id": 301, "title": "浙江省长", "start_date": "2012-12-01",
                "end_date": "2016-05-31", "duration_days": 1278,
                "is_acting": false, "clipped_start": "2012-12-01"}]},
    {"key": "central", "label": "中央机构", "full_label": "中央 / 中央机构", "order": 99,
     "spans": [
       {"title": "国务院总理", "start_date": "2023-03-12", "end_date": null,
        "duration_days": 853, "is_concurrent": false}
     ]}
  ],
  "identity_bands": [
    {"label": "中央政治局常委", "kind": "identity", "role": "politburo_standing",
     "term_labels": ["二十届"], "start_date": "2022-10-23", "end_date": null,
     "bounds": ["2022-10-23", "2022-10-23", null, null], "status": "active"}
  ],
  "summary": {"span_count": 5, "province_count": 3, "acting_count": 0, "total_days": 6407},
  "coverage": {...}
}
```

`lanes` 只包含岗位任职，政治局常委/委员、中央委员等党内身份按连续时间带放在 `identity_bands`，不混入职务甘特图。岗位任职时长以 `duration_days` 返回，前端个人履历显示为紧凑的“x年x个月”。前端对同一轨内重叠的 span 自动分层。

## 11. `GET /compare`

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `regions` | 是 | 逗号分隔，1–6 个省 |
| `date` | 否 | 默认今天 |

返回与快照相同的 `RegionSnapshot` 数组：

```json
{"as_of": "2017-10-25", "coverage": {...}, "regions": [/* ... */]}
```

超过 6 个省或存在未知代码时分别返回 `422 invalid_range` / `404 not_found`。

## 12. `GET /directory`

官员名册，供前端表格与 CSV 导出使用；当前由 Python 服务在 JSON 主数据上筛选、排序、分页，不查询 PostgreSQL 的 `v_officer_directory` 视图。

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `q` | 空 | 姓名/籍贯/检索别名模糊匹配 |
| `region` | 空 | 省级代码 |
| `category` | 空 | `party/congress/government/cppcc/other` |
| `status` | 空 | `active/retired/under_investigation/expelled/deceased/left/unknown/review_pending` |
| `rank` | 空 | 行政级别 key |
| `date` | 数据截止日 | 查询时点 |
| `page` / `page_size` | 1 / 50 | 最大 200 |

```json
{
  "items": [
    {
      "officer_id": 67,
      "name": "李强",
      "birth_year": 1959,
      "birth_year_verified": true,
      "native_place": "浙江瑞安",
      "current_title": "国务院总理",
      "region_code": null,
      "region_name": null,
      "category": "other",
      "rank_level": "national_leader",
      "rank_label": "正国级",
      "start_date": "2023-03-11",
      "end_date": null,
      "start_precision": "day",
      "status": "active",
      "status_label": "在职",
      "previous_title": "中央政治局委员",
      "previous_rank_label": "正国级",
      "next_title": null,
      "next_rank_label": null,
      "source_count": 1,
      "verified": true,
      "updated_at": "2026-12-24"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 5,
  "as_of": "2026-12-24",
  "dataset_version": "2026.10",
  "coverage": {...},
  "updated_at": "2026-12-24"
}
```

## 13. `GET /coverage`

完整率报告。返回当前时点四套正职覆盖率、确认空缺、历史检查点与分类覆盖。

```json
{
  "as_of": "2026-12-24",
  "dataset_version": "2026.10",
  "plenum_date": "2026-10-29",
  "provinces_total": 31,
  "provinces_complete": 31,
  "provinces_accounted": 31,
  "principal_coverage": 1.0,
  "principal_slots": 124,
  "principal_slots_filled": 124,
  "checkpoints": [
    {"date": "2012-11-08", "provinces_complete": 31, "principal_coverage": 1.0},
    {"date": "2017-10-25", "provinces_complete": 31, "principal_coverage": 1.0},
    {"date": "2022-10-23", "provinces_complete": 28, "principal_coverage": 0.9032},
    {"date": "2026-12-24", "provinces_complete": 31, "principal_coverage": 1.0}
  ],
  "vacancies": [],
  "tenures": 1645,
  "officers": 1150,
  "events": 42,
  "verified_tenures": 313,
  "verified_ratio": 0.1903,
  "roster_snapshots": 0,
  "category_coverage": {
    "party": {"provinces": 31, "total": 31, "ratio": 1.0},
    "congress": {"provinces": 31, "total": 31, "ratio": 1.0},
    "government": {"provinces": 31, "total": 31, "ratio": 1.0},
    "cppcc": {"provinces": 31, "total": 31, "ratio": 1.0}
  },
  "regions": [...]
}
```

## 14. `GET /health`

```json
{
  "status": "ok",
  "repository": {"backend": "json", "dataset_id": "2026.10", "regions": 32, "officers": 1150, "tenures": 1645, "events": 42},
  "cache": {"layer": "memory", "items": 2, "hits": 1, "misses": 2, "hit_rate": 0.3333}
}
```

## 15. 规划中的端点

以下端点**尚未实现**，仅在 [roadmap.md](roadmap.md) 与 [product-feature-plans.md](product-feature-plans.md) 中设计：

| Path | 说明 |
| --- | --- |
| `/map/snapshot?level=prefecture&parent=440000` | 地市下探（当前 `regions` 支持层级过滤，但无地市班子数据） |
| `/officers/{id}/network` | 同僚/共事关系网络（设计中） |
| `/events/{date}/changes` | 会议节点人事变化汇总（设计中） |
| `/exports/snapshot.csv` | 研究用导出（前端当前已有名册 CSV 导出；此独立研究端点为规划） |
| 地方机构适配器 | `institutions/{province|prefecture|county|subordinate}/...` 当前返回 404 |

## 16. 版本策略

当前为 `v1`，路径前缀固定 `/api/v1`。破坏性变更（字段删除/语义变化）升级到
`v2`；新增可选字段不升版本。所有响应示例见 `/openapi.json`。

## 中央委员身份查询

新客户端使用 `GET /api/v1/central/committee?officer_id=333&date=2022-10-23`。返回人员 ID、姓名、查询日期、委员身份和党内角色。身份缺失时 committee 为 null。

兼容旧客户端按 name 精确搜索。两种参数只能提供一种。重名返回 409，未找到档案返回 404，缺少参数或同时传入两种参数返回 422。该接口当前不经过响应缓存层（固定返回 `X-Cache: miss`）。

## 中央机构届次与锚点

`GET /api/v1/meta/vocabulary` 的 `central_term_series` 保存各系统的独立届次，`central_team_terms` 保存 `team → 序列` 的跟随关系。前端只用这两个字段渲染届次按钮，不在页面硬编码届次数字或日期。

| 系统（team） | 届次序列 | 使用届次 | 切换锚点 |
| --- | --- | --- | --- |
| 中共中央（`party`） | `party` | 十八、十九、二十届 | 2012-11-15、2017-10-25、2022-10-23（一中全会闭幕日） |
| 全国人大（`congress`） | `congress` | 十二、十三、十四届 | 2013-03-17、2018-03-20、2023-03-13（全国人大一次会议闭幕日） |
| 全国政协（`cppcc`） | `cppcc` | 十二、十三、十四届 | 2013-03-11、2018-03-16、2023-03-12（数据中新一届领导人员到任日） |
| 国务院（`government`） | 跟随 `congress` | 十二、十三、十四届 | 跟随全国人大 |
| 国家主席系统（`president`） | 跟随 `congress` | 十二、十三、十四届 | 跟随全国人大 |
| 中央军委（`military`） | 跟随 `party` | 十八、十九、二十届 | 跟随中共中央 |

每个届次对象的 `start` / `end` 是该系统届期的起止日期（`end` 为 `null` 表示尚未届满），`anchor` 是时间轴切换按钮指向的日期。`GET /api/v1/central/overview` 的 `teams[team]` 返回 `term`、`term_label`、`terms`；`GET /api/v1/central/org` 同样返回 `term`、`term_label`、`terms`（`terms` 为全部候选届次）；机构详情（`/central/institutions/{id}` 与 `/institutions/central/{id}`）只返回 `term`、`term_label`，不返回 `terms`。届次均取自同一套词汇表数据。`other` 是混合目录，不返回届次。

全国人大、全国政协按本系统届次编号，不能套用党的届次数字。全国政协十二/十三/十四届一次会议的官方闭幕日分别为 2013-03-12、2018-03-15、2023-03-11；本库中十三届、十四届领导人员自 2018-03-16、2023-03-12 起记，因此按钮锚点取数据中该届领导机构完整到任的首日，避免点击后仍显示上一届人员；届期起止仍按本系统会议日期记录。历史时点的机构与人员按全局时间轴日期读取。

## 二十届时点查询

五类接口共用下面的参数。二十届时态接口可独立使用，旧入口的统一安排在[执行计划](term20-execution-plan.md)第 05 项。

| 参数 | 语义 |
| --- | --- |
| `as_of` | 业务有效日。按当前版本还原，有明确依据时保留原始日期，任职末日含当天。仅有年月的日期按可能范围判断 |
| `known_at` | 可选的材料公开截止日，包含当日，可早于或晚于业务日。省略时按当前快照还原。指定后只用有公开日期且截至该日已公开的依据生成角色、统计、时段和关联资料 |
| `dataset_version` | 可选的内容版本。先从响应取得，再传给关联查询。与当前包不符返回 HTTP 409，错误码为 `dataset_version_mismatch` |

例如查询 `/api/v1/temporal/organizations/government:data?as_of=2023-08-01&known_at=2023-08-01`，本库收录的任命材料尚未公布。只将 `known_at` 调至 2023-08-02 即可看到 7 月 28 日的公告。这个例子用于区分材料标题日期、网页发布日期和任职生效日。

响应的 `basis` 为 `reconstruction` 或 `published_evidence`。后者表示当前数据包中能由已公开材料支持的最后状态，不能据此断言当时的实际人数或完整任期。没有可用来源的事件和任职不列出。没有公开离任依据时保留已知起点，隐藏结束字段与原因。已有离任依据被撤回或存在冲突时，结束边界标为未知。尚未公开的档案绑定留空，`unresolved` 包含在角色计数内。无独立依据的实体名称、版本和机构生命周期不作历史断言。实体 ID、可用查询入口和版本号属于当前数据目录。字段级修订历史目前覆盖任职起止、离任原因、去向和委员资格的档案绑定。

版本号取 JSON 按键排序、去掉分隔符额外空格、保留 Unicode 后的 UTF-8 内容 SHA-256，与文件原始字节摘要分开。HTTP 始终只读当前主数据。旧版数据包可在仓库根目录用 `python scripts/replay_term20.py <快照文件> committee --as-of 2026-10-29 --known-at 2025-10-23 --dataset-version <归档时保存的版本号>` 离线查询。还支持 `officer 364`、`position 110000:party_secretary`、`organization government:data`、`relations government:data`。需要留存兼容的快照文件，按本地当前查询逻辑回放，版本参数不选择线上文件。

下列 GET 接口均要求 `as_of=YYYY-MM-DD`。委员会、名册、人物与证据接口的时态窗口为 `2012-11-15` 至 `2026-12-24`，覆盖 `cc:18`/`cc:19`/`cc:20`（`term_id` 可选，默认 `cc:20`）；其中人物响应的任职、身份与事件列表仍按既有观察窗口返回（个人任职/事件为二十届试点窗口，机构/岗位自 `2015-11-24` 起），委员资格按实际届次返回。机构、岗位与关系接口的覆盖下界为 `2015-11-24`（`organization_coverage_start`），用于展示 2015 年深化国防和军队改革的撤销、新建与承继。返回的 `scope` 说明试点范围，`as_of` 表示查询日。日期缺失或超出覆盖期返回 422，找不到实体返回 404。时间线保留范围内尚未到任的记录，原始日期可延伸到覆盖期外。详见 [2015 年军改机构变动](reference/2015年军队改革机构撤销重组与新建.md)。

| 路径 | 结果 |
| --- | --- |
| `/api/v1/temporal/officers/{officer_id}` | 任职、身份、个人事件、其他经历、已关联的委员资格、连续身份带 `identity_bands` 与统一时间线 timeline |
| `/api/v1/temporal/officers/{officer_id}/dossier` | 人物详情甘特图、党内身份连续色带 `identity_bands`、原文、字段依据和未计入履历的争议记录 |
| `/api/v1/temporal/positions/{position_uid}` | 岗位版本、席位、历任、起止精度与疑点 |
| `/api/v1/temporal/organizations/{organization_id}` | 存续、版本变动、承继、岗位、历任及当日在任 ID |
| `/api/v1/temporal/organizations/{organization_id}/history` | 机构版本、里程碑、职能承继、岗位归属区间和人员历任 |
| `/api/v1/temporal/regions/{region_code}/organizations` | 省级机构目录，提供机构 ID、名称与班子代码 |
| `/api/v1/temporal/organizations/{organization_id}/relations` | 目录边 `navigation` 与有据权责边 `relations`。方向为上级或施加方指向下级或接受方 |
| `/api/v1/temporal/organization-graph` | 同一观察日和版本下的全部机构节点、在任记录、权责关系、目录归类与权责依据 |
| `/api/v1/temporal/committee` | 可选 `term_id`（`cc:18`/`cc:19`/`cc:20`，默认 `cc:20`）。返回所查届次 `committee_term`、按连续资格计算的 `counts`，以及含角色区间、证据和争议标记的 `mandates`；`as_of` 须在该届任期内 |
| `/api/v1/temporal/committee/evolution` | 委员演变面板。提供可选届次、五组统计、逐份资格的身份区间和变动依据，默认 `term_id=cc:20`；`as_of` 须在该届任期内 |
| `/api/v1/temporal/diff` | 必填 `before`、`after`（均在统一时态窗口内且 `before < after`）。按稳定 ID 对齐，返回省级四套班子、委员资格、机构/岗位与权责关系、任职起止差异；`verified=false` 的单列为 `pending`，可选 `dataset_version` 不匹配时返回 409 |
| `/api/v1/temporal/evidence/tenure/{tenure_id}` | 按字段查看起任、离任、原因和去向的有效值及证据历史 |
| `/api/v1/temporal/evidence/mandate/{mandate_id}` | 查询资格与人员档案的关联依据。不根据同名推断绑定 |

### 委员会成员演变

从顶部“委员演变”或中央委员会详情进入。首屏展示在册人数阶梯图和一个节点预览。筛选、指向、固定预览和局部缩放均保留全局观察日。使用观察日控件或“定位到当天”可改变全局时点。点预览中的人数或流向图下方的按钮，可按生效日、动作和变动前后身份查阅对应记录。进入“完整名册”可按身份和观察日状态筛选。搜索支持姓名、资格编号及人员 ID。完整资格编号优先精确匹配。

`GET /api/v1/temporal/diff?before=2024-07-17&after=2024-07-18` 返回同一数据版本下两个观察日的差异：省级班子按 `region_code`、`team` 与 `position_uid`/`officer_id` 对齐；委员资格按 `mandate_id` 对齐；机构变更按 `organization_id`、关系按边 ID、任职按 `tenure_id` 对齐。响应包含 `summary`、`regions`、`committee`、`organizations`、`relations`、`tenures` 和 `notes`；当前为当前数据集双时点差，不把资料补录或字段订正伪装成真实历史变化，缺依据记录保留 `verified=false`。日期越界或同一天返回 422，`dataset_version` 不匹配返回 409。

`GET /api/v1/temporal/committee/evolution?as_of=2026-10-29` 按现有材料还原观察日。`term_id` 选择机构独立届次，`dataset_version` 不匹配时返回 409。每个 `mandate_id` 对应一份连续资格，`periods` 保留历次身份区间，`history` 记录生效日、变动前后身份、离任原因、补选对应资格及来源位置。审查与停职记录单列在历史中，不自动终止资格。届满日仍含在任，次日起显示任期结束。

`timeline` 复用与 `mandates` 相同的观察日、公开截止日及数据版本，按变动生效日升序排列。无可见记录时返回空数组。每个节点的 `date` 为生效日，`before` 和 `after` 分别给出前一日及当日的 `member`、`alternate` 在册资格数。届初用作基线。按含末日的资格区间计算，届满事件保留原 `history[].date`，另以 `effective_on` 指向次日。会议标题来自已有会议日历，不因一次会议自行添加人数变化。

`changes` 按动作 `kind`、前后身份 `before` / `after` 和依据是否待核 `pending` 分组计数。缺少依据或含未核实引用的变动标记待核。该标记针对变动依据，完整名册的待核组还包括人员关联问题。递补视为一次内部转移，履职状态记录单独显示。总人数变化用两端在册数之差，不能直接相加各项变动次数。

各组按 `groups` 汇总。名册按同一行的 `roles` 筛选，空值表示该资格不属于此组。

| 分组 | 统计依据 |
| --- | --- |
| `initial` 初始 | 届次起始日取得资格时的身份 |
| `current` 在册 | 观察日有效身份，递补当日即从候补转入委员 |
| `actual` 实际履职 | 在册扣除审查中、暂停履职和审查待核。按资格计算，不能推定实际参会 |
| `departed` 离任 | 离任或届满前的最后身份 |
| `pending` 待核 | 缺依据、依据待核、人员关联争议或尚未绑定档案，按最后身份归类。与其他组重叠，每份资格只计一次 |

勾选“仅用当日已公开材料”时将 `known_at` 设为观察日，先过滤材料再重建连续资格和统计。未举证的离任可能使公开口径下的在册数较高。此时保留资格编号，省略无独立公开日期的档案姓名和争议备注。默认口径也不会把争议资格绑定给任一候选人。原文链接与定位来自 `sources` 和事件的 `refs`，缺少依据时明确提示。

### 机构关系图谱

机构时态覆盖自 `2015-11-24`（中央军委改革工作会议）起，顶部“机构图谱”提供党中央、全国人大、国务院、全国政协四个入口。优先打开当前选中的系统，没有选择时默认党中央。四个系统的详情面板均可直接进入。中央机构详情、省级机构沿革和搜索结果以指定机构为起点，直接进入双向追踪。搜索支持名称、简称、别名和机构 ID。观察日与主时间轴同步，也可按会议闭幕日切换；2015–2016 时点可查看原四总部、原七大军区、第二炮兵的撤销与陆军领导机构、火箭军、战略支援部队、军委机关部门、五大战区的成立及承继。

- **纵向总览**默认展开一级。滚轮或双指缩放，拖动平移，使用小地图定位。“＋一级”和深度菜单控制整棵树，节点旁的加减号单独展开或收起分支。大分支按列展示同级机构。每列上下相邻的机构没有因此产生上下级关系。
- **双向追踪**在左侧展示关系施加方，右侧展示接受方。点击机构切换中心并打开详情，可查看当日在任、岗位与沿革，或进入个人档案。
- **双树对照**以同一机构和观察日分别显示两种关系。可独立选择关系类型、展开分支，也可同步缩放和平移。同一机构按 ID 联动高亮。
- “全部权责”包含五类权责关系。点击单项先单独查看，再点其他类型可多选。筛选项数字只统计起点的直接关系。目录单独显示。起点仅有目录记录时默认展示目录，例如当前快照的全国人大。点击权责连线可查看职能范围、日期、信源与原文定位。多条关系共用线段时先选择具体关系。

例如 `GET /api/v1/temporal/organization-graph?as_of=2026-10-29` 按现有材料重建当日图谱。接口另支持 `known_at` 和 `dataset_version`。指定公开截止日时仅返回当时可用的依据，省略目录和任职人员姓名。页面使用默认的事后重建口径。

- `entry_points` 将四个系统代码映射到既有机构 ID，名称取自统一词汇表的 `group_labels`。入口不参与权责推断，指定 `known_at` 时返回空对象。
- `nodes` 按机构 ID 标识。仅用于目录的分组标为 `directory_only`。中央机构节点额外给出 `team`（如 `party`、`military`），前端可在节点详情直接跳转对应中央机构页面；省级节点 `team=null`。中央军事委员会 `parent_id` 归属中央委员会，在党中央组织架构侧栏中作为“军事机关”显示，区别于地方党委；中央军委不进入党中央对省级地方委员会的权责关系边，侧栏仍标注军事机关/地方党委性质。机构的 `assignments` 按当日岗位版本归属，只列确定在任的记录；无在任记录且机构在设时明确显示“空缺（当前无人担任）”。以 `tenure_id` 区分任职，不能直接当作人数。
- `relations` 按 `from_org` 指向 `to_org`，分别表示行政隶属、领导、业务指导、监督和代管。关系及两端机构在当日均须有效。同一对机构可有多种关系，或在不同职能范围存在多条同类关系。按关系 ID 区分。
- `sources` 通过 `source_id` 关联权责依据，`locator` 提供原文位置。`start_basis` 说明起点依据，收录窗口起点不能当作关系实际生效日。
- `navigation` 只表示目录归类，单独筛选和计数，不用于推断权责。类型和日期依据的显示名称取自统一词汇表。

### 机构沿革与岗位历任

在中央机构详情中选择“机构沿革”，或在省级面板中展开“省级机构沿革与岗位历任”。页面与主时间轴共用观察日。点击版本区间可回到该段起点，点击变更日期可查看生效当日。职能承继可按方向进入相关机构并返回。收录区间与设立、撤销日期分开解释。

- `versions` 是当前快照内的观察区间。起点和末日均含当天。没有独立机构记录的目录分组不参与本接口。机构与岗位的撤销在变更日生效，恢复机构时不会自动恢复旧岗位。
- `events` 按日期列出截至观察日的变更、原始公告、承继方向及职能范围。任命、组建、挂牌及履职可分别发生，不按其中任一日期改写其他事实。引用原文时区分材料公开日与事件发生日。
- `positions` 按 `position_uid` 返回，包含 `seat_id`、在该机构的归属版本、变更和完整任职。岗位转隶后又调回时，原任期在该机构只列一次。`other_organization` 表示此时岗位在别处，不能据此推定人员离职。`active_tenure_ids` 只含本机构当日在任的任职 ID。
- `duration` 为岗位原任期截至观察日的最少和最多天数，起止日均计入。到任当天为 1 天。精度不完整时显示可能范围，结束依据撤回时返回空值。尚未到任保留原始起止日期，使用虚线弱化展示。此前已开始的任职按原起点计时，不从观察窗口首日重新起算。
- 地区目录与关联机构跳转使用稳定 ID 和数据版本。接口共用 `as_of`、`known_at` 和 `dataset_version` 参数。默认页面按当前资料回放，观察日以后公开的原文单独标示。

### 人物详情甘特图

档案抽屉按 `/meta/vocabulary` 的 `temporal_scope` 判断适用窗口。二十届内默认打开“完整履历”，可切回跨届任职轨迹。图中采用档案响应的实际观察日，从质量中心打开时保留该次核查日期。“本图仅看当日已公开材料”对甘特图请求附加 `known_at=as_of`，不改变页头的基础资料或其他视图。

- `rows` 复用统一履历时间线，但不再输出 `identity`/`membership` 行或党内身份类岗位（政治局常委、政治局委员、书记处书记、纪委书记）；这些改为 `identity_bands` 连续色带。键由记录类型、稳定 ID、起始日期和身份代码组成。地方任职按起任顺序逐段定位，并行记录各自保留。任职级别和独立个人职级分开展示。履历原文完全对应任职时只挂入 `excerpts`，部分对应时单列尚未定位的片段。岗位任职行附带 `duration_days`，页面显示“x年x个月”。
- `identity_bands` 合并同一人同一组织/角色的相邻届次，给出 `kind`（`identity` 或 `membership`）、`role`、`label`、`term_labels`、`track`、`track_label`、`bounds`、`status` 与依据 `refs`，兼容未来地方委员会委员、候补委员资格及中央/地方纪委委员身份；中央委员/候补委员与政治局身份不再作为职务行展示。中央书记处书记、中央纪委书记属于职务，保留在职务行与 `career` 轨道中，不进入身份色带。前端按 `track` 将中央党内身份折叠成一条连续分段色带（如中央委员→政治局委员→政治局常委），仅当同时持有地方党委身份时另起一行，并保留依据展开。
- `bounds` 依次为最早起点、最晚起点、最早终点、最晚终点。取原始日期及精度显示文案，绘图才裁切到窗口，结束日计入。身份资格只回放到观察日，已知的未来任职用虚线保留。结束待核与开放区间分开。
- `refs`、`fields` 和 `sources` 分别给出直接依据、字段证据历史及本次用到的来源。可查看材料公开日、名单序号、原文位置、反证及撤回。未单列档案关联依据时，不以名单原文替代档案依据。
- `alerts` 单列有争议的资格关联及未计入任职的撤回或冲突记录。候选档案只按明确的 ID 关联。`central_mandate_linked` 用于限制二十届页头徽章，候选人不会自动取得委员身份。

证据查询共用 `as_of`、`known_at` 和 `dataset_version`。返回 `fields` 和 `sources`，每个字段含 `status`、`value`、`source_id`、`history`。状态为 verified、provisional、unknown、disputed 或 withdrawn。历史中的 `superseded` 标明一条引用是否已被后续记录替代。旧数据的 `base` 引用沿用已有来源，缺失原文位置时不自动补造。仅有选举名册且没有单列档案证据的原有绑定按 provisional 展示。

例如 `GET /api/v1/temporal/evidence/tenure/1845?as_of=2023-10-24&known_at=2023-10-23` 返回的离任日期为未知。将公开截止日改为 2023-10-24 可见离任日期 2023-10-23 和来源 117。已公开的机构公告可单独显示，尚无依据的人员与任职链接会被隐藏。离线回放主题为 `tenure-evidence` 和 `mandate-evidence`，后接对应 ID。详见[举证和订正方法](term20-maintenance.md#字段证据与订正)。

委员查询的 `scope` 表示数据覆盖范围，具体机构和届次看 `committee_term`。未知或在公开截止日不可见的届次返回 404。本地回放时可在 `committee` 后传入届次 ID。委员、候补、离任三项之和等于已生效的资格总数。暂停履职仍在册，`suspended_count` 单列。未绑定档案的资格不进入个人履历。独立届次结束后，未提前离任的资格显示 `term_ended`。详见[维护说明](term20-maintenance.md#委员会变动)。

机构和岗位的 `versions` 按时间排序。设立、撤销、恢复用 `establish`、`abolish`、`restore`，撤销日为首个失效日。一般修订默认 `revision`，新版本从生效日开始。机构批准、挂牌、开始履职分别用 `approval`、`inauguration`、`begin_operations`，仅作为里程碑。机构恢复后，原岗位须单独记录撤销和恢复。合并、分立、吸收和职能划转由 `successions` 表示，不生成任免。

机构的 `positions` 和 `tenures` 包含历史及尚未到任记录。请用 `active_positions` 和 `active_tenure_ids` 判断当天归属。跨机构任职的原始日期和 ID 不变，`position_versions` 按所查机构列出与任职相交的岗位版本。个人履历保留全部相交版本，每段任职只计一次。

例如 `GET /api/v1/temporal/committee?as_of=2024-07-18` 返回 205 个委员位置、167 个候补位置和 4 个离任位置。争议数单列，不能再与三者相加。在册资格和实际履职统计的区别见[验收报告](archive/term20-pilot.md)。原有接口和质量中心保持兼容。

二十届窗口内，旧版 `/api/v1/central/committee` 的已绑定个人标签、机构详情中的名册和统计从同一资格历史读取角色和变动。审查状态按查询日已公开的材料显示，依据尚未公开时显示待核验。时态接口默认按事后资料重建，指定 `known_at` 时过滤全部未公开依据。旧接口保留争议两端的候选档案供兼容，时态接口只计一份争议资格，不绑定到任何一方。`cc:18`/`cc:19` 的委员会名册与变动请通过 `/temporal/committee` 与 `/temporal/committee/evolution` 查询；旧 `/central/*` 历史日期继续使用 legacy 兼容投影。

旧版两份角色名册各自保留递补前后的行，不能把两份名册的行数直接相加。对照时态接口的 `counts.member`、`counts.alternate` 应使用 `current_members`、`current_alternates`。旧字段 `active_members` 含离任当日，`actual_members` 和 `actual_alternates` 扣除审查、待核和暂停履职者。没有绑定档案的新资格以 `roster_ref` 标识，不推断姓名。

### 二十届旧接口对照

适用范围为 JSON 主数据在 2022-10-23 至 2026-12-24 的查询。对照时使用同一查询日期和同一版本，时态接口省略 `known_at`。旧接口没有全局公开日过滤。个人事件只显示截至查询日已经发生的事件。

| 入口 | 对照方式与保留的差异 |
| --- | --- |
| 个人档案和履历 | `current` 按当天有效的任职 ID 返回。履历保留覆盖期内的每段任职，即使同一人相邻任期的岗位和来源相同。并行岗位分别展示。旧版 `left` 对应时态 `ended`。 |
| 中央机构和岗位 | `leaders` 和各席位的 `leaders` 对照 `active_tenure_ids`。详情 `history` 保留历史和未来任职，`tenure_status` 按当时机构归属计算。转隶前后不改任职 ID 或日期。机构存续窗口外的任职保留待核。 |
| 地图和省级席位 | `teams.*.members`、`is_current` 只计确定在任者；代理记录以 `is_acting=true` 保留。月精度结束日按可能区间判断，结束月首日仍确定在任，其后至月末为 `uncertain`，可在席位历史查到。地图空班子通过 `teams.*.vacant` 区分明确空缺与未收录，不能仅凭空数组推断岗位空缺。 |
| 时间和时长 | `is_incumbent` 按所选日期判断，有明确结束日的历史在任者也能返回真。地图时长截至所选日。省级席位历史沿用完整闭合任期的时长，尚未到任者看 `is_future`。 |

测试见[跨入口对照](../backend/tests/test_temporal_compatibility.py)。旧快照和其他届次维持兼容路径。

### 人物时间线

`timeline` 按起点排序，未知起点在末尾。每个条目用 `kind` 和 `record_id` 回指同一响应中的原记录。tenure 对应 tenures，identity 对应 identities，event 对应 events，resume 对应 resume_entries，membership 对应 memberships。委员的连续角色段再按角色和起点区分。事件只占发生当天。

任职项的 `resume_entry_ids` 回指关联的简历原文。完全拆分的原文不另占一行，部分拆分项通过 `text_field` 指明应显示的摘录。独立教育、培训、个人职级和未定位的工作经历允许同时存在。按公开日查询时，原文已发布但所关联的任职尚无公开依据，仍可显示原文，隐藏未确认的关联。录入规则见[履历条目](term20-maintenance.md#履历条目)。

## 数据质量中心

### 二十届问题清单

`GET /api/v1/quality/term20` 只读当前 JSON 主数据，返回 `dataset_version`、`coverage_start`、`coverage_end`、`as_of`、`categories`、`issues`、`sources`、`relations_checked` 和 `checks`（此接口的 `issues` 位于顶层）。全库 `GET /api/v1/quality` 顶层为 `dataset`、`terms`、`rows`、`verified_tenures`、`sources`，**没有**顶层 `issues`；问题列表在每个 `rows[].issues` 中。可选参数 `as_of` 只控制跨入口对照，默认取当前数据截止日（2026-12-24）。其余八类始终核对整个二十届观察窗口。范围外日期返回 422，核查过程中版本改变返回 409，缺少时态模型返回 503。

从页面顶部“工具”中的“数据质量与维护”进入。左侧按优先级列出核查事项，可按类别、进度、姓名、岗位、记录 ID 或 #来源编号查找。选中事项可查看记录、原文和关联问题。记录链接固定本次核查的数据版本。点选处理进度时一并保存备注。进度按浏览器站点、数据版本和问题 ID 存入本机 localStorage，清除浏览器数据会丢失本机记录。已复核标记不改变核验结果，不从问题总数中扣除。

| 字段 | 含义 |
| --- | --- |
| `issues[].id` | 问题代码与记录标识组合。跨入口差异另含对照日，复核记录不会混用 |
| `subject`、`key`、`field` | 记录种类、主键和涉及的字段。任职与资格使用稳定 ID，允许撤回后查阅证据 |
| `links`、`sources` | 用人员、岗位、机构、任职和资格标识查找关联事项，按来源 ID 回查引用 |
| `priority` | 1 优先核查，2 补充依据，3 完善记录。反映工作顺序，不代表对事实的定性 |
| `checks` | 按对照入口统计的检查次数。核对个人、机构、中央席位和省级地图的人员、岗位及任职 ID，并对照中央委员与候补委员在册人数 |

人员范围取二十届任职、履历、身份、事件和委员资格涉及的档案，争议双方分别保留。机构关系核对已登记的权责边，检查依据、原文位置和存续时间，目录父子关系不代替权责依据。资料缺失、日期精度不足、任职区间可能交叠均是复核线索。一个人或一段任职可涉及多条事项。

### 全库审计

`GET /api/v1/quality` 每次读取一次 dataset.json，返回全库审计，不接受历史时点过滤。使用 `terms` 查看初始名册总量、关联量和官方出处覆盖量。递补记录的 `initial` 为 false，不计入初始名单分母。

不传分页参数时仍返回完整 `rows`（向后兼容）。传入 `page` 或 `page_size` 时启用服务端分页：`page >= 1`、`page_size` 为 1–200（默认 30）；支持 `group`、`term`、`region`、`issue`、`search`、`source` 过滤，其中 `source` 优先于 `group`。分页响应在原有字段上附加 `total`、`page`、`page_size`、`counts`、`issues`、`regions`、`missing`、`refs`：`counts` 为各类别全量计数，`issues`/`regions` 基于当前 `group` 或 `source` 的筛选集合，`missing` 为初始名册待关联数，`refs` 为全量行的来源引用次数。过滤语义与质量中心页面一致，`issue=*` 表示全部待核项。

`rows` 中的 `group` 与 `key` 共同定位记录，`officer_id` 可为空。记录的 `sources` 列出来源 ID，按记录去重后关联顶层 `sources`。档案关联证据使用 `profile`，不影响任职核验。任职只有同时满足记录已核验、来源为已核验官方机构或官方媒体、具有 HTTPS 原文时才计入 `verified_tenures`。链接是否仍在线不在本次检查范围。

`rows[].issues` 为待核查事项（顶层不另设 `issues`），`related` 提供交叠任职的另一方和日期或间隔长度。同岗位同人任期交叠始终检查，单人岗位对多人、代理记录另作区分。出生年、籍贯、民族缺项按档案统计。页面中的人员链接按主界面所选时间打开。

任职审计行提供 `position_uid`、`verified` 和可选的 `end_source_id`。组织审计行目前只列收录了组建依据的机构。同一份公告可以同时用于前任的任期结束和继任者的任命，两段任职分别计数。

中央机构历任记录的 `full_title` 由后端给出。历任记录与个人履历中的 `source` 为任职依据，`end_source` 为任期结束依据。来源中的 `event_date` 是决定日，`published_at` 是网页发布日。换届连任按不同任命原文保留多段。具体日期口径见[国务院任职核验记录](reference/国务院任职核验记录.md)。
