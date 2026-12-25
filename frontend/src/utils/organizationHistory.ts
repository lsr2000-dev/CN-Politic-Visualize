import type { Scope, Source } from "./dossier.ts";

export type WindowStatus = "future" | "ended" | "active" | "uncertain";
type Period = { start_date: string; end_date: string };
export interface OrganizationEvent {
  id?: string; kind: string; date: string; source_id?: number; locator?: string;
  scope?: string; related_id?: string; related_name?: string; outbound?: boolean;
  owner_name?: string; fields?: Record<string, unknown>; previous?: Record<string, unknown>;
}
export interface LocalTenure {
  tenure_id: number; officer_id: number; officer_name: string; position_title: string;
  start_date: string; end_date: string | null; start_precision?: string; end_precision?: string;
  end_state?: string; status: WindowStatus; duration: [number, number] | null;
  other_organization: boolean;
  issues: string[]; is_acting: boolean; is_concurrent: boolean; is_plural: boolean;
  source_id: number; end_source_id?: number; verified: boolean;
}
export interface HistoricalPosition {
  position_uid: string; seat_id: string; title: string; status: WindowStatus;
  versions: (Period & { title: string; rank_level: string; is_singular: boolean })[];
  changes: OrganizationEvent[]; tenures: LocalTenure[];
}
export interface OrganizationHistory {
  as_of: string; scope: Scope; dataset_version: string; name: string; organization_id: string;
  status: WindowStatus; verification_status?: string; source_id?: number;
  versions: (Period & { name: string; short_name?: string; institution_rank?: string;
    institution_type: string; aliases?: string[] })[];
  events: OrganizationEvent[]; positions: HistoricalPosition[]; active_tenure_ids: number[]; sources: Source[];
}
export interface RegionalDirectory {
  organizations: { id: string; name: string; team: string }[]; dataset_version: string;
}

export function containsDate(period: Period, day: string) {
  return period.start_date <= day && day <= period.end_date;
}

export function findPositions(posts: HistoricalPosition[], search: string) {
  const query = search.trim().toLowerCase();
  if (!query) return posts;
  return posts.filter(p => [p.title, p.position_uid, p.seat_id, ...p.versions.map(v => v.title),
    ...p.tenures.flatMap(t => [t.officer_name, t.officer_id, t.tenure_id, t.position_title])]
    .some(v => String(v).toLowerCase().includes(query)));
}

export function tenureDates(row: LocalTenure) {
  function format(value: string, precision?: string) {
    return value.slice(0, precision === "month" ? 7 : precision === "year" ? 4 : 10);
  }
  const end = row.end_date ? format(row.end_date, row.end_precision) : row.end_state === "unknown" ? "结束待核" : "至今";
  return format(row.start_date, row.start_precision) + " — " + end;
}

export function durationLabel(row: LocalTenure) {
  if (!row.duration) return "时长待核";
  const [min, max] = row.duration;
  if (max === 0) return "";
  return (min === max ? String(max) : min + "–" + max) + " 天";
}
