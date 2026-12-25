export type MeetingKind =
  | "congress"
  | "plenum"
  | "conference"
  | "politburo"
  | "standing_committee"
  | "cr_group"
  | "work_conference";

export interface MeetingSource {
  id?: string;
  title?: string;
  publisher?: string;
  url?: string;
}

export interface MeetingDetail {
  theme?: string;
  documents?: string;
  personnel?: string;
}

export interface MeetingEntry {
  id: string;
  kind: MeetingKind;
  term: number;
  session?: number | null;
  name: string;
  short: string;
  start: string;
  end: string;
  location?: string;
  theme?: string;
  documents?: string;
  personnel?: string;
  detail?: MeetingDetail;
  sources?: MeetingSource[];
}

export interface MeetingExcludedNote {
  name: string;
  start: string;
  end: string;
  reason: string;
}

export interface MeetingDataset {
  title: string;
  scope: string;
  counts: {
    total: number;
    congresses: number;
    plenums: number;
    conferences: number;
    politburo_meetings: number;
    standing_committees: number;
    cr_groups: number;
    work_conferences: number;
  };
  terms: number[];
  excluded_notes: MeetingExcludedNote[];
  source_files?: string[];
  meetings: MeetingEntry[];
}

export interface MeetingFilters {
  term?: number | null;
  kind?: MeetingKind | "";
  query?: string;
}

export interface MeetingTermGroup {
  term: number;
  label: string;
  meetings: MeetingEntry[];
}

const TERM_NAMES: Record<number, string> = {
  8: "八",
  9: "九",
  10: "十",
  11: "十一",
  12: "十二",
  13: "十三",
  14: "十四",
  15: "十五",
  16: "十六",
  17: "十七",
  18: "十八",
  19: "十九",
  20: "二十",
};

export function termLabel(term: number): string {
  return `${TERM_NAMES[term] ?? term}届`;
}

const KIND_LABELS: Record<string, string> = {
  congress: "全国代表大会",
  plenum: "中央全会",
  conference: "全国代表会议",
  politburo: "政治局会议",
  politburo_meeting: "政治局会议",
  standing_committee: "政治局常委会议",
  cr_group: "文革碰头会",
  work_conference: "中央工作会议",
};

export function kindLabel(kind: MeetingKind | string): string {
  const key = String(kind ?? "").trim().toLowerCase();
  return KIND_LABELS[key] ?? "其他会议";
}

export function formatDateRange(start: string, end: string): string {
  const startYear = start.slice(0, 4);
  const endYear = end.slice(0, 4);
  const startMonthDay = start.slice(5).replace("-", ".");
  const endMonthDay = end.slice(5).replace("-", ".");
  if (start === end) return `${startYear}.${startMonthDay}`;
  if (startYear === endYear) return `${startYear}.${startMonthDay}–${endMonthDay}`;
  return `${startYear}.${startMonthDay}–${endYear}.${endMonthDay}`;
}

export function filterMeetings(meetings: MeetingEntry[], filters: MeetingFilters = {}): MeetingEntry[] {
  const query = (filters.query ?? "").trim().toLowerCase();
  return meetings.filter((meeting) => {
    if (filters.term != null && meeting.term !== filters.term) return false;
    if (filters.kind && meeting.kind !== filters.kind) return false;
    if (!query) return true;
    const haystack = [
      meeting.short,
      meeting.name,
      meeting.start,
      meeting.end,
      meeting.location ?? "",
      meeting.theme ?? "",
      meeting.documents ?? "",
      meeting.personnel ?? "",
    ].join("\n").toLowerCase();
    return haystack.includes(query);
  });
}

export function groupMeetingsByTerm(meetings: MeetingEntry[]): MeetingTermGroup[] {
  const groups = new Map<number, MeetingEntry[]>();
  for (const meeting of meetings) {
    const items = groups.get(meeting.term) ?? [];
    items.push(meeting);
    groups.set(meeting.term, items);
  }
  return [...groups.entries()]
    .sort(([a], [b]) => a - b)
    .map(([term, items]) => ({ term, label: termLabel(term), meetings: items }));
}

export function termYearRange(meetings: MeetingEntry[]): string {
  if (!meetings.length) return "";
  const first = meetings[0].start.slice(0, 4);
  const last = meetings[meetings.length - 1].end.slice(0, 4);
  return first === last ? first : `${first}–${last}`;
}
