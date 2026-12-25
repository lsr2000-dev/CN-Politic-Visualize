import dayjs from "dayjs";

export type TimelineStepUnit = "day" | "month" | "year";

/** Shift a timeline date by one unit and clamp it to the navigable range. */
export function shiftTimelineDate(
  current: string,
  unit: TimelineStepUnit,
  amount: number,
  start: string,
  end: string,
): string {
  const next = dayjs(current).add(amount, unit).format("YYYY-MM-DD");
  if (next < start) return start;
  if (next > end) return end;
  return next;
}
