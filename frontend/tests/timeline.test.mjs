import test from "node:test";
import assert from "node:assert/strict";
import { shiftTimelineDate } from "../src/utils/timeline.ts";

const start = "2012-11-08";
const end = "2026-12-24";

test("timeline steps by day, month and year within the navigable range", () => {
  assert.equal(shiftTimelineDate("2026-10-29", "day", 1, start, end), "2026-10-30");
  assert.equal(shiftTimelineDate("2026-10-29", "day", -1, start, end), "2026-10-28");
  assert.equal(shiftTimelineDate("2026-10-29", "month", 1, start, end), "2026-11-29");
  assert.equal(shiftTimelineDate("2026-10-29", "month", -1, start, end), "2026-09-29");
  assert.equal(shiftTimelineDate("2026-10-29", "year", -1, start, end), "2025-10-29");
  assert.equal(shiftTimelineDate("2026-10-29", "year", 1, start, end), end);
});

test("timeline steps clamp at the coverage boundaries", () => {
  assert.equal(shiftTimelineDate(start, "day", -1, start, end), start);
  assert.equal(shiftTimelineDate(start, "month", -1, start, end), start);
  assert.equal(shiftTimelineDate(start, "year", -1, start, end), start);
  assert.equal(shiftTimelineDate(end, "day", 1, start, end), end);
  assert.equal(shiftTimelineDate(end, "month", 1, start, end), end);
  assert.equal(shiftTimelineDate("2026-03-31", "month", 1, start, end), "2026-04-30");
});
