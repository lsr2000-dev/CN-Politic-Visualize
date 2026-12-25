export type Fact = { id: string; source_id: number; [key: string]: unknown };
export interface Draft { base: Record<string, string>; facts: Record<string, Fact[]> }
export type Change = { id: string; before: [string, Fact] | null; after: [string, Fact] | null };
export interface Catalog extends Draft {
  term_id: string;
  enabled: boolean;
  fields: Record<string, string[]>;
  options: Record<string, (number | string)[][]>;
  sources: { id: number; title: string; publisher: string; published_at?: string; url?: string; confidence: string; source_type: string }[];
}
export type ReviewInfo = { id: string; status: "pending" | "approved" | "published" | "reverted"; created: string };
export type Review = ReviewInfo & { draft: Draft; changes: Change[]; note?: string; receipt?: string };

export function sameBase(a: Draft, b: Draft) {
  return Object.keys(a.base).length === Object.keys(b.base).length &&
    Object.keys(a.base).every(k => a.base[k] === b.base[k]);
}

export function restore(input: string, catalog: Draft): Draft {
  const d = JSON.parse(input);
  if (d?.facts && Array.isArray(catalog.facts.source_entries) && !("source_entries" in d.facts))
    d.facts.source_entries = [];
  if (!d?.base || !d.facts || Object.keys(catalog.facts).sort().join() !== Object.keys(d.facts).sort().join())
    throw Error("草稿结构不匹配");
  const ids = new Set();
  for (const key of Object.keys(catalog.facts)) {
    if (!Array.isArray(d.facts[key])) throw Error("无效的集合 " + key);
    for (const row of d.facts[key]) {
      if (typeof row?.id !== "string" || !row.id.trim() || ids.has(row.id) || !Number.isSafeInteger(row.source_id))
        throw Error("请检查事实 ID 是否重复或缺少来源");
      ids.add(row.id);
    }
  }
  return { base: d.base, facts: d.facts };
}

export function changes(a: Draft, b: Draft): Change[] {
  function index(d: Draft) {
    const out = new Map<string, [string, Fact]>();
    for (const [section, rows] of Object.entries(d.facts))
      for (const row of rows) out.set(row.id, [section, row]);
    return out;
  }
  const old = index(a), next = index(b);
  return [...new Set([...old.keys(), ...next.keys()])].map(id => ({
    id, before: old.get(id) ?? null, after: next.get(id) ?? null,
  })).filter(c => JSON.stringify(c.before) !== JSON.stringify(c.after));
}

export function resumeDateText(row: Fact, side: "start" | "end") {
  const precision = row[side + "_precision"];
  return String(row[side + "_date"] ?? "").slice(0, precision === "year" ? 4 : precision === "month" ? 7 : 10);
}

// Expand imprecise dates only for storage. Preserve the source precision and unchanged dates.
export function resumeDates(input: Record<string, string>, original?: Fact) {
  const out = { ...input };
  for (const side of ["start", "end"] as const) {
    const key = side + "_date", precision = side + "_precision";
    const raw = input[key]?.trim();
    if (!raw) {
      // Explicit nulls in imported entries are distinct from absent fields in draft comparisons.
      for (const field of [key, precision]) {
        if (original?.[field] === null) out[field] = "";
        else delete out[field];
      }
      continue;
    }
    if (original && raw === resumeDateText(original, side)) {
      out[key] = String(original[key]);
      if (original[precision]) out[precision] = String(original[precision]);
      else delete out[precision];
      continue;
    }
    const invalid = Error((side === "start" ? "开始" : "结束") + "日期无效，请按年、年月或完整日期填写");
    if (!/^[1-9]\d{3}(-\d{2}(-\d{2})?)?$/.test(raw)) throw invalid;
    const [year, month = side === "start" ? 1 : 12, day] = raw.split("-").map(Number);
    const last = new Date(Date.UTC(year, month, 0)).getUTCDate();
    if (month < 1 || month > 12 || day < 1 || day > last) throw invalid;
    out[key] = new Date(Date.UTC(year, month - 1, day ?? (side === "start" ? 1 : last))).toISOString().slice(0, 10);
    out[precision] = raw.length === 4 ? "year" : raw.length === 7 ? "month" : "day";
  }
  if (!out.start_date && !out.end_date) throw Error("履历至少需要一个起止日期");
  if (out.start_date && out.end_date && out.start_date > out.end_date) throw Error("结束日期不能早于开始日期");
  if (out.end_state && (out.end_state === "bounded") !== !!out.end_date) throw Error("请核对结束日期与结束状态");
  return out;
}

export function toFact(input: Record<string, string>, original?: Fact): Fact {
  const row: Record<string, unknown> = {};
  for (const [key, raw] of Object.entries(input)) {
    const v = raw.trim();
    if (!v) {
      if (original?.[key] === null) row[key] = null;
      continue;
    }
    if (["source_id", "officer_id", "position_id", "ordinal", "end_source_id"].includes(key)
      || (key === "subject_id" && input.subject === "tenure") || (key === "value" && input.field === "officer_id")) {
      if (!/^\d+$/.test(v) || !Number.isSafeInteger(Number(v))) throw Error(key + " 需要整数 ID");
      row[key] = Number(v);
    } else if (["verified", "in_service", "fields", "tenure_ids"].includes(key)) {
      try { row[key] = JSON.parse(v); } catch { throw Error(key + " 需要有效的 JSON"); }
    } else row[key] = v;
  }
  if (!row.id || !row.source_id) throw Error("请填写事实 ID 和登记信源");
  if (row.verified && !row.locator && !row.url) throw Error("已核验记录需要原文位置");
  return row as Fact;
}
