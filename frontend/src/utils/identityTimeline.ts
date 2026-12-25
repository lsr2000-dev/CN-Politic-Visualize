import type { IdentityBand } from "./dossier";

export interface IdentitySegment {
  key: string;
  role: string;
  label: string;
  start_date: string;
  end_date: string | null;
  bands: IdentityBand[];
}

export interface IdentityTrack {
  key: string;
  label: string;
  segments: IdentitySegment[];
  bands: IdentityBand[];
}

const ROLE_PRIORITY: Record<string, number> = {
  alternate: 10,
  member: 20,
  discipline_member: 20,
  politburo_member: 30,
  politburo_standing: 40,
};

const TRACK_ORDER = ["central_party", "central_discipline"];

function dayNumber(value: string): number {
  return Date.parse(value + "T00:00:00Z") / 86400000;
}

function dateString(value: number): string {
  return new Date(value * 86400000).toISOString().slice(0, 10);
}

function trackKey(band: IdentityBand): string {
  if (band.track) return band.track;
  if (band.role === "discipline_member") return "central_discipline";
  if (band.organization_id?.startsWith("local")) return `local_party:${band.organization_id}`;
  if (band.organization_id && band.organization_id !== "party:central_committee"
      && band.organization_id !== "party:politburo"
      && band.organization_id !== "party:politburo_standing"
      && band.organization_id !== "party:discipline") {
    return `local_party:${band.organization_id}`;
  }
  return "central_party";
}

function trackLabel(key: string, bands: IdentityBand[]): string {
  const label = bands.find(band => band.track_label)?.track_label;
  if (label) return label;
  if (key === "central_party") return "中央党内身份";
  if (key === "central_discipline") return "中央纪委身份";
  if (key.startsWith("local_party:")) return "地方党委身份";
  if (key.startsWith("local_discipline:")) return "地方纪委身份";
  return key;
}

function priority(band: IdentityBand): number {
  return ROLE_PRIORITY[band.role] ?? 0;
}

function buildSegments(track: string, bands: IdentityBand[]): IdentitySegment[] {
  const boundaries = new Set<number>();
  for (const band of bands) {
    if (!band.start_date) continue;
    boundaries.add(dayNumber(band.start_date));
    if (band.end_date) boundaries.add(dayNumber(band.end_date) + 1);
  }
  const sorted = [...boundaries].sort((a, b) => a - b);
  const segments: IdentitySegment[] = [];
  for (let i = 0; i < sorted.length; i++) {
    const startDay = sorted[i];
    const next = sorted[i + 1];
    const start = dateString(startDay);
    const end = next === undefined ? null : dateString(next - 1);
    const active = bands.filter(band =>
      !!band.start_date && band.start_date <= start &&
      (!band.end_date || band.end_date >= start))
      .sort((a, b) => priority(b) - priority(a) ||
        (b.start_date ?? "").localeCompare(a.start_date ?? ""));
    const winner = active[0];
    if (!winner) continue;
    const roleBands = active.filter(band => band.role === winner.role);
    const last = segments.at(-1);
    if (last && last.role === winner.role && last.end_date &&
        dayNumber(last.end_date) + 1 === startDay) {
      last.end_date = end;
      last.bands.push(...roleBands.filter(band => !last.bands.includes(band)));
      continue;
    }
    segments.push({
      key: `${track}:${winner.role}:${start}`,
      role: winner.role,
      label: winner.role_label || winner.base_label || winner.role,
      start_date: start,
      end_date: end,
      bands: roleBands,
    });
  }
  return segments;
}

/** Collapse overlapping identity bands into highest-role segments per track.
 *  Central identities form one strip; local identities stay on a separate
 *  strip only when a person concurrently holds a local committee identity. */
export function identityTracks(bands: IdentityBand[]): IdentityTrack[] {
  const grouped = new Map<string, IdentityBand[]>();
  for (const band of bands) {
    if (!band.start_date) continue;
    const key = trackKey(band);
    if (!grouped.has(key)) grouped.set(key, []);
    grouped.get(key)!.push(band);
  }
  const tracks: IdentityTrack[] = [...grouped.entries()].map(([key, rows]) => ({
    key,
    label: trackLabel(key, rows),
    bands: rows,
    segments: buildSegments(key, rows),
  })).filter(track => track.segments.length);
  const order = (key: string) => {
    const index = TRACK_ORDER.indexOf(key);
    if (index >= 0) return index;
    return key.startsWith("local_party:") ? 10 : 20;
  };
  tracks.sort((a, b) => order(a.key) - order(b.key) || a.key.localeCompare(b.key));
  return tracks;
}

export function segmentPeriod(segment: Pick<IdentitySegment, "start_date" | "end_date">): string {
  return segment.start_date + " — " + (segment.end_date ?? "至今");
}
