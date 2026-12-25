import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  centralTeamTermAt,
  centralTeamTermSeries,
  centralTermRange,
} from "../src/utils/centralTerms.ts";

const vocabulary = JSON.parse(
  readFileSync(new URL("../../backend/app/data/vocabulary.json", import.meta.url), "utf8"),
);

const expectedAnchors = {
  party: ["2012-11-15", "2017-10-25", "2022-10-23"],
  military: ["2012-11-15", "2017-10-25", "2022-10-23"],
  congress: ["2013-03-17", "2018-03-20", "2023-03-13"],
  president: ["2013-03-17", "2018-03-20", "2023-03-13"],
  government: ["2013-03-17", "2018-03-20", "2023-03-13"],
  cppcc: ["2013-03-11", "2018-03-16", "2023-03-12"],
};

test("各系统届次序列来自词汇表并按 team 正确映射", () => {
  const expectedLabels = {
    party: ["十八届", "十九届", "二十届"],
    military: ["十八届", "十九届", "二十届"],
    congress: ["十二届", "十三届", "十四届"],
    president: ["十二届", "十三届", "十四届"],
    government: ["十二届", "十三届", "十四届"],
    cppcc: ["十二届", "十三届", "十四届"],
  };
  const expectedOrdinals = {
    party: [18, 19, 20],
    military: [18, 19, 20],
    congress: [12, 13, 14],
    president: [12, 13, 14],
    government: [12, 13, 14],
    cppcc: [12, 13, 14],
  };
  for (const [team, anchors] of Object.entries(expectedAnchors)) {
    const terms = centralTeamTermSeries(vocabulary, team);
    assert.deepEqual(terms.map((item) => item.anchor), anchors);
    assert.deepEqual(terms.map((item) => item.label), expectedLabels[team]);
    assert.deepEqual(terms.map((item) => item.ordinal), expectedOrdinals[team]);
  }
  assert.deepEqual(centralTeamTermSeries(vocabulary, "other"), []);
  assert.deepEqual(centralTeamTermSeries(vocabulary, null), []);
});

test("国务院与国家主席跟随人大，中央军委跟随党中央", () => {
  const anchors = (team) => centralTeamTermSeries(vocabulary, team).map((item) => item.anchor);
  const labels = (team) => centralTeamTermSeries(vocabulary, team).map((item) => item.label);
  assert.deepEqual(anchors("government"), anchors("congress"));
  assert.deepEqual(labels("government"), labels("congress"));
  assert.deepEqual(anchors("president"), anchors("congress"));
  assert.deepEqual(labels("president"), labels("congress"));
  assert.deepEqual(anchors("military"), anchors("party"));
  assert.deepEqual(labels("military"), labels("party"));
});

test("届次解析在锚点当天切换，不沿用其他系统的届次", () => {
  assert.equal(centralTeamTermAt(vocabulary, "party", "2012-11-14"), null);
  assert.equal(centralTeamTermAt(vocabulary, "party", "2012-11-15")?.label, "十八届");
  assert.equal(centralTeamTermAt(vocabulary, "party", "2017-10-24")?.label, "十八届");
  assert.equal(centralTeamTermAt(vocabulary, "party", "2017-10-25")?.label, "十九届");
  assert.equal(centralTeamTermAt(vocabulary, "party", "2022-10-23")?.label, "二十届");

  assert.equal(centralTeamTermAt(vocabulary, "congress", "2013-03-16"), null);
  assert.equal(centralTeamTermAt(vocabulary, "congress", "2013-03-17")?.label, "十二届");
  assert.equal(centralTeamTermAt(vocabulary, "government", "2018-03-20")?.label, "十三届");
  assert.equal(centralTeamTermAt(vocabulary, "president", "2023-03-13")?.label, "十四届");
  assert.equal(centralTeamTermAt(vocabulary, "military", "2022-10-23")?.label, "二十届");

  assert.equal(centralTeamTermAt(vocabulary, "cppcc", "2018-03-15")?.label, "十二届");
  assert.equal(centralTeamTermAt(vocabulary, "cppcc", "2018-03-16")?.label, "十三届");
  assert.equal(centralTeamTermAt(vocabulary, "cppcc", "2023-03-12")?.label, "十四届");
  assert.equal(centralTeamTermAt(vocabulary, "other", "2018-03-16"), null);
});

test("届次时间范围显示官方起止日期，未届满显示至今", () => {
  const congress = centralTeamTermSeries(vocabulary, "congress");
  assert.equal(centralTermRange(congress[0]), "2013-03-05 至 2018-03-04");
  assert.equal(centralTermRange(congress[2]), "2023-03-05 至今");
});

const central = JSON.parse(
  readFileSync(new URL("../../backend/app/data/central.json", import.meta.url), "utf8"),
);
const cppcc = central.institutions.filter((item) => item.team === "cppcc");

test("全国政协分组标题由词汇表提供，排序字段来自构建产物", () => {
  const keys = [
    "cppcc_leadership",
    "cppcc_session",
    "cppcc_deliberative",
    "cppcc_committee",
    "cppcc_general_office",
    "cppcc_office_general",
    "cppcc_office_committee_service",
    "cppcc_office_party_service",
    "cppcc_public_institution",
    "cppcc_enterprise",
    "cppcc_budget_other",
    "cppcc_party_organization",
    "cppcc_temporary",
  ];
  for (const key of keys) {
    assert.equal(typeof vocabulary.group_labels[key], "string", key);
    assert.ok(vocabulary.group_labels[key].length > 0, key);
  }
  assert.ok(central.team_notes.cppcc);
  assert.equal(central.team_notes.cppcc.counts.standing_total, 24);
  assert.equal(central.team_notes.cppcc.counts.nodes_total, 31);
  assert.equal(central.team_notes.cppcc.counts.groups_total, 2);
  assert.equal(central.team_notes.cppcc.counts.hidden_nodes, 38);
  assert.equal(central.team_notes.cppcc.full_counts.standing_total, 45);
  assert.equal(central.team_notes.cppcc.full_counts.nodes_total, 69);
  assert.equal(cppcc.length, 73);
});

test("全国政协卡片所需的关键分类数据齐备", () => {
  const real = cppcc.filter(
    (item) => item.institution_type !== "group" && !item.institution_type.endsWith("_group"),
  );
  assert.equal(real.length, 69);
  assert.ok(real.every((item) => item.nature && item.source_ids?.length));
  assert.equal(real.filter((item) => item.group_type === "cppcc_committee").length, 10);
  assert.equal(real.filter((item) => item.group_type === "cppcc_office_general").length, 7);
  assert.equal(real.filter((item) => item.group_type === "cppcc_office_committee_service").length, 10);
  assert.equal(real.filter((item) => item.group_type === "cppcc_office_party_service").length, 2);
  assert.equal(real.filter((item) => item.group_type === "cppcc_party_organization").length, 13);
  assert.equal(real.filter((item) => item.group_type === "cppcc_temporary").length, 4);
  assert.equal(real.filter((item) => item.group_type === "cppcc_budget_other").length, 3);
  assert.equal(real.filter((item) => item.group_type === "cppcc_public_institution").length, 9);
  assert.equal(real.filter((item) => item.group_type === "cppcc_enterprise").length, 1);
  const visible = real.filter((item) => !item.hidden);
  assert.equal(visible.length, 31);
  assert.equal(visible.filter((item) => item.group_type === "cppcc_committee").length, 10);
  assert.equal(visible.filter((item) => item.group_type === "cppcc_office_general").length, 0);
  assert.equal(visible.filter((item) => item.group_type === "cppcc_party_organization").length, 0);
  assert.equal(visible.filter((item) => item.group_type === "cppcc_temporary").length, 0);
  assert.ok(visible.every((item) => !item.hidden));
});

const congress = central.institutions.filter((item) => item.team === "congress");

test("全国人大分组标题由词汇表提供，分类与排序来自构建产物", () => {
  const keys = [
    "npc_authority",
    "npc_standing",
    "npc_leadership",
    "npc_meeting",
    "npc_committee",
    "npc_special",
    "npc_office",
    "npc_working",
    "npc_temporary",
  ];
  for (const key of keys) {
    assert.equal(typeof vocabulary.group_labels[key], "string", key);
    assert.ok(vocabulary.group_labels[key].length > 0, key);
  }
  assert.ok(central.team_notes.congress);
  assert.deepEqual(central.team_notes.congress.counts, {
    authority: 1,
    standing_committee: 1,
    leadership_positions: 2,
    special_committees: 10,
    credentials_review: 1,
    general_office: 1,
    working_bodies: 5,
    standing_total: 21,
    nodes_total: 21,
    groups_total: 2,
    hidden_nodes: 5,
    hidden_group_nodes: 1,
  });
  assert.deepEqual(central.team_notes.congress.full_counts, {
    authority: 1,
    standing_committee: 1,
    leadership_positions: 2,
    chairpersons_meeting: 1,
    special_committees: 10,
    credentials_review: 1,
    general_office: 1,
    working_bodies: 5,
    standing_total: 22,
    temporary: 4,
    nodes_total: 26,
  });
  assert.equal(congress.length, 29);
  const realOrdered = [...congress]
    .filter((item) => item.institution_type !== "group" && !item.institution_type.endsWith("_group"))
    .filter((item) => !item.hidden)
    .sort((a, b) => a.sort_order - b.sort_order);
  assert.deepEqual(
    [...new Set(realOrdered.map((item) => item.group_type))],
    ["npc_authority", "npc_standing", "npc_leadership", "npc_committee",
      "npc_special", "npc_office", "npc_working"],
  );
});

test("全国人大卡片区分常设机关、专门委员会和工作机构，隐藏节点保留在数据中", () => {
  const real = congress.filter(
    (item) => item.institution_type !== "group" && !item.institution_type.endsWith("_group"),
  );
  assert.equal(real.length, 26);
  assert.ok(real.every((item) => item.nature && item.source_ids?.length));
  const hiddenReal = real.filter((item) => item.hidden);
  assert.equal(hiddenReal.length, 5);
  assert.deepEqual(
    hiddenReal.map((item) => item.id).sort(),
    ["congress:chairpersons_meeting", "congress:presidium", "congress:presidium_chairs",
      "congress:session_secretariat", "congress:special_investigation"],
  );
  const visible = real.filter((item) => !item.hidden);
  assert.equal(visible.length, 21);
  assert.equal(real.filter((item) => item.group_type === "npc_committee").length, 10);
  assert.equal(real.filter((item) => item.group_type === "npc_working").length, 5);
  assert.equal(real.filter((item) => item.group_type === "npc_special").length, 1);
  assert.equal(real.filter((item) => item.group_type === "npc_office").length, 1);
  assert.equal(real.filter((item) => item.group_type === "npc_meeting").length, 1);
  assert.equal(real.filter((item) => item.group_type === "npc_temporary").length, 4);
  assert.ok(real.filter((item) => item.group_type === "npc_temporary").every((item) => item.counted === false && item.temporary));
  assert.ok(real.filter((item) => item.group_type !== "npc_temporary").every((item) => item.counted === true));
  assert.ok(visible.every((item) => item.counted === true && !item.hidden));

  const byId = Object.fromEntries(congress.map((item) => [item.id, item]));
  assert.equal(byId["congress:npc"].leaders.length, 0);
  assert.ok(byId["congress:standing_committee"].leaders.some(
    (leader) => leader.name === "赵乐际" && leader.title === "委员长" && leader.end_date === null,
  ));
  assert.equal(byId["congress:vice_chairs"].parent_id, "congress:standing_committee");
  assert.equal(byId["congress:secretary"].parent_id, "congress:standing_committee");
  assert.equal(byId["congress:chairpersons_meeting"].hidden, true);
  assert.equal(byId["congress:chairpersons_meeting"].parent_id, "congress:standing_committee");
  assert.equal(byId["congress:temporary_bodies"].hidden, true);

  const committees = congress.filter((item) => item.parent_id === "congress:committees");
  assert.equal(committees.length, 10);
  assert.ok(committees.every((item) => item.institution_type === "npc_committee"));
  assert.ok(committees.every((item) => item.leaders.every((leader) => leader.title === "主任委员")));
  assert.ok(!committees.some((item) => item.id === "congress:legislative" || item.id === "congress:budget"));

  const working = congress.filter((item) => item.parent_id === "congress:working_bodies");
  assert.equal(working.length, 5);
  assert.ok(working.every((item) => item.institution_type === "npc_working_body"));
  assert.ok(working.every((item) => item.leaders.every((leader) => leader.title === "主任")));
  assert.ok(working.some((item) => item.id === "congress:representative_affairs"));

  const temporary = congress.filter((item) => item.parent_id === "congress:temporary_bodies");
  assert.equal(temporary.length, 4);
  assert.ok(temporary.every((item) => item.hidden === true && item.counted === false));
  assert.equal(visible.filter((item) => item.hidden).length, 0);
});
