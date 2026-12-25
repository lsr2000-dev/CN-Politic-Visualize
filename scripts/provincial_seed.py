"""Provincial term-20 crosswalk. Columns refer to registered position IDs, never titles."""
# Code, party committee, people's government, standing committee, CPPCC.
PROVINCES = (
    ("110000", 1, 2, 88, 89), ("120000", 3, 4, 90, 91),
    ("130000", 5, 6, 92, 93), ("140000", 7, 8, 94, 95),
    ("150000", 9, 10, 96, 97), ("210000", 11, 12, 13, 98),
    ("220000", 14, 15, 99, 100), ("230000", 16, 17, 101, 102),
    ("310000", 18, 19, 20, 21), ("320000", 22, 23, 103, 104),
    ("330000", 24, 25, 26, 27), ("340000", 28, 29, 105, 30),
    ("350000", 31, 32, 106, 107), ("360000", 33, 34, 108, 109),
    ("370000", 35, 36, 110, 111), ("410000", 37, 38, 112, 113),
    ("420000", 39, 40, 114, 115), ("430000", 41, 42, 116, 117),
    ("440000", 43, 44, 45, 46), ("450000", 47, 48, 118, 119),
    ("460000", 49, 50, 120, 121), ("500000", 51, 52, 53, 54),
    ("510000", 55, 56, 122, 123), ("520000", 57, 58, 124, 125),
    ("530000", 59, 60, 126, 127), ("540000", 61, 62, 128, 139),
    ("610000", 63, 64, 129, 130), ("620000", 65, 66, 131, 132),
    ("630000", 67, 68, 133, 134), ("640000", 69, 70, 135, 136),
    ("650000", 71, 72, 137, 138),
)
BODIES = (
    ("party", "party_secretary", "中国共产党{}委员会", "{}党委"),
    ("government", "governor", "{}人民政府", "{}政府"),
    ("congress", "congress_chair", "{}人民代表大会常务委员会", "{}人大常委会"),
    ("cppcc", "cppcc_chair", "中国人民政治协商会议{}委员会", "{}政协"),
)


def provincial_registry(data):
    regions = {r["code"]: r["name"] for r in data["regions"]}
    posts = {r["id"]: r for r in data["positions"]}
    organizations, bindings = [], {}
    for region, *ids in PROVINCES:
        name = regions[region]
        for pid, (team, seat, full, short) in zip(ids, BODIES, strict=True):
            p = posts[pid]
            if (pid in bindings or p["position_uid"] != f"{region}:{seat}"
                    or p["category"] != team or p["region_code"] != region):
                raise ValueError(f"Provincial seat mismatch: {region}, {pid}")
            oid = f"province:{region}:{team}"
            bindings[pid] = oid
            organizations.append({
                "id": oid, "scope": "province", "region_code": region, "team": team,
                "name": full.format(name), "short_name": short.format(name), "aliases": [],
                "institution_type": f"provincial_{team}", "institution_rank": None,
                "valid_from": None, "valid_to": None, "parent_id": None,
                "verification_status": "provisional", "source_id": 1,
            })
    return organizations, bindings
