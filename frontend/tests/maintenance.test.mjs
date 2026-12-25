import test from "node:test";
import assert from "node:assert/strict";
import { changes, restore, resumeDates, resumeDateText, sameBase, toFact } from "../src/utils/maintenance.ts";

const row = { id: "sample", source_id: 1, officer_id: 333 };

test("resume dates retain source precision and inclusive calendar limits", () => {
  const dates = resumeDates({ start_date: "1975", end_date: "1976-02" });
  assert.deepEqual(dates, { start_date: "1975-01-01", start_precision: "year",
    end_date: "1976-02-29", end_precision: "month" });
  assert.equal(resumeDateText(dates, "start"), "1975");
  assert.equal(resumeDateText(dates, "end"), "1976-02");
  const saved = { start_date:"1975-01-01", start_precision:"year", end_date:"1976-02-29", end_precision:"month" };
  const edited = resumeDates({ ...saved, start_date:"1975", end_date:"1976-02" }, saved);
  assert.equal(JSON.stringify(edited), JSON.stringify(saved));
  const open = { id:"sample", source_id:1, ...saved, end_date:null, end_precision:null };
  const form = { ...open, source_id:"1", start_date:"1975", end_date:"", end_precision:"null" };
  assert.equal(JSON.stringify(toFact(resumeDates(form, open), open)), JSON.stringify(open));
  assert.equal(resumeDates({ end_date:"1976-02" }, { ...dates, end_date:"1976-02-01" }).end_date, "1976-02-01");
  assert.equal(resumeDates({ start_date:"1971-01-02", end_date:"", end_precision:"year", end_state:"unknown" }).end_precision, undefined);
  assert.equal(resumeDates({ start_date:"1971-01-02", end_date:"1971" }).end_date, "1971-12-31");
  for (const start_date of ["1975-02-29","1975-00","1975-13","1975-01-00","1975-1",""]) {
    assert.throws(() => resumeDates({ start_date }));
  }
  assert.throws(() => resumeDates({ start_date:"1981", end_date:"1980" }));
  assert.throws(() => resumeDates({ start_date:"1981", end_state:"bounded" }));
});
const draft = { base: { seed: "a", dataset: "b" }, facts: { resume_entries: [row], field_evidence: [] } };

test("restore keeps version, rejects duplicate stable IDs, never loads credentials", () => {
  const saved = JSON.stringify({ ...draft, token: "ignore" });
  assert.deepEqual(restore(saved, draft), draft);
  assert.equal(sameBase(draft, { base: { dataset: "b", seed: "a" } }), true);
  assert.equal(sameBase(draft, { base: { dataset: "b", seed: "new" } }), false);
  const duplicate = structuredClone(draft);
  duplicate.facts.field_evidence.push(row);
  assert.throws(() => restore(JSON.stringify(duplicate), draft));
  assert.throws(() => restore("{}", draft));
});

test("preview uses fact IDs even when the associated person is the same", () => {
  const next = structuredClone(draft);
  next.facts.resume_entries[0].source_id = 2;
  next.facts.resume_entries.push({ ...row, id: "other" });
  const diff = changes(draft, next);
  assert.equal(diff.length, 2);
  assert.equal(diff[0].before[1].source_id, 1);
  assert.equal(diff[0].after[1].source_id, 2);
  assert.equal(diff[1].before, null);
  assert.equal(changes(next, draft)[1].after, null);
});

test("form distinguishes integer tenure IDs from string mandates and rejects missing locators", () => {
  const fields = { id: "a", source_id: "1", subject: "tenure", subject_id: "1845" };
  assert.equal(toFact(fields).subject_id, 1845);
  assert.equal(toFact({ ...fields, subject: "mandate", subject_id: "cc:20:2:49" }).subject_id, "cc:20:2:49");
  assert.throws(() => toFact({ ...fields, verified: "true" }));
  assert.throws(() => toFact({ ...fields, subject_id: "1.2" }));
  assert.deepEqual(toFact({ ...fields, tenure_ids: "[1,2]" }).tenure_ids, [1,2]);
});
