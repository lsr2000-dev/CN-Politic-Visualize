"""Hypothetical changes on an isolated copy, never published as historical facts."""
import json

import pytest

from app.services.central import DATASET
from app.temporal.model import validate
from app.temporal.query import TemporalIndex

A = "party:general_secretary"
B = "party:secretariat"
D = "2024-03-01"


@pytest.fixture()
def data():
    return json.loads(DATASET.read_bytes())


def index(data):
    validate(data, json.loads(DATASET.with_name("vocabulary.json").read_bytes())["ranks"])
    return TemporalIndex(data)


def post(key, day=D, **fields):
    return dict(id=key, effective_on=day, position_id=140, source_id=1, fields=fields)


def change(kind, day, **fields):
    return dict(id=kind, kind=kind, organization_id=A, effective_on=day, source_id=1, fields=fields)


def test_transfer_return_and_rename_keep_one_tenure(data):
    data["temporal"]["position_changes"] = [
        post("move", organization_id=B, title="测试一", rank_level="ministerial"),
        post("rename", "2024-04-01", title="测试二"),
        post("return", "2024-05-01", organization_id=A)]
    idx = index(data)
    uid = idx.posts[140]["position_uid"]
    v = idx.position(uid, D)
    assert v["version"]["rank_level"] == "ministerial"
    assert v["versions"][0]["end_date"] == "2024-02-29"
    assert v["title"] == "测试一"
    assert len({r["seat_id"] for r in v["versions"]}) == 1
    for day, owner in [("2024-02-29", A), (D, B), ("2024-04-01", B), ("2024-05-01", A)]:
        for org in (A, B):
            result = idx.organization(org, day)
            assert (644 in result["active_tenure_ids"]) == (owner == org)
            assert (uid in result["active_positions"]) == (owner == org)
            assert sum(t["id"] == 644 for t in result["tenures"]) == 1
        row, = [t for t in idx.officer(333, day)["tenures"] if t["id"] == 644]
        assert row["organization_id"] == owner
        assert len(row["position_versions"]) == 4


def test_lifecycle_separate_milestones_and_restore(data):
    model = data["temporal"]
    model["organization_changes"] = [
        change("approval", "2023-01-01"), change("establish", "2023-02-01"),
        change("inauguration", "2023-02-02"), change("begin_operations", "2023-02-03"),
        change("revision", D, name="测试名称", aliases=["测试别称"]),
        change("abolish", "2024-05-01"), change("restore", "2024-09-01")]
    model["successions"] = [dict(id="split", kind="split", from_org=A, to_org=B, scope="测试",
                                 source_id=1, effective_on="2024-05-01")]
    idx = index(data)
    assert idx.organization(A, "2023-01-31")["status"] == "future"
    assert idx.organization(A, "2023-02-01")["status"] == "active"
    assert idx.organization(A, D)["organization"]["name"] == "测试名称"
    assert len(idx.organization(A, D)["versions"]) == 3
    assert not idx.organization(B, D)["successions"]
    assert idx.organization(B, "2024-05-01")["successions"][0]["kind"] == "split"
    assert idx.organization(A, "2024-05-01")["status"] == "ended"
    later = idx.organization(A, "2024-09-01")
    assert later["status"] == "active" and 644 not in later["active_tenure_ids"]
    model["position_changes"] = [dict(post("end", "2024-05-01"), kind="abolish"),
                                 dict(post("again", "2024-09-01"), kind="restore")]
    assert 644 in index(data).organization(A, "2024-09-01")["active_tenure_ids"]


@pytest.mark.parametrize("changes", [
    [post("a", organization_id="absent")], [post("a", position_uid="replacement")],
    [post("a", rank_level="invalid")], [post("a", title="a"), post("b", title="b")],
    [dict(post("a"), kind="restore")],
])
def test_reject_invalid_history(data, changes):
    data["temporal"]["position_changes"] = changes
    with pytest.raises(ValueError):
        index(data)


def test_hidden_transfer(data):
    data["temporal"]["position_changes"] = [
        dict(post("delay", "2023-10-15", organization_id=B), position_id=169, source_id=117)]
    idx = index(data)
    uid = idx.posts[169]["position_uid"]
    early = idx.at_publication("2023-10-23").position(uid, "2023-10-15")
    assert early["version"] is None and not early["changes"]
    late = idx.at_publication("2023-10-24").position(uid, "2023-10-15")
    assert late["version"]["organization_id"] == B
