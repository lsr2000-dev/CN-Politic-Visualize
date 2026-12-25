import type { CentralTeamTerm, Vocabulary } from "@/types";

/**
 * Resolve the vocabulary term series followed by a central team.  The backend
 * owns both the series and the team alias map; the UI never renumbers terms.
 */
export function centralTeamTermSeries(
  vocabulary: Vocabulary | null | undefined,
  team: string | null | undefined,
): CentralTeamTerm[] {
  if (!vocabulary || !team) return [];
  const series = vocabulary.central_team_terms?.[team];
  if (!series) return [];
  return vocabulary.central_term_series?.[series] ?? [];
}

export function centralTeamTermAt(
  vocabulary: Vocabulary | null | undefined,
  team: string | null | undefined,
  day: string,
): CentralTeamTerm | null {
  let current: CentralTeamTerm | null = null;
  for (const term of centralTeamTermSeries(vocabulary, team)) {
    if (term.anchor <= day) current = term;
  }
  return current;
}

export function centralTermRange(term: CentralTeamTerm): string {
  return term.end ? `${term.start} 至 ${term.end}` : `${term.start} 至今`;
}
