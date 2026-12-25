import test from "node:test";
import assert from "node:assert/strict";
import { buildTrajectory } from "../src/utils/trajectory.ts";

function span(id, region_code, region_name, start_date, end_date, title, tenure_id) {
  return { ...id, region_code, region_name, start_date, end_date, title, tenure_id: tenure_id ?? id };
}

function career(lanes) {
  return { lanes: lanes.map((spans, index) => ({ key: String(index), label: "", full_label: "", order: index, spans })) };
}

test("trajectory keeps region order and merges same-region adjacent appointments", () => {
  const result = buildTrajectory(career([[
    { tenure_id: 2, region_code: "310000", region_name: "上海市", start_date: "2018-01-01", end_date: "2020-12-31", title: "上海市市长" },
    { tenure_id: 1, region_code: "440000", region_name: "广东省", start_date: "2012-01-01", end_date: "2017-12-31", title: "广东省委书记" },
    { tenure_id: 3, region_code: "310000", region_name: "上海市", start_date: "2021-01-01", end_date: null, title: "上海市委书记" },
  ]]));
  assert.deepEqual(result.stops.map((stop) => stop.region_code), ["440000", "310000"]);
  assert.deepEqual(result.stops[1].titles, ["上海市市长", "上海市委书记"]);
  assert.equal(result.stops[1].start_date, "2018-01-01");
  assert.equal(result.cross_province, 1);
  assert.equal(result.transitions, 1);
});

test("trajectory marks central interludes and handles empty careers", () => {
  const result = buildTrajectory(career([[
    { tenure_id: 1, region_code: "110000", region_name: "北京市", start_date: "2016-01-01", end_date: "2020-01-01", title: "北京市委书记" },
    { tenure_id: 2, region_code: null, region_name: null, start_date: "2021-01-01", end_date: "2022-01-01", title: "部长" },
    { tenure_id: 3, region_code: "110000", region_name: "北京市", start_date: "2023-01-01", end_date: null, title: "北京市委书记" },
  ]]));
  assert.equal(result.stops.length, 3);
  assert.equal(result.stops[1].region_name, "中央机构");
  assert.equal(result.stops[1].region_code, null);
  assert.equal(result.central_entries, 1);
  assert.equal(result.cross_province, 0);
  const empty = buildTrajectory(career([]));
  assert.deepEqual(empty, { stops: [], transitions: 0, cross_province: 0, central_entries: 0 });
});
