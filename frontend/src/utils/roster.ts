import type { CentralCommitteeMember } from "@/types";

export function rosterKey(row: CentralCommitteeMember) {
  if (row.officer_id != null) return row.officer_id;
  if (row.roster_ref) return row.roster_ref;
  throw new Error("名册缺少人员 ID 或原文位置");
}

export function combineRoster(members: CentralCommitteeMember[], alternates: CentralCommitteeMember[]) {
  const unique = new Map(members.map(row => [rosterKey(row), row]));
  for (const row of alternates) {
    const member = unique.get(rosterKey(row));
    if (!member) unique.set(rosterKey(row), row);
    // Promotion affects the combined roster only. Preserve the member-only initial count.
    else if (row.initial) unique.set(rosterKey(row), { ...member, initial: true });
  }
  return [...unique.values()];
}
