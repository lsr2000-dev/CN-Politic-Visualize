import { test } from "node:test";
import assert from "node:assert/strict";
import { compareLeads, compareRegions, dateIssue, memberText } from "../src/utils/changes.ts";

const lead = { position_uid: "a", officer: { id: 1, name: "甲" }, title: "示例岗位" };
const next = { ...lead, officer: { id: 2, name: "甲" } };

test("同名不同人", () => assert.equal(compareLeads(lead, next), "changed"));
test("同人更名不影响判断", () => {
  assert.equal(compareLeads(lead, { ...lead, officer: { id: 1, name: "乙" } }), "same");
});
test("缺少任一时点、人员或岗位标识时不推断变动", () => {
  for (const missing of [null, undefined, {}, { ...lead, officer: {} }, { ...lead, position_uid: "" }]) {
    assert.equal(compareLeads(missing, lead), "unknown");
    assert.equal(compareLeads(lead, missing), "unknown");
  }
});
test("岗位不同不可直接比较", () => {
  assert.equal(compareLeads(lead, { ...next, position_uid: "b" }), "unknown");
});
test("按地区代码对齐并按班子区分", () => {
  const a = { region_code: "A", headline: { party: lead, government: next } };
  const b = { region_code: "B", headline: { party: next, government: lead } };
  const now = [b, { ...a, headline: { ...a.headline, party: next } }];
  const rows = compareRegions([a, b], now, "party");
  assert.equal(rows.get("B").status, "same");
  assert.equal(rows.get("A").status, "changed");
  assert.equal(compareRegions([a], now, "government").get("A").status, "same");
  assert.equal(compareRegions([a], now, "government").get("B").status, "unknown");
});
test("详情保留代理和兼任", () => {
  assert.match(memberText({ ...lead, is_acting: true, is_concurrent: true }), /代理.*兼任/);
  assert.equal(memberText(null), "未收录");
});
test("日期必须有先后且均在数据覆盖期内", () => {
  const min = "2012-11-08", max = "2026-10-29";
  assert.equal(dateIssue(min, max, min, max), "");
  for (const [a, b] of [[min, min], [max, max], [max, min], ["", max], ["2012-11-07", max], [min, "2026-10-30"]]) {
    assert.ok(dateIssue(a, b, min, max));
  }
});
