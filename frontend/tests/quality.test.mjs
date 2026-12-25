import { test } from "node:test";
import assert from "node:assert/strict";
import { readLog, storageKey, relatedIssues, recordLinks } from "../src/utils/quality.ts";

const issue = {
  id: "end_source/tenure:1845", subject: "tenure", key: 1845,
  links: ["tenure:1845", "officer:364", "organization:government:council"],
  sources: [117], position_uid: "central:post/7", organization_id: "government:council", officer_id: 364,
};

test("复核记录按版本隔离，损坏的数据不能算作已复核", () => {
  assert.notEqual(storageKey("release1"), storageKey("release2"));
  assert.deepEqual(readLog(null), {});
  const record = { [issue.id]: { state: "working", note: "待补通报", updated: "2026-12-01" } };
  assert.deepEqual(readLog(JSON.stringify(record)), record);
  for (const raw of ["[]", "null", "bad", '{"x":{"state":"verified"}}']) assert.throws(() => readLog(raw));
});

test("关联同一任职、人员或信源，不把同机构的其他人合并", () => {
  const shared = { ...issue, id: "other", links: ["officer:364"] };
  const source = { id: "doc", subject: "source", key: 117, sources: [117], links: ["source:117"] };
  const rows = [issue, { ...issue, id: "peer", links: ["organization:government:council"], sources: [] }, shared, source];
  assert.deepEqual(relatedIssues(issue, rows), [shared, source]);
  assert.deepEqual(relatedIssues(source, rows), [issue, shared]);
});

test("证据和岗位链接绑定数据版本，正确编码原始 ID", () => {
  const links = recordLinks(issue, { dataset_version: "abc", coverage_end: "2026-10-29" }, "/api/v1");
  assert.equal(links[0].url, "/api/v1/temporal/evidence/tenure/1845?as_of=2026-10-29&dataset_version=abc");
  assert.ok(links[1].url.includes("central%3Apost%2F7"));
});
