"""Published IDs, dated evidence, and homonyms after the first BIO-20 review."""
import json

from app.repositories.json_repo import JsonRepository
from app.services.central import DATASET
from app.temporal.query import TemporalIndex


def test_reviewed_owners_keep_tenure_ids_and_handover_dates():
    data = json.loads(DATASET.read_bytes())
    rows = {r["id"]: r for r in data["tenures"]}
    for tid, owner, post, start, end, start_sid, end_sid in (
        (25, 967, 88, "2017-01-20", "2023-01-18", 1372, 1373),
        (26, 246, 88, "2023-01-19", None, 1373, None),
        (1107, 968, 211, "2012-11-08", "2019-05-17", 1, 1375),
        (1374, 968, 294, "2018-03-16", "2023-03-12", 1380, 1381),
        (1375, 86, 294, "2023-03-13", None, 1381, None),
    ):
        row = rows[tid]
        assert (row["officer_id"], row["position_id"]) == (owner, post)
        assert (row["start_date"], row["end_date"]) == (start, end)
        assert (row["source_id"], row.get("end_source_id")) == (start_sid, end_sid)
    assert not rows[1107]["verified"] and rows[1374]["is_concurrent"]
    assert {k for k, t in rows.items() if t["officer_id"] == 292} == {1282}
    assert rows[1282]["verified"] and rows[1282]["source_id"] == 1666
    assert rows[1282]["start_date"] == "2024-04-19"


def test_historical_namesakes_and_unconfirmed_fields_are_separate():
    data = json.loads(DATASET.read_bytes())
    repo = JsonRepository(DATASET)
    for oid, locator, source in [(968, "21:77", 1374), (969, "22:86", 1377)]:
        row, = data["central_memberships"][str(oid)]
        assert row["roster_ref"] == locator
        assert {"source_id": source, "scope": "profile"} in row["evidence"]
    for oid in (292, 796):
        person = repo.get_officer(oid)
        assert person.birth_year is None and person.native_place is None
    assert repo.get_officer(125).birth_year == 1962
    assert repo.get_officer(969).birth_year is None
    assert repo.get_officer(969).native_place == "河南省汝南县"
    assert repo.get_officer(823).birth_year == 1965
    assert not any(oid in data["central_memberships"] for oid in ("292", "823"))


def test_one_promotion_retains_both_published_profiles_but_one_mandate():
    data = json.loads(DATASET.read_bytes())
    idx = TemporalIndex(data)
    owners = {m["id"]: m["officer_id"] for m in data["temporal"]["mandates"]}
    assert len(owners) == len(set(owners.values())) == 376
    assert (owners["cc:20:2:8"], owners["cc:20:2:9"]) == (125, 796)
    assert owners["cc:20:3:12"] == 836 and 825 in idx.people
    assert not idx.officer(825, "2025-10-23")["memberships"]
    for day, role in [("2025-10-22", "alternate"), ("2025-10-23", "member")]:
        row, = idx.officer(836, day)["memberships"]
        assert row["mandate_id"] == "cc:20:3:12" and row["role"] == role
        assert row["profile_evidence"]["source_id"] == 1379

