export interface QualityIssue {
  id: string;
  group: string;
  code: string;
  subject: string;
  key: string | number;
  title: string;
  detail: string;
  priority: 1 | 2 | 3;
  officer_id: number | null;
  organization_id: string | null;
  position_uid: string | null;
  sources: number[];
  leads?: { source_id: number; locator: string }[];
  links: string[];
  field: string | null;
}

export interface TermQuality {
  dataset_version: string;
  coverage_start: string;
  coverage_end: string;
  as_of: string;
  relations_checked: number;
  checks: Record<string, number>;
  categories: { key: string; label: string; count: number }[];
  issues: QualityIssue[];
  sources: { id: number; title: string; published_at: string | null; url: string | null }[];
}

export const progress = { open: "待处理", working: "核查中", reviewed: "已复核" };
export type ReviewState = keyof typeof progress;
export type ReviewLog = Record<string, { state: ReviewState; note: string; updated: string }>;

export function storageKey(version: string) {
  return "polvis.quality.term20.v1." + version;
}

export function readLog(value: string | null): ReviewLog {
  if (!value) return {};
  const parsed: unknown = JSON.parse(value);
  if (typeof parsed !== "object" || !parsed || Array.isArray(parsed)) throw Error("Invalid review log");
  for (const item of Object.values(parsed)) {
    if (!item || !Object.hasOwn(progress, item.state) || typeof item.note !== "string"
        || typeof item.updated !== "string") throw Error("Invalid review item");
  }
  return parsed as ReviewLog;
}

export function relatedIssues(issue: QualityIssue, rows: QualityIssue[]) {
  const keys = new Set(issue.links);
  return rows.filter(row => {
    if (row.id === issue.id) return false;
    if (issue.subject === "source") return row.sources.includes(Number(issue.key));
    if (row.subject === "source") return issue.sources.includes(Number(row.key));
    return row.links.some(key => keys.has(key) && (!key.startsWith("organization:")
      || issue.subject === "organization" || row.subject === "organization"));
  });
}

export function recordLinks(issue: QualityIssue, report: TermQuality, base: string) {
  const day = issue.group === "consistency" ? report.as_of : report.coverage_end;
  const params = new URLSearchParams({ as_of: day, dataset_version: report.dataset_version });
  const links: { label: string; url: string }[] = [];
  function link(label: string, path: string, id: number | string) {
    links.push({ label, url: base + "/temporal/" + path + "/" + encodeURIComponent(id) + "?" + params });
  }
  if (issue.subject === "tenure" || issue.subject === "mandate") {
    link("字段证据", "evidence/" + issue.subject, issue.key);
  }
  if (issue.position_uid) link("岗位记录", "positions", issue.position_uid);
  if (issue.organization_id) {
    link("机构记录", "organizations", issue.organization_id);
    if (issue.group === "relations") {
      const url = links[links.length - 1].url.replace("?", "/relations?");
      links.push({ label: "机构关系", url });
    }
  }
  if (issue.officer_id != null) link("个人记录", "officers", issue.officer_id);
  return links;
}
