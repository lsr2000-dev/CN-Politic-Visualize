import { test } from "node:test";
import assert from "node:assert/strict";
import { combineRoster } from "../src/utils/roster.ts";

test("相同或近似姓名不能合并不同 ID 的档案", () => {
  const members = [{ officer_id: 1, name: "甲凯" }];
  const alternates = [{ officer_id: 2, name: "甲凯" }, { officer_id: 3, name: "甲凱" }];
  assert.deepEqual(combineRoster(members, alternates).map(row => row.officer_id), [1, 2, 3]);
});

test("同一 ID 的递补只在全部档案中合并，保留委员原始统计", () => {
  const member = { officer_id: 1, name: "甲", initial: false, replacement: true };
  const alternate = { officer_id: 1, name: "旧名", initial: true };
  assert.deepEqual(combineRoster([member], [alternate]), [{ ...member, initial: true }]);
  assert.equal(member.initial, false);
});

test("无档案的同名记录按原文位置区分，同一位置的递补合并", () => {
  const a = { officer_id: null, roster_ref: "24:1", name: "甲", initial: true };
  const b = { ...a, roster_ref: "24:2" };
  const rows = combineRoster([{ ...a, replacement: true, initial: false }], [a, b]);
  assert.equal(rows.length, 2);
  assert.equal(rows[0].replacement, true);
  assert.equal(rows[0].initial, true);
});
