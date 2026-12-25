import { dayNumber } from "./eventTimeline.ts";

interface Dates { start_date:string; end_date:string|null }

/** The layout clips drawing coordinates only. Labels retain the original dates. */
export function careerAxis(from:string, to:string) {
  const start = dayNumber(from), end = dayNumber(to)+1;
  const percent = (day:number) => 100*(day-start)/(end-start);
  const ticks = [];
  for (let year=Number(from.slice(0,4))+1; year<=Number(to.slice(0,4)); year++) {
    const left = percent(dayNumber(year+"-01-01"));
    if (left<97) ticks.push({year,left});
  }
  function place<T extends Dates>(spans:T[]) {
    const ends:number[]=[];
    const positioned = [...spans].sort((a,b)=>a.start_date.localeCompare(b.start_date)).flatMap(span=>{
      const a = Math.max(start,dayNumber(span.start_date));
      const b = span.end_date ? Math.min(end,dayNumber(span.end_date)+1) : end;
      if (b<=a) return [];
      let row = ends.findIndex(previous=>previous<=a);
      if (row===-1) row=ends.length;
      ends[row]=b;
      return [{span,row,left:percent(a),width:percent(b)-percent(a)}];
    });
    return {positioned,rows:ends.length};
  }
  return {ticks,place,cutoff:(date:string)=>Math.max(0,Math.min(100,percent(dayNumber(date)+1)))};
}
