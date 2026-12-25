"""Run the real importer and validators against a private copy, never publish to the project."""
import json
from pathlib import Path
import sys
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.maintenance import Maintenance

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
try:
    from scripts import maintain_term20 as admin
finally:
    sys.path.pop(0)


def sample(root):
    request = admin.export(root)
    request["facts"]["field_evidence"].append({
        "id": "test:field", "subject": "tenure", "subject_id": 1845, "field": "end_reason",
        "stance": "support", "value": "transfer", "source_id": 4, "locator": "test", "verified": True,
    })
    request["facts"]["position_changes"].append({
        "id": "test:move", "position_id": 140, "effective_on": "2024-01-01", "source_id": 2,
        "fields": {"organization_id": "party:secretariat"},
    })
    request["facts"]["committee_terms"].append({
        "id": "test:term", "organization_id": "party:secretariat", "ordinal": 1,
        "start_date": "2024-01-01", "source_id": 2, "locator": "test",
    })
    request["facts"]["committee_actions"].append({
        "id": "test:entry", "mandate_id": "test:first", "term_id": "test:term", "kind": "elect",
        "effective_on": "2024-01-01", "role": "member", "source_id": 2, "locator": "test",
    })
    request["facts"]["resume_entries"].append({
        "id": "test:study", "officer_id": 333, "kind": "education", "reported_text": "虚构测试",
        "start_date": "2024-02-01", "end_date": "2024-02-29", "source_id": 1,
    })
    return request


def test_preview_apply_and_rollback():
    with admin.staging(ROOT) as root:
        original = admin.snapshot(root)
        request = sample(root)
        preview = admin.process(root, "preview", request)
        assert len(preview["changes"]) == 5
        assert admin.snapshot(root) == original
        published = admin.process(root, "apply", request)
        assert published["result"] == preview["result"]
        model = json.loads((root / admin.DATA).read_bytes())["temporal"]
        for key, rows in request["facts"].items():
            if rows:
                assert model[key][-1] == rows[-1]
        with pytest.raises(ValueError, match="snapshot changed"):
            admin.process(root, "apply", request)
        altered = admin.export(root)
        altered["facts"]["field_evidence"][-1]["value"] = "removed"
        with pytest.raises(ValueError, match="append-only"):
            admin.process(root, "preview", altered)
        altered["facts"]["field_evidence"].pop()
        with pytest.raises(ValueError, match="append-only"):
            admin.process(root, "apply", altered)
        admin.process(root, "rollback", json.loads(Path(published["receipt"]).read_bytes()))
        assert admin.snapshot(root) == original


def test_invalid_submission_cannot_publish():
    with admin.staging(ROOT) as root:
        original = admin.snapshot(root)
        request = sample(root)
        request["facts"]["resume_entries"][-1]["verified"] = True
        with pytest.raises(ValueError, match="missing evidence locator"):
            admin.process(root, "apply", request)
        request["facts"]["tenures"] = []
        with pytest.raises(ValueError, match="all supplement sections"):
            admin.process(root, "apply", request)
        assert admin.snapshot(root) == original


def test_local_review_and_publish():
    with admin.staging(ROOT) as root:
        original = admin.snapshot(root)
        app = create_app()
        app.state.maintenance = Maintenance(root, None)
        url = "/api/v1/maintenance/term20"
        client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000))
        draft = sample(root)
        source = {"id": "test:source", "source_id": 92001, "publisher": "测试发布者",
                  "title": "测试材料", "source_type": "unverified", "verified": False,
                  "url": "https://example.org/test", "published_at": "2024-03-01",
                  "retrieved_at": "2024-03-02"}
        draft["facts"]["source_entries"].append(source)
        draft["facts"]["resume_entries"][-1]["source_id"] = source["source_id"]
        catalog = client.get(url).json()
        assert not catalog["enabled"] and catalog["base"] == draft["base"]
        assert catalog["fields"].keys() == draft["facts"].keys()
        assert client.post(url + "/preview", json=draft).status_code == 403
        app.state.maintenance.token = "private-test"
        assert client.post(url + "/preview", json=draft).status_code == 401
        client.headers["Authorization"] = "Bearer private-test"
        assert client.post(url + "/history", headers={"Origin": "https://example.org"}).status_code == 403
        assert client.post(url + "/preview", json={**draft, "base": {}}).status_code == 409
        assert client.post(url + "/preview", json={**draft, "facts": {}}).status_code == 422
        source["verified"] = True
        assert client.post(url + "/preview", json=draft).status_code == 422
        source["verified"] = False
        source["source_id"] = 2
        assert client.post(url + "/preview", json=draft).status_code == 422
        source["source_id"] = 92001
        review = client.post(url + "/preview", json=draft).json()
        assert len(review["changes"]) == 6 and review["status"] == "pending"
        route = url + "/" + review["id"]
        assert client.post(route + "/publish", json={}).status_code == 409
        assert client.post(route + "/approve", json={}).status_code == 422
        assert client.post(route + "/approve", json={"note": "checked"}).json()["status"] == "approved"
        assert client.post(route + "/publish", json=draft).status_code == 422
        assert admin.snapshot(root) == original
        app.state.maintenance = Maintenance(root, "private-test")
        assert client.post(url + "/history").json()[0]["id"] == review["id"]
        assert client.post(route + "/view", json={}).json()["note"] == "checked"
        pub = client.post(route + "/publish", json={}).json()
        assert pub["status"] == "published" and admin.digest(admin.snapshot(root)) == review["result"]
        registered = client.get(url).json()["sources"][-1]
        assert registered["id"] == 92001 and registered["confidence"] == "provisional"
        altered = admin.export(root)
        altered["facts"]["source_entries"][0]["title"] = "replacement"
        assert client.post(url + "/preview", json=altered).status_code == 422
        assert client.post(url + "/preview", json=draft).status_code == 409
        assert client.post(route + "/rollback", json={"receipt": "other"}).status_code == 422
        assert client.post(route + "/rollback", json={}).json()["status"] == "reverted"
        assert client.post(route + "/rollback", json={}).status_code == 409
        assert admin.snapshot(root) == original


def test_failed_publication_restores_files(monkeypatch):
    with admin.staging(ROOT) as root:
        before = admin.snapshot(root)
        draft = sample(root)
        with pytest.raises(ValueError, match="reviewed build changed"):
            admin.process(root, "apply", draft, expected_result={})
        write = admin.write_bytes_atomic

        def audit_failed(filename):
            assert (root / admin.DATA).read_bytes() != before[admin.DATA]
            raise OSError("audit failed")

        with pytest.raises(OSError, match="audit failed"):
            admin.process(root, "apply", draft, record_receipt=audit_failed)
        assert admin.snapshot(root) == before

        def interrupted(path, data):
            if path == root / admin.DATA:
                assert (root / admin.CENTRAL).read_bytes() != before[admin.CENTRAL]
                raise OSError("interrupted")
            write(path, data)

        monkeypatch.setattr(admin, "write_bytes_atomic", interrupted)
        with pytest.raises(OSError, match="interrupted"):
            admin.process(root, "apply", draft)
        assert admin.snapshot(root) == before
        assert not (root / ".scrape/term20-history/publish.lock").exists()
