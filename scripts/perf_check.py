"""Representative read-path performance and payload budgets (term-20 item 14).

Run from the repository root:
    python scripts/perf_check.py
Exit code 0 means every sample stayed within the documented latency/size budget.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

CASES = [
    ("meta", "/api/v1/meta", 2_500, 150_000),
    ("snapshot", "/api/v1/map/snapshot?date=2026-10-24", 5_000, 600_000),
    ("career", "/api/v1/officers/836/career?from=2012-11-08&to=2026-10-24", 2_500, 100_000),
    ("committee_evolution", "/api/v1/temporal/committee/evolution?as_of=2026-10-29", 5_000, 2_500_000),
    ("historical_replay", "/api/v1/temporal/committee/evolution?as_of=2025-10-23&known_at=2025-10-22", 5_000, 2_000_000),
    ("organization_graph", "/api/v1/temporal/organization-graph?as_of=2026-10-29", 5_000, 3_000_000),
    ("quality_term20", "/api/v1/quality/term20", 5_000, 4_000_000),
    ("quality_page", "/api/v1/quality?page=1&page_size=30&group=tenures", 2_500, 250_000),
    ("temporal_diff", "/api/v1/temporal/diff?before=2024-07-17&after=2024-07-18", 5_000, 500_000),
    ("central_committee", "/api/v1/central/institutions/party:central_committee?date=2026-10-29", 5_000, 2_000_000),
    ("directory", "/api/v1/directory?date=2026-10-24&page=1&page_size=50", 2_500, 300_000),
]

WARM_MS_BUDGET = 1500.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help="print only the JSON report")
    args = parser.parse_args()
    app = create_app(Settings(data_mode="json", redis_url=None, environment="test"))
    client = TestClient(app)
    client.get("/api/v1/health")

    rows = []
    failed = []
    for name, url, cold_budget, size_budget in CASES:
        started = time.perf_counter()
        response = client.get(url)
        cold_ms = (time.perf_counter() - started) * 1000
        size = len(response.content)
        started = time.perf_counter()
        warm = client.get(url)
        warm_ms = (time.perf_counter() - started) * 1000
        ok = (response.status_code == 200 and warm.status_code == 200
              and cold_ms <= cold_budget and warm_ms <= WARM_MS_BUDGET and size <= size_budget)
        row = {
            "name": name, "url": url, "status": response.status_code,
            "cold_ms": round(cold_ms, 2), "warm_ms": round(warm_ms, 2),
            "bytes": size, "budget_ms": cold_budget, "budget_bytes": size_budget,
            "within_budget": ok,
        }
        rows.append(row)
        if not ok:
            failed.append(row)

    snapshot_url = "/api/v1/map/snapshot?date=2026-10-24"
    first = client.get(snapshot_url)
    etag = first.headers.get("etag")
    not_modified = client.get(snapshot_url, headers={"If-None-Match": etag}) if etag else None
    etag_ok = bool(etag and not_modified is not None and not_modified.status_code == 304)
    if not etag_ok:
        failed.append({"name": "snapshot_etag", "status": getattr(not_modified, "status_code", None)})

    report = {
        "dataset": "2026.10",
        "mode": "json",
        "cases": rows,
        "etag_304": etag_ok,
        "failed": failed,
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"{'case':22} {'status':>6} {'cold_ms':>9} {'warm_ms':>9} {'bytes':>10}  budget")
        for row in rows:
            print(f"{row['name']:22} {row['status']:>6} {row['cold_ms']:>9.2f} {row['warm_ms']:>9.2f} "
                  f"{row['bytes']:>10}  {'OK' if row['within_budget'] else 'FAIL'}")
        print(f"snapshot ETag 304: {'OK' if etag_ok else 'FAIL'}")
        if failed:
            print(f"FAILED: {len(failed)} sample(s) exceeded budget", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
