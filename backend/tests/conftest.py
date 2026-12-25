"""Historical conflict fixture kept independent from production corrections."""
import json

import pytest

from app.services.central import DATASET


@pytest.fixture
def disputed_data():
    data = json.loads(DATASET.read_bytes())
    row = next(m for m in data["temporal"]["mandates"] if m["id"] == "cc:20:3:12")
    assert row.pop("officer_id") == 836
    row.pop("profile_evidence")
    row["binding_conflict"] = {"before": 836, "after": 825, "review": "test: candidate mismatch"}
    return data
