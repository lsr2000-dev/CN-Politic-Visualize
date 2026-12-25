"""Consistency between the complete graph and the existing temporal readers."""
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.central import DATASET
from app.services.organization_graph import organization_graph
from app.temporal.membership import START, END
from app.temporal.model import validate
from app.temporal.query import TemporalIndex


@pytest.fixture
def data():
    return json.loads(DATASET.read_bytes())


def test_entire_graph_reconciles_with_both_endpoints_and_appointments(data):
    idx = TemporalIndex(data)
    for day in (START, "2023-10-24", END):
        graph = organization_graph(idx, day)
        assert graph["entry_points"] == {
            "party": "party:central_committee", "congress": "congress:npc",
            "government": "government:state_council", "cppcc": "cppcc:committee",
        }
        for oid in graph["entry_points"].values():
            assert any(e["from_org"] == oid for e in graph["navigation"])
        assert {n["id"] for n in graph["nodes"]} == idx.orgs.keys()
        assert {s["id"] for s in graph["sources"]} == {e["source_id"] for e in graph["relations"]}
        for node in graph["nodes"]:
            oid = node["id"]
            local = idx.relations(oid, day)
            for layer in ("navigation", "relations"):
                assert [e for e in graph[layer] if oid in (e["from_org"], e["to_org"])] == local[layer]
            if node["directory_only"]:
                assert not node["assignments"] and not local["relations"]
            else:
                details = idx.organization(oid, day)
                assert details["status"] == node["status"]
                assert sorted(t["tenure_id"] for t in node["assignments"]) == sorted(details["active_tenure_ids"])


def test_graph_contract_and_publication_cutoff():
    client = TestClient(app)
    url = "/api/v1/temporal/organization-graph"
    snapshot = client.get(url, params={"as_of": END}).json()
    params = {"as_of": END, "dataset_version": snapshot["dataset_version"]}
    before = client.get(url, params={**params, "known_at": "2023-10-24"}).json()
    after = client.get(url, params={**params, "known_at": "2023-10-25"}).json()
    assert not any(e["to_org"] == "government:data" for e in before["relations"])
    assert any(e["to_org"] == "government:data" for e in after["relations"])
    assert not before["navigation"]
    assert not before["entry_points"]
    assert all(s["published_at"] <= "2023-10-24" for s in before["sources"])
    assert not any(a["officer_name"] for n in before["nodes"] for a in n["assignments"])
    assert client.get(url, params={"as_of": END, "dataset_version": "old"}).status_code == 409
    assert client.get(url, params={"as_of": "2015-11-23"}).status_code == 422


def edge(key, kind="hosted_by", **kwargs):
    return {"id": key, "kind": kind, "from_org": "party:secretariat", "to_org": "party:general_secretary",
            "start_date": "2024-02-29", "end_date": "2024-03-01", "scope": "测试职能",
            "source_id": 1, "verified": False, **kwargs}


def test_parallel_assignments_and_inclusive_boundaries(data):
    model = data["temporal"]
    model["organization_relations"] = [edge("a"), edge("b", "leadership"),
                                       edge("c", "guidance"), edge("d", scope="另一职能")]
    model["organization_changes"] = [dict(id="rename", organization_id="party:secretariat",
                                          effective_on="2024-03-01", fields={"name": "测试更名"}, source_id=1)]
    validate(data)
    idx = TemporalIndex(data)
    for day in ("2024-02-28", "2024-02-29", "2024-03-01", "2024-03-02"):
        graph = organization_graph(idx, day)
        assert len(graph["relations"]) == (4 if "2024-02-29" <= day <= "2024-03-01" else 0)
        node = next(n for n in graph["nodes"] if n["id"] == "party:secretariat")
        assert (node["name"] == "测试更名") == (day >= "2024-03-01")


@pytest.mark.parametrize("extra, message", [
    (edge("duplicate", scope=" 测试职能 "), "duplicate relationship period"),
    (edge("empty", scope=" "), "invalid organizational edge"),
    (edge("unsupported", "leadership", verified=True, locator="test"), "unverified source"),
    (edge("reversed", start_date="2024-03-02"), "outside pilot"),
])
def test_reject_invalid_graph_data(data, extra, message):
    data["temporal"]["organization_relations"] = [edge("base"), extra]
    with pytest.raises(ValueError, match=message):
        validate(data)


def test_abolition_and_hierarchy_cycles(data):
    model = data["temporal"]
    a = edge("a", "administrative_parent")
    model["organization_relations"] = [a, edge("b", "administrative_parent",
                                             from_org=a["to_org"], to_org=a["from_org"])]
    with pytest.raises(ValueError, match="cycle"):
        validate(data)
    model["organization_relations"] = [a]
    model["organization_changes"] = [dict(id="stop", organization_id=a["to_org"], kind="abolish",
                                          effective_on="2024-03-01", source_id=1)]
    with pytest.raises(ValueError, match="lifetime"):
        validate(data)
    a["end_date"] = "2024-02-29"
    validate(data)
    assert not organization_graph(TemporalIndex(data), "2024-03-01")["relations"]
