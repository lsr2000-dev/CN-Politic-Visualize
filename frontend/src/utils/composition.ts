import type { CentralInstitution, CentralLeader } from "@/types";

/**
 * 合议制领导机构成员构成的口径标签。与党中央政治局/书记处一致，四个系统
 * （国务院、中央军委、全国人大、全国政协）的多席位领导成员机构共用同一套
 * 显示，数值一律来自后端返回的 composition，前端不做人数推算。
 */
const COMPOSITION_LABELS: Record<string, string> = {
  "party:politburo_standing": "中央政治局常委",
  "party:politburo": "中央政治局委员",
  "party:secretariat": "中央书记处书记",
  "government:vice_premiers": "国务院副总理",
  "government:state_councillors": "国务委员",
  "other:military_vice": "中央军委副主席",
  "other:military_members": "中央军委委员",
  "congress:vice_chairs": "全国人大常委会副委员长",
  "cppcc:vice_chairs": "全国政协副主席",
};

export interface CompositionSummary {
  label: string;
  initial: number;
  departed: number;
  added: number;
  current: number;
  eligible: number;
  initialRemaining: number;
}

/**
 * 机构岗位是否已离任，只取后端按当前查看时点给出的岗位任职状态。
 * 中央委员／候补委员的 member_status 是身份变动，不等于机构岗位离任，
 * 不能用于划线或置灰。
 */
export function isPositionDeparted(
  leader: Pick<CentralLeader, "tenure_status"> | null | undefined,
): boolean {
  return leader?.tenure_status === "ended";
}

export function compositionSummary(
  id: string | undefined,
  composition: CentralInstitution["composition"],
): CompositionSummary | null {
  if (!id || !composition) return null;
  const label = COMPOSITION_LABELS[id];
  if (!label) return null;
  const added = composition.added ?? 0;
  return {
    label,
    initial: composition.initial,
    departed: composition.removed,
    added,
    current: composition.current,
    eligible: composition.current,
    initialRemaining: composition.current - added,
  };
}
