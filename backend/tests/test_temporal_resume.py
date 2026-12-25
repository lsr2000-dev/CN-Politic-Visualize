"""All extra biographical entries here are isolated fictional fixtures."""
from copy import deepcopy
import json

import pytest

from app.services.central import DATASET
from app.temporal.model import validate
from app.temporal.query import TemporalIndex


@pytest.fixture
def data():
    return json.loads(DATASET.read_bytes())


def entry(key, kind="work", **fields):
    return {"id": key, "kind": kind, "source_id": 1, "officer_id": 364,
            "start_date": "2023-03-12", "end_date": "2023-10-23",
            "reported_text": "虚构示例：两段任职，另有未定位经历", **fields}


def test_parallel_experiences_with_one_to_many_and_many_to_one_references(data):
    data["temporal"]["resume_entries"] = [
        entry("whole", tenure_ids=[1845, 952], mapping="full"),
        entry("part", tenure_ids=[1845], mapping="partial", unmapped_text="另有未定位经历"),
        entry("study", "education", in_service=True, school="测试学校", program="测试专业",
              education_level="测试学历", degree="测试学位", start_precision="month"),
        entry("training", "training", end_date=None, end_state="unknown"),
        entry("secondment", "secondment", start_date=None),
        entry("assignment", "temporary_assignment"),
        entry("grade", "personal_rank", rank_system="test", rank_code="ministerial"),
    ]
    validate(data, json.loads(DATASET.with_name("vocabulary.json").read_bytes())["ranks"])
    idx = TemporalIndex(data)
    result = idx.officer(364, "2023-03-15")
    items = result["timeline"]
    appointments = {r["record_id"]: r for r in items if r["kind"] == "tenure"}
    assert len([r for r in items if r["kind"] == "tenure"]) == len(appointments) == 2
    assert appointments[1845]["resume_entry_ids"] == ["part", "whole"]
    assert appointments[952]["resume_entry_ids"] == ["whole"]
    assert len(result["resume_entries"]) == 7
    details = {r["record_id"]: r for r in items if r["kind"] == "resume"}
    assert "whole" not in details and details["part"]["text_field"] == "unmapped_text"
    assert details["study"]["status"] == details["secondment"]["status"] == "uncertain"
    assert details["assignment"]["status"] == details["grade"]["status"] == "active"
    assert details["training"]["status"] == "uncertain"
    assert "membership" in {r["kind"] for r in items}
    assert not idx.at_publication("2026-10-29").officer(364, "2023-03-15")["resume_entries"]


@pytest.mark.parametrize("fields", [
    {"tenure_ids": [1845, 1845], "mapping": "full"},
    {"tenure_ids": [999999], "mapping": "full"},
    {"tenure_ids": [644], "mapping": "full"},
    {"tenure_ids": [952], "mapping": "partial"},
    {"tenure_ids": [952], "mapping": "partial", "unmapped_text": "不是原文"},
    {"tenure_ids": [952], "mapping": "full", "organization_id": "government:data"},
    {"tenure_ids": [952], "mapping": "full", "start_date": "2024-01-01", "end_date": None},
    {"kind": "personal_rank", "rank_code": "unknown", "rank_system": "test"},
    {"kind": "training", "in_service": 1},
    {"kind": "training", "start_date": None, "end_date": None},
    {"kind": "work", "degree": "测试"},
])
def test_invalid_experience_is_rejected(data, fields):
    data["temporal"]["resume_entries"] = [entry("bad", **fields)]
    with pytest.raises(ValueError, match="resume"):
        validate(data)


def test_prior_publication_of_a_paragraph_does_not_reveal_later_appointment_links(data):
    row = entry("early", tenure_ids=[1845], mapping="full", source_id=2)
    data["temporal"]["resume_entries"] = [row]
    before = deepcopy(row)
    idx = TemporalIndex(data)
    early = idx.at_publication("2023-03-11").officer(364, "2023-06-01")
    assert not early["tenures"] and "tenure_ids" not in early["resume_entries"][0]
    assert any(r["kind"] == "resume" for r in early["timeline"])
    late = idx.at_publication("2023-03-12").officer(364, "2023-06-01")
    assert late["resume_entries"][0]["tenure_ids"] == [1845]
    assert not any(r["kind"] == "resume" for r in late["timeline"])
    assert row == before


def test_resume_entry_may_predate_the_map_coverage_window(data):
    data["temporal"]["resume_entries"] = [
        entry("early_career", start_date="1978-08-01", end_date="1982-07-31",
              start_precision="month", end_precision="month",
              reported_text="1978年8月—1982年7月 某单位工作"),
    ]
    validate(data, json.loads(DATASET.with_name("vocabulary.json").read_bytes())["ranks"])
    idx = TemporalIndex(data)
    result = idx.officer(364, "2024-01-01")
    rows = {r["id"]: r for r in result["resume_entries"]}
    assert rows["early_career"]["status"] == "ended"
    timeline = {r["record_id"]: r for r in result["timeline"] if r["kind"] == "resume"}
    assert timeline["early_career"]["start_date"] == "1978-08-01"
    assert timeline["early_career"]["end_date"] == "1982-07-31"
