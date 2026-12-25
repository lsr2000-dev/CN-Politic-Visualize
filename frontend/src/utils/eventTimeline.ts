/** Place labels independently of the date scale. Never move a data point to fit its label. */
export interface Mark {
  date: string;
  label: string;
  value: number;
  pending: boolean;
  enabled: boolean;
  secondary: boolean;
}
export function dayNumber(day: string) {
  return Date.parse(day) / 86400000;
}

export function dateScale(start: string, end: string, width: number) {
  const left = width < 480 ? 34 : 54;
  const span = Math.max(1,width - 2*left);
  const first = dayNumber(start), days = dayNumber(end)-first;
  return {
    x: (day: string) => days ? left+span*(dayNumber(day)-first)/days : width/2,
    day: (x: number) => new Date((first+Math.round(days*Math.min(1,Math.max(0,(x-left)/span))))*86400000)
      .toISOString().slice(0,10),
  };
}

export function clusterMarks(marks: Mark[], x: (date: string) => number, gap: number) {
  const groups: Mark[][] = [];
  for (const m of marks) {
    const group = groups.at(-1);
    if (!group || x(m.date)-x(group[0].date) >= gap) groups.push([m]);
    else group.push(m);
  }
  return groups;
}

export function zoomAround(days: string[], selected: string): [string,string] | undefined {
  const index = days.indexOf(selected);
  if (index < 0 || days.length < 2) return;
  const low = days[Math.max(0,index-1)];
  const high = days[Math.min(days.length-1,index+1)];
  return [low,high];
}
