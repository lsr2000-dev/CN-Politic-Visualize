import test from "node:test";
import assert from "node:assert/strict";
import { containsDate, durationLabel, findPositions, tenureDates } from "../src/utils/organizationHistory.ts";

test("history keeps same-title seats and full rosters when filtering", () => {
  const posts = ["a", "b"].map((id, i) => ({
    title: "岗位", position_uid: id, seat_id: id,
    versions: [{ title: "先前名称" }],
    tenures: [{ officer_name: "同名", tenure_id: i + 12 }, { officer_name: "其他", tenure_id: i + 32 }],
  }));
  assert.deepEqual(findPositions(posts, "同名"), posts);
  assert.deepEqual(findPositions(posts, "先前名称"), posts);
  assert.deepEqual(findPositions(posts, "13"), [posts[1]]);
  assert.deepEqual(findPositions(posts, "a"), [posts[0]]);
});

test("specified ends stay intact before a person arrives and on the final day", () => {
  const t = { start_date:"2024-02-29", end_date:"2024-03-01", duration:[0,0] };
  assert.equal(tenureDates(t), "2024-02-29 — 2024-03-01");
  assert.equal(durationLabel(t), "");
  assert.equal(containsDate(t, "2024-02-28"), false);
  assert.equal(containsDate(t, t.start_date), true);
  assert.equal(containsDate(t, t.end_date), true);
  assert.equal(containsDate(t, "2024-03-02"), false);
  assert.equal(durationLabel({ ...t, duration:[1,1] }), "1 天");
});

test("uncertain and open boundaries remain distinct", () => {
  const t = { start_date:"2023-01-01", start_precision:"month", end_date:null };
  assert.equal(tenureDates(t), "2023-01 — 至今");
  assert.equal(tenureDates({...t, end_state:"unknown"}), "2023-01 — 结束待核");
  assert.equal(durationLabel({...t, duration:[1,31]}), "1–31 天");
  assert.equal(durationLabel({...t, duration:null}), "时长待核");
});
