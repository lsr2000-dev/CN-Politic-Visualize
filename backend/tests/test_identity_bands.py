"""Party identities are continuous bands, not office rows; vacancies stay explicit."""
import json
from datetime import date

from fastapi.testclient import TestClient

from app.core.cache import CacheLayer
from app.core.config import Settings
from app.main import app
from app.repositories.json_repo import JsonRepository
from app.services.central import DATASET
from app.services.dossier import dossier
from app.services.query import QueryService
from app.temporal.identities import is_identity_tenure
from app.temporal.membership import END
from app.temporal.model import validate
from app.temporal.query import TemporalIndex


def service():
    settings = Settings(data_mode="json", environment="test", redis_url=None)
    return QueryService(JsonRepository(DATASET), CacheLayer(settings), settings)


def test_identity_bands_merge_terms_and_remove_identity_offices():
    index = TemporalIndex(json.loads(DATASET.read_bytes()))
    view = dossier(index, 333, END)
    assert not [row for row in view["rows"] if row["kind"] in ("identity", "membership")]
    assert not [row for row in view["rows"]
                if row["kind"] == "tenure" and row["seat_id"] and "politburo" in row["seat_id"]]
    # 中央书记处书记是职务，不再作为党内身份色带过滤，仍在个人履历中作为职务展示。
    secretary_view = dossier(index, 2, END)
    assert any(row["kind"] == "tenure" and "secretariat" in row["seat_id"]
               for row in secretary_view["rows"])
    bands = {band["role"]: band for band in view["identity_bands"]}
    standing = bands["politburo_standing"]
    assert standing["start_date"] == "2012-11-08" and standing["end_date"] is None
    assert standing["merged"] and len(standing["record_ids"]) == 4
    assert standing["term_labels"] == ["十七届", "十八届", "十九届", "二十届"]
    assert standing["status"] == "active" and standing["bounds"][0] == "2012-11-08"
    assert standing["track"] == "central_party" and standing["track_label"] == "中央党内身份"
    assert bands["member"]["kind"] == "membership" and bands["member"]["role"] == "member"
    assert any(band["role"] == "politburo_member" for band in view["identity_bands"])
    assert not {"secretariat_member", "discipline_secretary"} & set(bands)

    profile = service().officer_profile(333, date.fromisoformat("2026-10-29"))
    titles = {item["title"] for item in profile["current"]}
    assert "中央政治局常委" not in titles and "中央政治局委员" not in titles
    assert "中央委员会总书记" in titles
    assert {band["role"] for band in profile["identity_bands"]} >= {
        "politburo_standing", "politburo_member", "member"
    }
    # 书记处书记作为职务保留在个人档案的当前职务。
    secretary = service().officer_profile(2, date.fromisoformat("2026-10-29"))
    assert "中央书记处书记" in {item["title"] for item in secretary["current"]}
    assert not {"secretariat_member", "discipline_secretary"} & {
        band["role"] for band in secretary["identity_bands"]
    }

    career = service().career(333)[0]
    assert not [span for lane in career["lanes"] for span in lane["spans"]
                if "politburo" in span["seat_key"]]
    assert any("secretariat" in span["seat_key"] for lane in career["lanes"] for span in lane["spans"])
    assert career["identity_bands"]
    for row in view["rows"]:
        if row["kind"] == "tenure" and row["status"] == "active":
            assert row["duration_days"] > 0


def test_future_local_committee_memberships_render_as_generic_bands():
    data = json.loads(DATASET.read_bytes())
    model = data["temporal"]
    model["committee_terms"] = [
        *model.get("committee_terms", []),
        {"id": "test:local", "organization_id": "province:110000:party", "ordinal": 1,
         "start_date": "2023-01-01", "source_id": 2, "locator": "test"},
    ]
    model["committee_actions"] = [
        *model.get("committee_actions", []),
        {"id": "test:local:1.elect", "term_id": "test:local", "mandate_id": "test:local:1",
         "kind": "elect", "role": "member", "effective_on": "2023-01-01",
         "source_id": 2, "locator": "test", "officer_id": 364},
    ]
    validate(data)
    index = TemporalIndex(data)
    bands = dossier(index, 364, "2023-06-01")["identity_bands"]
    local = next(band for band in bands if band["organization_id"] == "province:110000:party")
    assert local["kind"] == "membership" and local["role"] == "member"
    assert "北京市委员会" in local["label"] and "第1届" in local["label"]
    assert local["track"] == "local_party:province:110000:party"
    assert "地方党委" in local["track_label"]
    assert local["bounds"][0] == "2023-01-01" and local["end_state"] == "open"

    # 纪委委员作为党内身份（中央纪委），与党委委员分开建模。
    data["temporal"]["committee_terms"].append(
        {"id": "test:discipline", "organization_id": "party:discipline", "ordinal": 1,
         "start_date": "2023-01-01", "source_id": 2, "locator": "test"})
    data["temporal"]["committee_actions"].append(
        {"id": "test:discipline:1.elect", "term_id": "test:discipline",
         "mandate_id": "test:discipline:1", "kind": "elect", "role": "member",
         "effective_on": "2023-01-01", "source_id": 2, "locator": "test",
         "officer_id": 364})
    validate(data)
    index = TemporalIndex(data)
    bands = dossier(index, 364, "2023-06-01")["identity_bands"]
    discipline = next(band for band in bands if band["organization_id"] == "party:discipline")
    assert discipline["track"] == "central_discipline"
    assert "中央纪委委员" in discipline["label"]
    assert discipline["track_label"] == "中央纪委身份"


def test_vacant_seat_is_explicit_and_identity_tenures_are_detected():
    detail = service().seat_history("140000", "governor", date(2025, 4, 24))[0]
    assert detail["vacant"] is True and detail["incumbent"] is None and detail["spans"]
    assert service().seat_history("140000", "governor", date(2026, 12, 24))[0]["vacant"] is False

    client = TestClient(app)
    graph = client.get("/api/v1/temporal/organization-graph",
                       params={"as_of": END}).json()
    # 中央军委不进入党中央的权责关系图，避免与省级地方委员会并列。
    assert not any(edge["from_org"] == "party:central_committee"
                   and edge["to_org"] == "other:military" for edge in graph["relations"])
    node = next(item for item in graph["nodes"] if item["id"] == "other:military")
    assert node["team"] == "military"
    assert next(item for item in graph["nodes"]
                if item["id"] == "province:110000:party")["team"] is None
    assert is_identity_tenure({"position_id": 141}, TemporalIndex(json.loads(DATASET.read_bytes())))
    assert not is_identity_tenure({"position_id": 143}, TemporalIndex(json.loads(DATASET.read_bytes())))

    # 中央军委在党中央组织序列中作为中央委员会下设军事机关展示。
    party = client.get("/api/v1/central/org", params={"team": "party", "date": END}).json()
    by_id = {item["id"]: item for item in party["institutions"]}
    assert by_id["other:military"]["parent_id"] == "party:central_committee"
    # 统一机构详情契约也把军委列为中央委员会的下属机构。
    unified = client.get("/api/v1/institutions/central/party:central_committee",
                         params={"date": END}).json()
    assert any(child["id"] == "other:military" for child in unified["children"])
