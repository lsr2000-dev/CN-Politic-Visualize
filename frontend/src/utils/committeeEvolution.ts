import type { Scope, Source } from "./dossier.ts";

export type Role = "member" | "alternate";
export type Group = "initial" | "current" | "actual" | "departed" | "pending";
export interface Reference { source_id: number; ordinal?: number; locator?: string; verified?: boolean }
export interface Change {
  kind: string; date: string; effective_on?: string; before?: Role | null; after?: Role | null; reason?: string;
  replaces_id?: string; refs: Reference[];
}
export interface Mandate {
  mandate_id: string; officer_id: number | null; name: string | null; status: string;
  binding: "linked" | "disputed" | "unresolved"; binding_note?: string;
  roles: Record<Group, Role | null>; flags: string[];
  periods: { role: Role; start_date: string; end_date: string | null }[];
  history: Change[]; profile_evidence?: Reference;
}
interface Term {
  id: string; organization_id: string; organization_name: string; term_label: string; ordinal: number;
  start_date: string; end_date?: string; source_id?: number; locator?: string;
}
export interface Evolution {
  timeline: TimelinePoint[];
  as_of: string; known_at: string | null; dataset_version: string; scope: Scope & { organization_id: string };
  committee_term: Term; terms: Term[]; groups: Record<Group, Record<Role,number>>;
  mandates: Mandate[]; sources: Source[];
}
export interface Movement {
  kind: string; before: Role | null; after: Role | null; count: number; pending: boolean;
}
export interface TimelinePoint {
  date: string;
  before: Record<Role,number>;
  after: Record<Role,number>;
  changes: Movement[];
}
export type Metric = Role | "total";
export type Topic = "all" | "promote" | "leave" | "duty";
export const isDuty = (kind: string) => ["review","suspend","resume"].includes(kind);
export const count = (roles: TimelinePoint["after"], key: Metric) =>
  key === "total" ? roles.member+roles.alternate : roles[key];

export function matchesTopic(kind: string, topic: Topic) {
  if (topic === "all") return true;
  if (topic === "duty") return isDuty(kind);
  return kind === topic;
}

export function movementSummary(point: TimelinePoint) {
  const sum = (test: (c: Movement) => boolean) =>
    point.changes.reduce((n,c) => n+(test(c) ? c.count : 0),0);
  return {
    promotions: sum(c => c.kind==="promote"),
    memberExits: sum(c => c.kind==="leave" && c.before==="member"),
    alternateExits: sum(c => c.kind==="leave" && c.before==="alternate"),
    duty: sum(c => isDuty(c.kind)),
    other: sum(c => !["promote","leave"].includes(c.kind) && !isDuty(c.kind)),
    pending: sum(c => c.pending),
    total: sum(()=>true),
  };
}

export function focusDays(points: TimelinePoint[], topic: Topic, showDuty: boolean) {
  return points.filter(p => p.changes.some(c =>
    matchesTopic(c.kind,topic) && (topic==="duty" || showDuty || !isDuty(c.kind))));
}

export function transfers(point: TimelinePoint) {
  const totals = new Map<string,Movement>();
  for (const c of point.changes) {
    if (isDuty(c.kind) || c.before===c.after) continue;
    const key = [c.before,c.after,c.kind].join(":");
    const previous = totals.get(key);
    if (!previous) totals.set(key,{...c});
    else { previous.count += c.count; previous.pending ||= c.pending; }
  }
  return [...totals.values()];
}

export function waterfall(point: TimelinePoint, metric: Metric) {
  const matches = (role: Role | null) => Number(role!==null && (metric==="total" || role===metric));
  const deltas = new Map<string,number>();
  for (const c of transfers(point)) {
    const delta = (matches(c.after)-matches(c.before))*c.count;
    deltas.set(c.kind,(deltas.get(c.kind) ?? 0)+delta);
  }
  let value = count(point.before,metric);
  return [...deltas].sort((a,b)=>a[1]-b[1]).map(([kind,delta])=>{
    const start = value;
    value += delta;
    return { kind,start,delta,end:value };
  });
}

export function stepSeries(points: TimelinePoint[], start: string, end: string, metric: Metric) {
  const steps: { day: string; value: number }[] = [];
  for (const p of points) {
    if (p.date > end) break;
    const value = count(p.after,metric);
    if (p.date <= start) steps[0] = {day:start,value};
    else if (value !== steps.at(-1)?.value) steps.push({day:p.date,value});
  }
  const last = steps.at(-1);
  if (last && last.day < end) steps.push({day:end,value:last.value});
  return steps;
}

export function searchMandates(rows: Mandate[], query: string) {
  const q = query.trim().toLowerCase();
  if (!q) return rows;
  const exact = rows.filter(r => r.mandate_id.toLowerCase() === q);
  if (exact.length) return exact;
  return rows.filter(r => r.name?.toLowerCase().includes(q) || r.mandate_id.toLowerCase().includes(q)
    || (r.officer_id !== null && String(r.officer_id) === q));
}

export function roster(rows: Mandate[], group: Group, role: Role | "", status = "") {
  return rows.filter(r => r.roles[group] && (!role || r.roles[group] === role) && (!status || r.status === status))
    .sort((a,b) => {
      const byRole = Number(a.roles[group] === "alternate") - Number(b.roles[group] === "alternate");
      const first = a.history[0], second = b.history[0];
      return byRole || first.date.localeCompare(second.date)
        || Number(first.after === "alternate") - Number(second.after === "alternate")
        || (first.refs[0]?.ordinal ?? Infinity) - (second.refs[0]?.ordinal ?? Infinity)
        || a.mandate_id.localeCompare(b.mandate_id);
    });
}

export function chronology(rows: Mandate[], kind = "", movement?: Movement) {
  const days = new Map<string, { row: Mandate; event: Change; index: number }[]>();
  for (const row of rows) {
    row.history.forEach((event,index) => {
      if (kind === "duty" ? !isDuty(event.kind) : kind && event.kind !== kind) return;
      if (movement && (event.kind !== movement.kind || event.before !== movement.before || event.after !== movement.after)) return;
      const date = event.effective_on ?? event.date;
      if (!days.has(date)) days.set(date, []);
      days.get(date)!.push({ row, event, index });
    });
  }
  return [...days].sort(([a],[b]) => b.localeCompare(a)).map(([date, entries]) => {
    entries.sort((a,b) => {
      const left = a.event.refs?.[0], right = b.event.refs?.[0];
      return (left?.source_id ?? Infinity) - (right?.source_id ?? Infinity)
        || (left?.ordinal ?? Infinity) - (right?.ordinal ?? Infinity);
    });
    const counts = new Map<string,number>();
    for (const { event } of entries) counts.set(event.kind,(counts.get(event.kind) ?? 0)+1);
    return { date, entries, counts:[...counts] };
  });
}
