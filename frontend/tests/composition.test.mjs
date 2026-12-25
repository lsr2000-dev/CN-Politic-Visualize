import { test } from "node:test";
import assert from "node:assert/strict";
import { compositionSummary, isPositionDeparted } from "../src/utils/composition.ts";

test("党中央政治局委员的构成口径不变", () => {
  assert.deepEqual(
    compositionSummary("party:politburo", {
      initial: 24, removed: 3, added: 1, current: 22, display: "22",
    }),
    {
      label: "中央政治局委员",
      initial: 24,
      departed: 3,
      added: 1,
      current: 22,
      eligible: 22,
      initialRemaining: 21,
    },
  );
});

test("四个系统领导成员机构复用相同口径标签", () => {
  const cases = {
    "government:vice_premiers": "国务院副总理",
    "government:state_councillors": "国务委员",
    "other:military_vice": "中央军委副主席",
    "other:military_members": "中央军委委员",
    "congress:vice_chairs": "全国人大常委会副委员长",
    "cppcc:vice_chairs": "全国政协副主席",
  };
  for (const [id, label] of Object.entries(cases)) {
    assert.equal(
      compositionSummary(id, { initial: 1, removed: 0, added: 0, current: 1, display: "1" })?.label,
      label,
    );
  }
});

test("国务院国务委员显示增减与当前数量", () => {
  assert.deepEqual(
    compositionSummary("government:state_councillors", {
      initial: 5, removed: 2, added: 0, current: 3, display: "3",
    }),
    {
      label: "国务委员",
      initial: 5,
      departed: 2,
      added: 0,
      current: 3,
      eligible: 3,
      initialRemaining: 3,
    },
  );
});

test("非成员机构或缺少构成数据时不显示", () => {
  const composition = { initial: 1, removed: 0, added: 0, current: 1, display: "1" };
  assert.equal(compositionSummary("government:foreign", composition), null);
  assert.equal(compositionSummary(undefined, composition), null);
  assert.equal(compositionSummary("party:politburo", undefined), null);
});

test("机构岗位离任只看查看时点的岗位任职状态", () => {
  assert.equal(isPositionDeparted({ tenure_status: "ended" }), true);
  for (const status of ["active", "future", "uncertain", undefined]) {
    assert.equal(isPositionDeparted({ tenure_status: status }), false, status);
  }
  assert.equal(isPositionDeparted(undefined), false);
});

test("中央委员身份变化不直接触发划线", () => {
  // 仍在机构岗位，即便委员身份已开除／辞职／届满，也不能划线。
  for (const memberStatus of ["expelled", "resigned", "deceased", "term_ended", "retired"]) {
    assert.equal(
      isPositionDeparted({ tenure_status: "active", member_status: memberStatus }),
      false,
      memberStatus,
    );
  }
  // 已离开机构岗位，即便委员身份仍显示在任，也必须划线。
  assert.equal(
    isPositionDeparted({ tenure_status: "ended", member_status: "active" }),
    true,
  );
});
