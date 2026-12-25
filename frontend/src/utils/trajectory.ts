import type { CareerResponse } from "@/types";

export interface TrajectoryStop {
  key: string;
  region_code: string | null;
  region_name: string;
  start_date: string;
  end_date: string | null;
  titles: string[];
  span_ids: number[];
}

export interface TrajectoryResult {
  stops: TrajectoryStop[];
  transitions: number;
  cross_province: number;
  central_entries: number;
}

/** Build a chronological region path from career spans; keep stable tenure IDs, never merge by title. */
export function buildTrajectory(career: CareerResponse): TrajectoryResult {
  const spans = career.lanes
    .flatMap((lane) => lane.spans)
    .slice()
    .sort((a, b) => a.start_date.localeCompare(b.start_date) || a.tenure_id - b.tenure_id);
  const stops: TrajectoryStop[] = [];
  for (const span of spans) {
    const regionCode = span.region_code ?? null;
    const regionName = span.region_name ?? (regionCode ? regionCode : "中央机构");
    const last = stops.at(-1);
    if (last && last.region_code === regionCode) {
      if (span.end_date && (!last.end_date || span.end_date > last.end_date)) {
        last.end_date = span.end_date;
      }
      if (span.title && !last.titles.includes(span.title)) last.titles.push(span.title);
      if (!last.span_ids.includes(span.tenure_id)) last.span_ids.push(span.tenure_id);
      continue;
    }
    stops.push({
      key: `${regionCode ?? "central"}:${span.start_date}:${span.tenure_id}`,
      region_code: regionCode,
      region_name: regionName,
      start_date: span.start_date,
      end_date: span.end_date,
      titles: span.title ? [span.title] : [],
      span_ids: [span.tenure_id],
    });
  }
  let transitions = 0;
  let crossProvince = 0;
  let centralEntries = 0;
  for (let index = 1; index < stops.length; index += 1) {
    const previous = stops[index - 1];
    const current = stops[index];
    if (previous.region_code !== current.region_code) transitions += 1;
    if (previous.region_code && current.region_code && previous.region_code !== current.region_code) {
      crossProvince += 1;
    }
    if (!previous.region_code && current.region_code) centralEntries += 1;
  }
  return { stops, transitions, cross_province: crossProvince, central_entries: centralEntries };
}
