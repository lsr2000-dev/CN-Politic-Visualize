"""Local review queue for supplementary facts. The importer owns all data writes."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from threading import Lock
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
if (ROOT / "scripts/maintain_term20.py").is_file():
    sys.path.insert(0, str(ROOT))
    try:
        from scripts import maintain_term20 as admin
    finally:
        sys.path.pop(0)
else:
    admin = None  # Read-only deployments can omit the build scripts.


class Conflict(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


class Maintenance:
    def __init__(self, root, token):
        self.root = root
        self.token = token
        self.queue = root / ".scrape/term20-reviews"
        self.lock = Lock()

    def catalog(self):
        files = admin.snapshot(self.root)
        data = json.loads(files[admin.DATA])
        term = data["temporal"]
        people = {p["id"]: p["name"] for p in data["officers"]}
        return {
            "enabled": bool(self.token),
            "base": admin.digest(files),
            "facts": admin.read_seed(files[admin.SEED])[1],
            "fields": {s: sorted((admin.COMMON | admin.FIELDS[s]) -
                                 ({"locator"} if s == "source_entries" else set())) for s in admin.SECTIONS},
            "term_id": term["term_id"],
            "sources": data["sources"],
            "options": {
                "officer_id": list(people.items()),
                "organization_id": [(r["id"], r["name"]) for r in data["organizations"]],
                "position_id": [(r["id"], r["title"], r["position_uid"]) for r in data["positions"]],
                "tenure": [(t["id"], people[t["officer_id"]], t["title"], t["start_date"])
                           for t in data["tenures"] if t["start_date"] <= term["coverage_end"]
                           and (t.get("end_date") or term["coverage_end"]) >= term["coverage_start"]],
                "mandate": [(m["id"], people.get(m.get("officer_id"), "")) for m in term["mandates"]],
            },
        }

    def current(self, base):
        if base != admin.digest(admin.snapshot(self.root)):
            raise Conflict("底稿版本已变更，请导出草稿并按最新版本重新核对。")

    def submit(self, draft):
        self.current(draft["base"])
        facts = draft["facts"]
        # Reject reorder-only edits, which would be invisible in an ID-based diff.
        original = admin.export(self.root)["facts"]
        admin.rows(facts)
        for section, prior in original.items():
            ids = [r["id"] for r in facts[section]]
            old = [r["id"] for r in prior]
            common = set(ids) & set(old)
            admin.require([k for k in ids if k in common] == [k for k in old if k in common],
                          "请勿调整已发布记录的顺序")
        report = admin.process(self.root, "preview", draft)
        admin.require(report["changes"], "草稿没有变更")
        self.current(draft["base"])
        review = {"id": uuid4().hex, "status": "pending", "created": now(),
                  "draft": draft, **report}
        self.save(review)
        return review

    def save(self, review):
        self.queue.mkdir(parents=True, exist_ok=True)
        admin.write_json_atomic(self.queue / (review["id"] + ".json"), review)

    def load(self, key):
        file = self.queue / (key + ".json")
        if not file.is_file():
            raise Conflict("找不到审核记录")
        return json.loads(file.read_bytes())

    def history(self):
        return [{k: r[k] for k in ("id", "status", "created")}
                for r in (json.loads(p.read_bytes()) for p in self.queue.glob("*.json"))]

    def transition(self, key, action, note=""):
        item = self.load(key)
        if action == "view":
            return item
        expected = {"approve": "pending", "publish": "approved", "rollback": "published"}
        if item["status"] != expected[action]:
            raise Conflict("审核状态已变化，请重新打开记录。")
        draft = item["draft"]

        def record_receipt(filename):
            # Persist the audit state inside the publisher's failure recovery block.
            if action == "rollback":
                item.update(status="reverted", reverted=now(), reverse=filename)
            else:
                item.update(status="published", published=now(), receipt=filename)
            self.save(item)

        if action == "rollback":
            receipt = self.root / ".scrape/term20-history" / item["receipt"]
            payload = json.loads(receipt.read_bytes())
            self.current(payload["base"])
            admin.process(self.root, "rollback", payload, record_receipt=record_receipt)
        else:
            self.current(draft["base"])
            if action == "approve":
                admin.require(note.strip(), "请填写审核意见")
                item.update(status="approved", approved=now(), note=note.strip())
                self.save(item)
            else:
                admin.process(self.root, "apply", draft, expected_result=item["result"],
                              record_receipt=record_receipt)
        return item
