export interface Scope {
  ordinal: number; coverage_start: string; coverage_end: string;
  organization_coverage_start?: string;
}
export interface Citation {
  source_id?: number; label: string; locator?: string; ordinal?: number; verified?: boolean;
  url?: string; title?: string;
}
export interface Source {
  id: number; title: string; publisher: string; url?: string; published_at?: string; confidence?: string;
}
export interface Claim {
  id: string; source_id?: number; value?: number | string; stance: string; locator?: string;
  supersedes?: string; superseded?: boolean; verified?: boolean; reason?: string;
}
export interface Evidence {
  kind: string; record_id: number | string; title: string; note?: string;
  refs: Citation[]; fields: Record<string, { status: string; history: Claim[] }>;
  candidate_ids?: number[];
}
export interface Span extends Evidence {
  kind: "tenure" | "membership" | "identity" | "resume" | "event";
  start_date: string | null; end_date: string | null;
  start_precision?: string | null; end_precision?: string | null;
  bounds: [string | null, string | null, string | null, string | null];
  end_state: "bounded" | "open" | "unknown"; status: "future" | "active" | "ended" | "uncertain";
  position_uid?: string; region?: string; region_code?: string;
  rank?: string; duty?: string; role?: string; issues?: string[];
  is_acting?: boolean; is_concurrent?: boolean; is_plural?: boolean;
  duration_days?: number;
  resume_kind?: string; excerpts?: { id: string; text: string; kind: string }[];
  detail?: { school?: string; program?: string; education_level?: string; degree?: string;
    rank_system?: string; reported_text?: string; tenure_ids?: number[]; in_service?: boolean };
}
export interface IdentityBand extends Evidence {
  source: "identity" | "membership";
  kind: "identity" | "membership";
  band_id: string;
  record_ids: (number | string)[];
  label: string;
  role: string; role_label: string; base_label: string;
  organization_id: string | null;
  track?: string; track_label?: string;
  term_labels: string[]; terms: (number | string)[];
  start_date: string | null; end_date: string | null;
  start_precision?: string | null; end_precision?: string | null;
  bounds: [string | null, string | null, string | null, string | null];
  end_state: "bounded" | "open" | "unknown"; status: "future" | "active" | "ended" | "uncertain";
  status_label?: string; duty?: string; merged?: boolean; duration_days?: number;
}
export interface Dossier {
  central_mandate_linked: boolean;
  scope: Scope; as_of: string; officer_id: number; known_at: string | null; dataset_version: string;
  rows: Span[]; identity_bands: IdentityBand[]; alerts: Evidence[]; sources: Source[];
  resume_coverage?: { covered_officers: number; total_officers: number };
}

export const tabs = { all: "全部", work: "工作", study: "学习培训", tenure: "岗位任职", membership: "政治身份", resume: "其他经历", rank: "级别与职级", event: "事件" };
export type Tab = keyof typeof tabs;
export function group(row: Span) {
  if (row.kind === "identity") return "membership";
  if (row.resume_kind === "personal_rank") return "rank";
  return row.kind;
}
export function inTab(r: Span, tab: Tab) {
  const study = r.resume_kind === "education" || r.resume_kind === "training";
  const work = ["work", "temporary_assignment", "secondment"].includes(r.resume_kind ?? "");
  if (tab === "study") return study;
  if (tab === "work") return work || r.kind === "tenure";
  if (tab === "resume") return group(r) === "resume" && !work && !study;
  return tab === "all" || group(r) === tab || (tab === "rank" && r.kind === "tenure" && !!r.rank);
}
export function rowKey(r: Span) {
  return JSON.stringify([r.kind, r.record_id, r.start_date, r.role]);
}

function dateText(date: string | null, precision: string | null | undefined, fallback: string) {
  if (!date) return fallback;
  return date.slice(0, precision === "year" ? 4 : precision === "month" ? 7 : 10);
}
export function period(r: Span) {
  const start = dateText(r.start_date, r.start_precision, "起点待核");
  if (r.kind === "event") return start;
  const missing = r.end_state === "unknown" ? "结束待核" : r.kind === "membership" ? "截至观察日" : "至今";
  return start + " — " + dateText(r.end_date, r.end_precision, missing);
}

type Window = Pick<Scope, "coverage_start" | "coverage_end">;

// A dossier's scope limits committee queries, not the dates of someone's career.
export function careerWindow(rows: Span[], scope: Window): Window {
  let start = scope.coverage_start, end = scope.coverage_end;
  for (const row of rows) {
    const first = row.bounds[0] ?? row.bounds[2];
    const last = row.bounds[3] ?? row.bounds[1];
    if (first && first < start) start = first;
    if (last && last > end) end = last;
  }
  return { coverage_start: start.slice(0,4) + "-01-01", coverage_end: end };
}

export function intersects(row: Span, range: Window, asOf: string) {
  const first = row.bounds[0];
  const last = row.bounds[3] ?? (row.kind === "membership" || row.kind === "identity" ? asOf : null);
  return (!first || first <= range.coverage_end) && (!last || last >= range.coverage_start);
}

export function decades(range: Window) {
  const start = Number(range.coverage_start.slice(0,4)), end = Number(range.coverage_end.slice(0,4));
  const periods: (Window & { year: number })[] = [];
  if (end - start < 10) return periods;
  for (let year = start - start % 10; year <= end; year += 10) {
    periods.push({ year, coverage_start: year <= start ? range.coverage_start : year + "-01-01",
      coverage_end: year + 9 >= end ? range.coverage_end : (year + 9) + "-12-31" });
  }
  return periods;
}

// UTC and an exclusive pixel boundary after each inclusive end date keep leap days and one-day spans visible.
const days = (day: string) => Date.parse(day + "T00:00:00Z") / 86400000;
export function scale(scope: Window, asOf: string, width = 360) {
  const start = days(scope.coverage_start), end = days(scope.coverage_end) + 1;
  const pct = (day: number) => 100 * Math.min(1, Math.max(0, (day - start) / (end - start)));
  const ticks = [];
  const pixels = Math.max(100, width);
  const years = (end - start) / 365.25;
  const interval = [1, 2, 5, 10, 20, 25, 50, 100].find(n => n * pixels >= years * 40) ?? 100;
  for (let y = Number(scope.coverage_start.slice(0,4)); y <= Number(scope.coverage_end.slice(0,4)); y++) {
    if (y % interval) continue;
    const left = pct(days(y + "-01-01"));
    if ((100 - left) * pixels >= 1500) ticks.push({ year: y, left });
  }
  function bar(row: Span) {
    const [first, latest, earliest, last] = row.bounds;
    const left = first ? pct(days(first)) : 0;
    // Committee action histories stop at as_of. Never extrapolate a later change of role.
    const right = last ? pct(days(last) + 1)
      : row.kind === "membership" || row.kind === "identity" ? pct(days(asOf) + 1) : 100;
    const solidStart = latest ? pct(days(latest)) : right;
    const solidEnd = earliest ? pct(days(earliest) + 1) : row.end_state === "open" ? right : left;
    return { left, width: Math.max(0, right - left), solidStart, solidWidth: Math.max(0, solidEnd - solidStart),
      uncertain: !first || first !== latest || earliest !== last || row.end_state === "unknown" };
  }
  return { ticks, cursor: pct(days(asOf) + 0.5), showCursor: scope.coverage_start <= asOf && asOf <= scope.coverage_end, bar };
}
