"""Runtime cc:18/cc:19 committee terms and cross-term read paths."""
import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET
from app.services.committee_evolution import committee_evolution
from app.temporal.membership import END, TERM_COVERAGE_START, TERM_ID
from app.temporal.model import validate
from app.temporal.query import TemporalIndex

client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))


@pytest.fixture(scope="module")
def data():
    return json.loads(DATASET.read_bytes())


@pytest.fixture(scope="module")
def index(data):
    return TemporalIndex(data)


def test_runtime_contains_cc18_and_cc19_terms(data):
    model = data["temporal"]
    assert model["coverage_start"] == TERM_COVERAGE_START
    assert [t["id"] for t in model["committee_terms"]] == ["cc:18", "cc:19"]
    assert len(model["committee_actions"]) == 821
    validate(data)


def test_three_term_counts_and_conservation(index):
    expected = {
        ("cc:18", "2013-11-12"): (205, 171, 0, 5),
        ("cc:18", "2017-10-24"): (205, 135, 36, 5),
        ("cc:19", "2018-02-28"): (204, 172, 0, 6),
        ("cc:19", "2022-10-22"): (204, 163, 9, 6),
        ("cc:20", "2022-10-23"): (205, 171, 0, 0),
    }
    for (term_id, day), (member, alternate, departed, unresolved) in expected.items():
        view = index.committee(day, term_id)
        counts = view["counts"]
        assert (counts["member"], counts["alternate"], counts["departed"], counts.get("unresolved", 0)) == (
            member, alternate, departed, unresolved
        )
        assert len(view["mandates"]) == 376


def test_cross_term_officer_and_evolution(index):
    early = index.officer(333, "2013-11-12")["memberships"]
    assert [(m["term_id"], m["role"], m["status"]) for m in early] == [("cc:18", "member", "active")]
    later = index.officer(333, "2026-12-24")["memberships"]
    assert {(m["term_id"], m["status"]) for m in later} >= {
        ("cc:20", "active"), ("cc:18", "term_ended"), ("cc:19", "term_ended")
    }
    evolved = committee_evolution(index, "2013-11-12", "cc:18")
    assert evolved["groups"]["initial"] == {"member": 205, "alternate": 171}
    assert evolved["groups"]["current"] == {"member": 205, "alternate": 171}
    assert len(evolved["mandates"]) == 376
    # transitions become visible only on/after their effective day
    before = committee_evolution(index, "2013-11-11", "cc:18")
    assert before["groups"]["current"] == {"member": 205, "alternate": 171}
    jan = committee_evolution(index, "2014-10-23", "cc:18")
    assert jan["timeline"][-1]["after"]["member"] == 205


def test_publication_cutoff_hides_upcoming_term(index):
    assert "cc:18" not in index.at_publication("2012-11-14").committees
    visible = index.at_publication("2012-11-15")
    assert "cc:18" in visible.committees
    assert visible.officer(333, "2013-11-12")["memberships"][0]["term_id"] == "cc:18"


def test_http_cross_term_windows():
    def get(path, **params):
        return client.get(path, params=params)

    assert get("/api/v1/temporal/committee", as_of="2013-11-12", term_id="cc:18").status_code == 200
    assert get("/api/v1/temporal/committee", as_of="2013-11-12", term_id="cc:19").status_code == 422
    assert get("/api/v1/temporal/committee", as_of="2022-10-22").status_code == 422
    assert get("/api/v1/temporal/committee/evolution", as_of="2018-02-28", term_id="cc:19").status_code == 200
    assert get("/api/v1/temporal/officers/333", as_of="2013-11-12").status_code == 200
    assert get("/api/v1/temporal/officers/333", as_of="2012-11-14").status_code == 422
    assert get("/api/v1/temporal/officers/333/dossier", as_of="2013-11-12").status_code == 200
