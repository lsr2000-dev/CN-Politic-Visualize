import test from "node:test";
import assert from "node:assert/strict";
import { careerWindow, decades, intersects, inTab, group, period, rowKey, scale } from "../src/utils/dossier.ts";
import { formatTenureDuration } from "../src/utils/format.ts";
import { identityTracks } from "../src/utils/identityTimeline.ts";

const axis = scale({coverage_start:"2024-02-28", coverage_end:"2024-03-02"}, "2024-02-29");
const appointment = {
  kind: "tenure", record_id: 1, title: "示例", rank: "test",
  start_date: "2024-02-29", end_date: "2024-03-01", end_state: "bounded",
  bounds: ["2024-02-29", "2024-02-29", "2024-03-01", "2024-03-01"],
};

test("inclusive dates, leap day, and one-day events", () => {
  const layout = axis.bar(appointment);
  assert.equal(layout.left, 25);
  assert.equal(layout.width, 50);
  assert.equal(layout.solidWidth, 50);
  assert.equal(axis.cursor, 37.5);
  const event = { ...appointment, kind:"event", bounds: Array(4).fill("2024-02-29") };
  assert.equal(axis.bar(event).width, 25);
  assert.equal(period(event), "2024-02-29");
});

test("clip geometry without changing dates or asserting a definite end", () => {
  const uncertain = { ...appointment, start_date: "2024-02-01", start_precision: "month",
    end_date: null, end_state:"unknown", bounds:["2024-02-01","2024-02-29",null,null] };
  assert.equal(axis.bar(uncertain).left, 0);
  assert.equal(axis.bar(uncertain).solidWidth, 0);
  assert.equal(axis.bar(uncertain).uncertain, true);
  assert.equal(period(uncertain), "2024-02 — 结束待核");
  const open = { ...uncertain, end_state:"open" };
  assert.equal(axis.bar(open).solidWidth, 75);
  assert.equal(axis.bar({...open, kind:"membership"}).solidWidth, 25);
  assert.equal(period({...open, kind:"membership"}), "2024-02 — 截至观察日");
});

test("parallel titles and successive roles keep independent keys and category filters", () => {
  assert.notEqual(rowKey(appointment), rowKey({...appointment, record_id:2}));
  const role = {...appointment, kind:"membership", record_id:"cc:20:2:1", role:"alternate"};
  assert.notEqual(rowKey(role), rowKey({...role, role:"member", start_date:"2024-03-01"}));
  assert.ok(inTab(appointment, "rank") && inTab(appointment, "tenure"));
  assert.equal(group({...appointment, kind:"resume", resume_kind:"personal_rank"}), "rank");
  assert.equal(group({...appointment, kind:"resume", resume_kind:"education"}), "resume");
  assert.equal(group({...appointment, kind:"identity"}), "membership");
});

test("a career can predate 1970 and keeps original dates across decade boundaries", () => {
  const scope = { coverage_start:"2022-10-23", coverage_end:"2026-10-29" };
  const early = { ...appointment, kind:"resume", resume_kind:"work", start_date:"1963-01-01",
    start_precision:"year", end_date:"1971-12-31", end_precision:"year",
    bounds:["1963-01-01","1963-12-31","1971-01-01","1971-12-31"] };
  const study = { ...early, resume_kind:"education", start_date:"1978-09-01", start_precision:"month",
    end_date:"1982-07-31", end_precision:"month", bounds:["1978-09-01","1978-09-30","1982-07-01","1982-07-31"] };
  const range = careerWindow([appointment, study, early], scope);
  assert.equal(range.coverage_start, "1963-01-01");
  const [sixties, seventies, eighties] = decades(range);
  const day = scope.coverage_end;
  assert.ok(!intersects(study, sixties, day) && intersects(study, seventies, day) && intersects(study, eighties, day));
  assert.equal(intersects(appointment, seventies, day), false);
  assert.equal(period(study), "1978-09 — 1982-07");
  assert.equal(period(early), "1963 — 1971");
  const zoom = scale(seventies, day);
  assert.equal(zoom.ticks[0].year, 1970);
  assert.equal(zoom.showCursor, false);
  assert.ok(zoom.bar(study).width > 10 && zoom.bar(study).width < 15);
  assert.ok(scale(range, day).bar(early).width > 0);
  for (const width of [145, 430]) {
    const ticks = scale(range, day, width).ticks;
    assert.ok(ticks.length > 0);
    assert.ok(ticks.slice(1).every((tick, i) => (tick.left - ticks[i].left) * width / 100 > 39));
  }
});

test("tenure durations use compact year and month notation", () => {
  assert.equal(formatTenureDuration(396), "1年1个月");
  assert.equal(formatTenureDuration(365 * 3 + 61), "3年2个月");
  assert.equal(formatTenureDuration(365), "1年");
  assert.equal(formatTenureDuration(20), "20天");
});

test("identity bands collapse into one segmented timeline and split local identity", () => {
  const band = (role, role_label, organization_id, start_date, end_date, track = "central_party") => ({
    source: "identity", kind: "identity", band_id: `${role}:${start_date}`, record_id: start_date,
    record_ids: [start_date], label: role_label, title: role_label, role, role_label,
    base_label: role_label, organization_id, term_labels: [], terms: [], start_date, end_date,
    bounds: [start_date, start_date, end_date, end_date], end_state: end_date ? "bounded" : "open",
    status: "active", track, track_label: track === "central_party" ? "中央党内身份" : "地方", refs: [], fields: {},
  });
  const bands = [
    band("member", "中央委员", "party:central_committee", "2012-11-15", null),
    band("politburo_member", "中央政治局委员", "party:politburo", "2017-10-25", null),
    band("politburo_standing", "中央政治局常委", "party:politburo_standing", "2022-10-23", null),
    band("member", "委员", "province:110000:party", "2017-06-01", null, "local_party:province:110000:party"),
  ];
  const tracks = identityTracks(bands);
  assert.equal(tracks.length, 2);
  assert.equal(tracks[0].key, "central_party");
  assert.deepEqual(tracks[0].segments.map(s => s.role), ["member", "politburo_member", "politburo_standing"]);
  assert.equal(tracks[0].segments[0].end_date, "2017-10-24");
  assert.equal(tracks[0].segments[1].end_date, "2022-10-22");
  assert.equal(tracks[0].segments[2].end_date, null);
  assert.equal(tracks[1].key, "local_party:province:110000:party");
  assert.equal(tracks[1].segments[0].label, "委员");
});

test("work includes appointments and assignments, with separate study and other entries", () => {
  assert.ok(inTab(appointment, "work"));
  for (const resume_kind of ["work","secondment","temporary_assignment","education","training","other"]) {
    const row = { kind:"resume", resume_kind };
    assert.equal(inTab(row, "work"), ["work","secondment","temporary_assignment"].includes(resume_kind));
    assert.equal(inTab(row, "study"), ["education","training"].includes(resume_kind));
    assert.equal(inTab(row, "resume"), resume_kind === "other");
    assert.equal(inTab(row, "tenure"), false);
  }
});
