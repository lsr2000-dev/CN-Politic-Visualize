import type { CategoryKey } from "@/types";

export interface SeatContext {
  regionCode: string;
  regionName: string;
  seatKey: string;
  title: string;
  category: CategoryKey;
}
export type Detail =
  | { kind:"officer"; id:number; date:string }
  | { kind:"seat"; context:SeatContext; date:string };

export function detailKey(item:Detail) {
  return JSON.stringify(item.kind==="officer" ? ["officer",item.id,item.date]
    : ["seat",item.context.regionCode,item.context.seatKey,item.date]);
}

export function visitDetail(trail:Detail[], next:Detail) {
  const key=detailKey(next);
  const i=trail.findIndex(d=>detailKey(d)===key);
  return i<0 ? [...trail,next] : trail.slice(0,i+1);
}

export type Panel = "graph" | "evolution" | "quality" | "help" | "compare";
export interface Route {
  directory:boolean;
  search:boolean;
  panel:Panel | null;
  graph:{root?:string;team?:string} | null;
  details:Detail[];
}

export function routePath(r:Route) {
  return [...(r.directory?["directory"]:[]),
    ...(r.search?["search"]:[]),
    ...(r.panel ? [JSON.stringify([r.panel,r.graph?.root,r.graph?.team])] : []),
    ...r.details.map(detailKey)];
}

function isParent(parent:string[], child:string[]) {
  return parent.length<child.length && parent.every((key,i)=>child[i]===key);
}

/** No negative step may cross the entry that started this application session. */
export function historyStep(pages:Route[], index:number, next:Route) {
  const path=routePath(next);
  const previous=routePath(pages[index]);
  const same=(other:string[])=>path.length===other.length && path.every((key,i)=>key===other[i]);
  if (same(previous)) return 0;
  if (!isParent(path,previous)) return 1;
  for (let i=index-1;i>=0;i--) {
    const prior=routePath(pages[i]);
    if (same(prior)) return i-index;
    if (!isParent(path,prior)) break;
  }
  return 0;
}
