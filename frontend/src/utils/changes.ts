import type { Member, RegionSnapshot } from "@/types";

export const changeStyles = {
  changed: { label: "两期异人", color: "#ad5237" },
  same: { label: "两期同人", color: "#326e74" },
  unknown: { label: "无法比较", color: "#414955" },
};

export function compareLeads(before?: Member | null, after?: Member | null): keyof typeof changeStyles {
  if (!before?.position_uid || before.position_uid !== after?.position_uid ||
      !Number.isInteger(before.officer?.id) || !Number.isInteger(after.officer?.id)) {
    return "unknown";
  }
  return before.officer.id === after.officer.id ? "same" : "changed";
}

export function compareRegions(previous: RegionSnapshot[], current: RegionSnapshot[],
                               team: keyof RegionSnapshot["teams"]) {
  const byCode = new Map(previous.map(region => [region.region_code, region]));
  return new Map(current.map(region => {
    const before = byCode.get(region.region_code)?.headline[team];
    const after = region.headline[team];
    const status = compareLeads(before, after);
    return [region.region_code, { before, after, status, ...changeStyles[status] }];
  }));
}

export function memberText(member?: Member | null) {
  if (!member) return "未收录";
  return [member.officer.name, member.title, member.is_acting && "代理", member.is_concurrent && "兼任"]
    .filter(Boolean).join(" · ");
}

export function dateIssue(start: string, end: string, min: string, max: string) {
  if (end > max) return "时间轴超出数据范围，请向前调整";
  if (end <= min) return "请先将时间轴移至更晚日期";
  if (!start || start < min || start >= end) return "请选择范围内早于时间轴的基准日";
  return "";
}
