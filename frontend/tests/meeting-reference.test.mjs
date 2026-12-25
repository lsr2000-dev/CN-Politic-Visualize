import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import {
  filterMeetings,
  formatDateRange,
  groupMeetingsByTerm,
  kindLabel,
  termLabel,
  termYearRange,
} from "../src/utils/meetingReference.ts";

const dataset = JSON.parse(
  readFileSync(new URL("../public/data/party-meetings.json", import.meta.url), "utf8"),
);

test("meeting reference dataset is continuous from 8th term to 20th term", () => {
  assert.equal(dataset.counts.total, 260);
  assert.equal(dataset.counts.congresses, 14);
  assert.equal(dataset.counts.plenums, 87);
  assert.equal(dataset.counts.conferences, 1);
  assert.equal(dataset.counts.politburo_meetings, 56);
  assert.equal(dataset.counts.standing_committees, 67);
  assert.equal(dataset.counts.cr_groups, 6);
  assert.equal(dataset.counts.work_conferences, 29);
  assert.deepEqual(dataset.terms, [8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]);
  assert.equal(dataset.meetings[0].short, "中共八大");
  assert.equal(dataset.meetings[0].start, "1956-09-15");
  const lastPlenum = dataset.meetings.find((meeting) => meeting.id === "plenum-20-05");
  assert.equal(lastPlenum?.short, "二十届五中全会");
  assert.equal(lastPlenum?.end, "2026-10-29");
  assert.equal(dataset.meetings.at(-1).short, "政治局常委会会议");
  assert.equal(dataset.meetings.at(-1).start, "2026-12-22");
  assert.equal(new Set(dataset.meetings.map((meeting) => meeting.id)).size, 260);
  const conference = dataset.meetings.find((meeting) => meeting.id === "conference-12-1");
  assert.equal(conference?.kind, "conference");
  assert.equal(conference?.short, "1985年全国代表会议");
  assert.equal(conference?.start, "1985-09-18");
  assert.equal(conference?.end, "1985-09-23");
  assert.equal(dataset.excluded_notes.some((note) => note.name.includes("1985")), false);
  for (let i = 1; i < dataset.meetings.length; i += 1) {
    assert.ok(dataset.meetings[i - 1].start <= dataset.meetings[i].start);
  }
  const core = dataset.meetings.filter((meeting) => ["congress", "plenum", "conference"].includes(meeting.kind));
  for (let i = 1; i < core.length; i += 1) {
    assert.ok(core[i - 1].end <= core[i].start);
  }
  for (const kind of ["politburo", "standing_committee", "cr_group", "work_conference"]) {
    const sameKind = dataset.meetings.filter((meeting) => meeting.kind === kind);
    for (let i = 1; i < sameKind.length; i += 1) {
      assert.ok(sameKind[i - 1].end <= sameKind[i].start);
    }
  }
});

test("meeting reference filters and groups by term and kind", () => {
  const term8 = filterMeetings(dataset.meetings, { term: 8 });
  assert.equal(term8.length, 66);
  assert.equal(filterMeetings(dataset.meetings, { kind: "congress" }).length, 14);
  assert.equal(filterMeetings(dataset.meetings, { kind: "plenum" }).length, 87);
  assert.equal(filterMeetings(dataset.meetings, { kind: "conference" }).length, 1);
  assert.equal(filterMeetings(dataset.meetings, { kind: "politburo" }).length, 56);
  assert.equal(filterMeetings(dataset.meetings, { kind: "standing_committee" }).length, 67);
  assert.equal(filterMeetings(dataset.meetings, { kind: "cr_group" }).length, 6);
  assert.equal(filterMeetings(dataset.meetings, { kind: "work_conference" }).length, 29);
  assert.ok(filterMeetings(dataset.meetings, { query: "1985年全国代表会议" }).some((meeting) => meeting.kind === "conference"));
  assert.ok(filterMeetings(dataset.meetings, { query: "庐山" }).some((meeting) => meeting.short === "八届八中全会"));
  assert.ok(filterMeetings(dataset.meetings, { query: "西楼会议" }).some((meeting) => meeting.kind === "standing_committee"));
  assert.ok(filterMeetings(dataset.meetings, { query: "七千人大会" }).some((meeting) => meeting.kind === "work_conference"));
  assert.ok(filterMeetings(dataset.meetings, { query: "怀仁堂" }).some((meeting) => meeting.kind === "standing_committee"));
  assert.ok(filterMeetings(dataset.meetings, { query: "中央文革碰头会" }).every((meeting) => meeting.kind === "cr_group"));
  assert.ok(filterMeetings(dataset.meetings, { query: "八项规定" }).some((meeting) => meeting.kind === "politburo"));
  assert.ok(filterMeetings(dataset.meetings, { query: "政治局扩大会议" }).every((meeting) => meeting.kind === "politburo"));
  const groups = groupMeetingsByTerm(dataset.meetings);
  assert.equal(groups.length, 13);
  assert.equal(groups[0].label, "八届");
  assert.equal(groups.at(-1).label, "二十届");
  assert.equal(groups[0].meetings.length, 66);
  const term12 = groups.find((group) => group.term === 12);
  assert.equal(term12?.meetings.length, 11);
  const order = term12.meetings.map((meeting) => meeting.short);
  assert.ok(order.indexOf("十二届四中全会") < order.indexOf("1985年全国代表会议"));
  assert.ok(order.indexOf("1985年全国代表会议") < order.indexOf("十二届五中全会"));
  assert.equal(termLabel(20), "二十届");
  assert.equal(kindLabel("congress"), "全国代表大会");
  assert.equal(kindLabel("plenum"), "中央全会");
  assert.equal(kindLabel("conference"), "全国代表会议");
  assert.equal(kindLabel("politburo"), "政治局会议");
  assert.equal(kindLabel("politburo_meeting"), "政治局会议");
  assert.equal(kindLabel("POLITBURO"), "政治局会议");
  assert.equal(kindLabel("standing_committee"), "政治局常委会议");
  assert.equal(kindLabel("cr_group"), "文革碰头会");
  assert.equal(kindLabel("work_conference"), "中央工作会议");
  assert.equal(kindLabel("unknown_kind"), "其他会议");
  assert.equal(termYearRange(groups[0].meetings), "1956–1969");
});

test("standing committee, Cultural Revolution group and work conference records use the unified fields", () => {
  const standing = dataset.meetings.find((meeting) => meeting.id === "standing-20200125");
  assert.equal(standing?.kind, "standing_committee");
  assert.equal(standing?.short, "政治局常委会会议");
  assert.equal(standing?.start, "2020-01-25");
  assert.equal(standing?.term, 19);
  assert.match(standing?.theme, /应对疫情工作领导小组/);
  assert.ok(standing?.sources?.every((source) => source.id && source.title));

  const spring = dataset.meetings.filter((meeting) => meeting.start.startsWith("1961-03"));
  assert.deepEqual(
    spring.filter((meeting) => meeting.kind === "standing_committee").map((meeting) => meeting.start),
    ["1961-03-05", "1961-03-14", "1961-03-21"],
  );

  const split2002 = dataset.meetings.filter((meeting) => meeting.start === "2002-02-04" || meeting.start === "2002-12-12");
  assert.equal(split2002.length, 2);
  assert.equal(split2002[0].term, 15);
  assert.equal(split2002[1].term, 16);

  const crGroup = dataset.meetings.find((meeting) => meeting.id === "cr-group-19690315");
  assert.equal(crGroup?.kind, "cr_group");
  assert.equal(crGroup?.short, "中央文革碰头会");
  assert.equal(crGroup?.end, "1969-03-15");
  assert.equal(crGroup?.term, 8);

  const work = dataset.meetings.find((meeting) => meeting.id === "work-conference-19781110");
  assert.equal(work?.kind, "work_conference");
  assert.equal(work?.short, "中央工作会议");
  assert.equal(work?.term, 11);
  assert.match(work?.theme, /工作重点转移/);
  assert.ok(work?.sources?.some((source) => source.id === "S22" && source.url));

  const eightRules = dataset.meetings.find((meeting) => meeting.start === "2012-12-04");
  assert.equal(eightRules?.kind, "politburo");
  assert.equal(eightRules?.short, "政治局会议");
  assert.equal(eightRules?.term, 18);
  assert.match(eightRules?.theme, /八项规定/);
  assert.ok(eightRules?.sources?.some((source) => source.url));

  const politburo1981 = dataset.meetings.filter((meeting) => meeting.start === "1981-05-19" || meeting.start === "1981-06-13");
  assert.deepEqual(politburo1981.map((meeting) => meeting.kind), ["politburo", "politburo"]);
  assert.match(politburo1981[0].theme, /历史问题的决议/);
  assert.match(politburo1981[1].theme, /原则通过/);
  assert.equal(dataset.meetings.find((meeting) => meeting.start === "1973-03-10")?.term, 9);
  assert.equal(dataset.meetings.find((meeting) => meeting.start === "2022-10-25")?.term, 20);
});

test("meeting dates format compactly and preserve cross-year bounds", () => {
  assert.equal(formatDateRange("1956-09-15", "1956-09-27"), "1956.09.15–09.27");
  assert.equal(formatDateRange("1982-08-06", "1982-08-06"), "1982.08.06");
  assert.equal(formatDateRange("2026-12-30", "2027-01-02"), "2026.12.30–2027.01.02");
});
