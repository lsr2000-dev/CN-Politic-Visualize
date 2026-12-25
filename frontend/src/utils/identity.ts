import type { IdentityBand } from "./dossier";

const IDENTITY_COLORS: Record<string, string> = {
  politburo_standing: "#d8a84e",
  politburo_member: "#c96a45",
  secretariat_member: "#b08a4a",
  discipline_secretary: "#c85a52",
  member: "#5c8a76",
  alternate: "#4d7ea8",
  discipline_member: "#8d7cc4",
};

export function identityColor(role: string, track = ""): string {
  if (track.includes("discipline")) {
    if (role === "alternate") return "#6a8fb8";
    return "#8d7cc4";
  }
  return IDENTITY_COLORS[role] ?? "#8d7cc4";
}

export function identityBandPeriod(band: IdentityBand): string {
  const text = (value: string | null, precision: string | null | undefined, fallback: string) => {
    if (!value) return fallback;
    return value.slice(0, precision === "year" ? 4 : precision === "month" ? 7 : 10);
  };
  const start = text(band.start_date, band.start_precision, "起点待核");
  const missing = band.end_state === "unknown" ? "结束待核"
    : band.kind === "membership" ? "截至观察日" : "至今";
  return start + " — " + text(band.end_date, band.end_precision, missing);
}
