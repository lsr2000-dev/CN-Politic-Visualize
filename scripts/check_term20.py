"""Compare the original snapshot with the term 20 read path, without a server."""
import argparse
import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.central import DATASET, central_service as service
from app.services.committee_evolution import committee_evolution
from app.services.dossier import dossier
from app.services.organization_history import organization_history
from app.services.organization_graph import organization_graph
from app.services.quality import quality_report
from app.temporal.model import legacy_snapshot
from atomic_json import write_json_atomic


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def check_live(port):
    """Catch an old worker reading a newer JSON file, including behind Vite."""
    day = "2026-10-29"
    idx = service.temporal()
    data = json.loads(DATASET.read_bytes())
    checks = {
        "quality": quality_report(data)["terms"],
        f"quality/term20?as_of={day}": (idx.version, day, 0),
        f"temporal/committee?as_of={day}": idx.committee(day),
        f"temporal/committee/evolution?as_of={day}": committee_evolution(idx, day),
        "temporal/committee/evolution?as_of=2025-10-23&known_at=2025-10-22":
            committee_evolution(idx.at_publication("2025-10-22"), "2025-10-23"),
        f"temporal/organization-graph?as_of={day}": organization_graph(idx, day),
        "temporal/organization-graph?as_of=2023-10-24&known_at=2023-10-24":
            organization_graph(idx.at_publication("2023-10-24"), "2023-10-24"),
        f"temporal/officers/836/dossier?as_of={day}": dossier(idx, 836, day),
        "temporal/organizations/government:data/history?as_of=2023-08-01":
            organization_history(idx, "government:data", "2023-08-01"),
        "temporal/organizations/province:110000:party/history?as_of=2022-10-23":
            organization_history(idx, "province:110000:party", "2022-10-23"),
        f"temporal/officers/364/dossier?as_of={day}&known_at=2023-03-12":
            dossier(idx.at_publication("2023-03-12"), 364, day),
        f"temporal/organizations/government:data/relations?as_of={day}":
            idx.relations("government:data", day),
        f"temporal/positions/340000:congress_chair?as_of={day}":
            idx.position("340000:congress_chair", day),
    }
    for route, expected in checks.items():
        try:
            with urlopen(f"http://127.0.0.1:{port}/api/v1/{route}", timeout=5) as response:
                payload = json.load(response)
            if route == "quality":
                payload = payload["terms"]
            elif route.startswith("quality/term20?"):
                payload = (payload["dataset_version"], payload["as_of"],
                           sum(r["group"] == "consistency" for r in payload["issues"]))
        except (URLError, OSError, ValueError, KeyError) as error:
            raise SystemExit(f"Service check failed on {port} {route}: {error}") from error
        if payload != expected:
            raise SystemExit(f"Service differs from local code/data on {port} {route}. Check worker version.")
    print(f"Local port {port}: {len(checks)} live checks passed")


def snapshot():
    data = json.loads(DATASET.read_bytes())
    recorded = {key: digest(value) for key, value in data.items()
                if key not in {"central_memberships", "temporal", "central_membership_updates"}}
    recorded["legacy"] = digest({k: rows for k, items in data["central_memberships"].items()
                                 if (rows := [x for x in items if x["term"] != 20])})
    report = quality_report(data)
    report["rows"].sort(key=lambda r: (r["group"], str(r["key"])))
    recorded["quality"] = digest(report)
    dates = {"2017-10-24", "2017-10-25", "2022-10-22", "2022-10-23", "2026-10-29"}
    for rows in service.memberships.values():
        for r in rows:
            if r["term"] == 20:
                for key in ("status_date", "review_date", "start"):
                    if r.get(key):
                        for n in (-1, 0, 1):
                            day = (date.fromisoformat(r[key]) + timedelta(days=n)).isoformat()
                            if day <= "2026-10-29":
                                dates.add(day)
    for iso in sorted(dates):
        day = date.fromisoformat(iso)
        recorded[iso] = digest([service.committee_stats(day), service.committee_members(day),
                                service.committee_alternates(day)])
        if iso in {"2017-10-24", "2022-10-22", "2022-10-23", "2023-03-16", "2026-10-29"}:
            recorded["org:" + iso] = digest([service.org(team, day)
                                             for team in service.data["teams"]])
    return recorded


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--live", type=int, action="append", help="also check this running localhost port")
    parser.add_argument("--original", type=Path, help="also compare every pre-migration field after reversal")
    args = parser.parse_args()
    for port in args.live or []:
        check_live(port)
    current = snapshot()
    if args.original:
        restored = legacy_snapshot(json.loads(DATASET.read_bytes()))
        original = json.loads(args.original.read_bytes())
        if restored != original:
            raise SystemExit("Rollback mismatch")
        print("Full legacy snapshot matched")
    before = {} if args.capture else json.loads(args.baseline.read_bytes())
    if args.capture or "temporal" in before:
        data = json.loads(DATASET.read_bytes())
        for field in ("temporal", "central_membership_updates"):
            current[field] = digest(data[field])
    if args.capture:
        if args.baseline.exists():
            parser.error("refusing to overwrite baseline")
        write_json_atomic(args.baseline, current)
    else:
        changes = sorted(k for k in before.keys() | current.keys() if before.get(k) != current.get(k))
        if changes:
            raise SystemExit(f"Changed: {changes}")
    print("Snapshot checks:", len(current))
