import type { IdentityBand } from "@/utils/dossier";

export type CategoryKey = "party" | "congress" | "government" | "cppcc" | "other";

export type ViewMode = "sidebar" | "floating" | "fullscreen";

export interface Coverage {
  dataset_id: string;
  coverage_start: string;
  coverage_end: string;
  beyond_coverage: boolean;
  status: string;
  disclaimer: string | null;
}

export interface OfficerBrief {
  id: number;
  name: string;
  slug: string;
  gender: string | null;
  birth_year: number | null;
}

export interface Member {
  source?: CareerSpan["source"];
  end_source?: CareerSpan["source"];
  tenure_id: number;
  officer: OfficerBrief;
  title: string;
  category: CategoryKey;
  seat_key: string;
  position_uid?: string;
  seat_rank: number;
  region_code: string | null;
  region_name: string | null;
  region_short_name: string | null;
  rank_level: string;
  rank_label: string;
  is_acting: boolean;
  is_concurrent: boolean;
  is_plural: boolean;
  start_date: string;
  end_date: string | null;
  start_precision: string;
  duration_days: number;
  is_incumbent: boolean;
  is_provisional: boolean;
  is_roster_snapshot: boolean;
  is_future?: boolean;
  status: string;
  status_label: string;
  exit_reason: string | null;
  exit_reason_label: string | null;
  verified: boolean;
}

export interface Team {
  key: CategoryKey;
  label: string;
  members: Member[];
  vacant?: boolean;
}

export interface Teams {
  party: Team;
  congress: Team;
  government: Team;
  cppcc: Team;
}

export interface RegionMetrics {
  party_days: number;
  governor_days: number;
  party_count: number;
  governor_count: number;
  filled: number;
  acting: number;
}

export interface RegionSnapshot {
  region_code: string;
  region_name: string;
  short_name: string;
  level: string;
  centroid: [number, number] | null;
  teams: Teams;
  headline: Record<"party" | "government" | "congress" | "cppcc", Member | null>;
  filled: number;
  member_count: number;
  acting_count: number;
  metrics: RegionMetrics;
}

export interface SnapshotStats {
  region_count: number;
  member_count: number;
  acting_count: number;
  regions_with_gaps: number;
}

export interface SnapshotResponse {
  as_of: string;
  coverage: Coverage;
  stats: SnapshotStats;
  regions: RegionSnapshot[];
}

export interface RegionDetailResponse {
  as_of: string;
  coverage: Coverage;
  region: RegionSnapshot;
}

export interface RegionOut {
  code: string;
  name: string;
  short_name: string;
  level: string;
  parent_code: string | null;
  centroid: [number, number] | null;
  sort_order: number;
}

export interface SeatSpan extends Member {
  officer_name: string;
  officer_id: number;
  gap_before_days: number | null;
  is_current: boolean;
  is_future: boolean;
  event_type: string | null;
  event_label: string | null;
  event_date: string | null;
}

export interface RegionTimelineSpan extends Member {
  officer_name: string;
  officer_id: number;
}

export interface RegionTimelineLane {
  key: string;
  category: CategoryKey;
  title: string;
  label: string;
  rank: number;
  spans: RegionTimelineSpan[];
}

export interface RegionTimelineResponse {
  region_code: string;
  region_name: string;
  from: string;
  to: string;
  lanes: RegionTimelineLane[];
}

export interface SeatHistoryResponse {
  region_code: string;
  region_name: string;
  seat_key: string;
  title: string;
  category: CategoryKey;
  as_of: string;
  spans: SeatSpan[];
  holder_count: number;
  acting_count: number;
  incumbent: Member | null;
  vacant: boolean;
}

export interface Officer {
  id: number;
  slug: string;
  name: string;
  gender: string | null;
  birth_year: number | null;
  birth_year_verified?: boolean;
  birth_month?: number | null;
  profile_evidence?: Array<{
    source_id: number;
    fields: string[];
    locator: string;
    source: { title: string; url: string; publisher: string; published_at?: string };
  }>;
  aliases?: string[];
  native_place: string | null;
  ethnicity: string | null;
  party_join_date: string | null;
  work_start_date: string | null;
  education: string | null;
  degree: string | null;
  school: string | null;
  bio: string | null;
  portrait_url: string | null;
  is_deceased: boolean;
}

export interface OfficerEvent {
  id: number;
  event_type: string;
  event_date: string;
  title: string;
  description: string | null;
  source_url: string | null;
  source_title: string | null;
  verified: boolean;
}

export interface OfficerProfileResponse {
  officer: Officer;
  current: Member[];
  previous: Member | null;
  next: Member | null;
  identity_bands: IdentityBand[];
  events: OfficerEvent[];
  status: string;
  status_label: string;
  stats: {
    position_count: number;
    province_count: number;
    acting_count: number;
    first_start: string | null;
    latest_end: string | null;
  };
  as_of: string;
  coverage: Coverage;
}

export interface CareerSpan extends Member {
  end_precision: string | null;
  source: { id: number; title: string; publisher: string | null; url: string | null; confidence: string | null; event_date?: string | null; published_at?: string | null; locator?: string | null } | null;
  end_source?: CareerSpan["source"];
  lane_key: string;
  officer_name: string;
  officer_id: number;
  org_name: string | null;
  clipped_start: string;
}

export interface CareerLane {
  key: string;
  label: string;
  full_label: string;
  order: number;
  spans: CareerSpan[];
}

export interface CareerResponse {
  officer: Officer;
  range: {
    from: string;
    to: string;
    coverage_end: string;
    requested_to: string | null;
  };
  lanes: CareerLane[];
  identity_bands: IdentityBand[];
  events: OfficerEvent[];
  context: {
    previous: Member | null;
    next: Member | null;
    status: string;
    status_label: string;
  } | null;
  summary: {
    span_count: number;
    province_count: number;
    acting_count: number;
    total_days: number;
  };
  coverage: Coverage;
}

export interface CategoryInfo {
  key: CategoryKey;
  label: string;
  order: number;
  accent: string;
}

export interface MetricInfo {
  key: MetricKey;
  label: string;
  unit: string;
  kind: "continuous" | "discrete";
}

export interface EventInfo {
  date: string;
  type: string;
  label: string;
  description: string;
}

export interface DatasetInfo {
  id: string;
  coverage_start: string;
  coverage_end: string;
  plenum_date: string | null;
  status: string;
  disclaimer: string | null;
  counts: Record<string, number>;
}

export interface CentralTeamTerm {
  ordinal: number;
  label: string;
  start: string;
  end: string | null;
  anchor: string;
}

export interface Vocabulary {
  committee_roles: Record<string, string>;
  committee_actions: Record<string, string>;
  relation_types: Record<string, string>;
  relation_start_basis: Record<string, string>;
  organization_status: Record<string, string>;
  position_status: Record<string, string>;
  organization_events: Record<string, string>;
  verification_status: Record<string, string>;
  temporal_scope: import("@/utils/dossier").Scope;
  resume_kinds: Record<string, string>;
  experience_status: Record<string, string>;
  evidence_status: Record<string, string>;
  evidence_stance: Record<string, string>;
  terms: Array<{ ordinal: number; label: string; start: string; end: string }>;
  central_term_series: Record<string, CentralTeamTerm[]>;
  central_team_terms: Record<string, string>;
  identity_types: Record<string, { label: string; rank: string }>;
  committee_types: Record<string, { label: string }>;
  party_categories: Record<string, string>;
  institution_types: Record<string, { label: string; short: string }>;
  group_labels: Record<string, string>;
  ranks: Record<string, string>;
  person_status: Record<string, string>;
  tenure_status: Record<string, string>;
  identity_status: Record<string, string>;
}

export interface MetaResponse {
  dataset: DatasetInfo;
  categories: CategoryInfo[];
  metrics: MetricInfo[];
  events: EventInfo[];
  geo: { geojson: string; adcode_property: string; name_property: string };
  timezone: string;
  generated_at: string;
}

export interface CompareResponse {
  as_of: string;
  coverage: Coverage;
  regions: RegionSnapshot[];
}

export interface DiffMemberSummary {
  officer_id: number;
  name: string;
  title: string | null;
  position_uid?: string | null;
  tenure_id?: number | null;
  is_acting?: boolean;
  is_concurrent?: boolean;
}

export interface RegionDiffChange {
  region_code: string;
  region_name: string;
  short_name: string;
  team: "party" | "congress" | "government" | "cppcc";
  label: string;
  kind: "filled" | "vacated" | "changed";
  before: DiffMemberSummary[];
  after: DiffMemberSummary[];
  verified: boolean;
}

export interface CommitteeDiffEvent {
  mandate_id: string;
  officer_id: number | null;
  name: string | null;
  kind: string;
  date: string;
  before: string | null;
  after: string | null;
  reason: string | null;
  refs: { source_id: number; [key: string]: unknown }[];
  verified: boolean;
}

export interface OrganizationDiffChange {
  id: string;
  organization_id?: string;
  organization_name?: string;
  position_id?: number;
  kind: string;
  effective_on: string;
  fields: Record<string, unknown>;
  source_id: number | null;
  verified: boolean;
}

export interface RelationDiffItem {
  id: string;
  from_org: string;
  to_org: string;
  from_name: string;
  to_name: string;
  kind: string | null;
  start_date: string;
  end_date: string | null;
  source_id: number | null;
  verified: boolean;
}

export interface TenureDiffChange {
  tenure_id: number;
  officer_id: number;
  officer_name: string;
  position_uid: string | null;
  title: string | null;
  kind: "appointed" | "departed";
  start_date: string;
  end_date: string | null;
  end_precision: string | null;
  verified: boolean;
  source_id: number | null;
  end_source_id: number | null;
}

export interface TemporalDiff {
  before: string;
  after: string;
  dataset_version: string;
  scope: { coverage_start: string; coverage_end: string };
  basis: string;
  notes: string[];
  summary: {
    regions: { changed_regions: number; changed_teams: number; by_team: Record<string, number> };
    committee: { events: number; by_kind: Record<string, number>; pending: number };
    organizations: number;
    relations: { added: number; removed: number };
    tenures: { events: number; by_kind: Record<string, number>; pending: number };
  };
  regions: { changes: RegionDiffChange[] };
  committee: {
    groups_before: Record<string, Record<string, number>>;
    groups_after: Record<string, Record<string, number>>;
    events: CommitteeDiffEvent[];
  };
  organizations: OrganizationDiffChange[];
  relations: { added: RelationDiffItem[]; removed: RelationDiffItem[] };
  tenures: { changes: TenureDiffChange[] };
}

export interface DirectoryItem {
  officer_id: number;
  name: string;
  aliases?: string[];
  gender: string | null;
  birth_year: number | null;
  birth_year_verified?: boolean;
  native_place: string | null;
  current_title: string | null;
  region_code: string | null;
  region_name: string | null;
  category: CategoryKey | null;
  rank_level: string;
  rank_label: string;
  start_date: string | null;
  end_date: string | null;
  start_precision: string | null;
  status: string;
  status_label: string;
  status_date: string | null;
  status_title: string | null;
  previous_title: string | null;
  previous_rank_label: string | null;
  next_title: string | null;
  next_rank_label: string | null;
  central_committee: CentralCommittee | null;
  party_roles: CentralPartyRole[];
  source_count: number;
  verified: boolean;
  updated_at: string;
}

export interface CoverageCategory {
  provinces: number;
  total: number;
  ratio: number;
}

export interface CoverageRegion {
  region_code: string;
  region_name: string;
  short_name: string;
  filled: number;
  principal_complete: boolean;
  categories: Record<string, boolean>;
  member_count: number;
  roster_snapshots: number;
}

export interface CoverageCheckpoint {
  date: string;
  provinces_complete: number;
  principal_coverage: number;
}

export interface CoverageVacancy {
  region_code: string;
  region_name: string;
  category: CategoryKey;
  reason: string;
  date: string;
}

export interface CoverageResponse {
  as_of: string;
  dataset_version: string;
  plenum_date: string;
  provinces_total: number;
  provinces_complete: number;
  provinces_accounted: number;
  principal_coverage: number;
  checkpoints: CoverageCheckpoint[];
  vacancies: CoverageVacancy[];
  category_coverage: Record<string, CoverageCategory>;
  principal_slots: number;
  principal_slots_filled: number;
  tenures: number;
  officers: number;
  events: number;
  verified_tenures: number;
  verified_ratio: number;
  roster_snapshots: number;
  regions: CoverageRegion[];
}

export interface DirectoryResponse {
  items: DirectoryItem[];
  total: number;
  page: number;
  page_size: number;
  as_of: string;
  dataset_version: string;
  coverage: CoverageResponse;
  updated_at: string;
}

export type MetricKey =
  | "party_days"
  | "governor_days"
  | "party_count"
  | "governor_count"
  | "filled";

export interface GeoFeatureProperties {
  adcode: number;
  name: string;
  center: [number, number];
  centroid: [number, number];
  level: string;
}

export interface GeoJson {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    properties: GeoFeatureProperties;
    geometry: unknown;
  }>;
}

export interface CentralCommittee {
  term: number;
  term_label: string;
  type: "member" | "alternate";
  status: "active" | "expelled" | "retired" | "deceased" | "resigned" | "term_ended" | "review_pending";
  label: string;
  status_label: string;
  status_note?: string;
}

export interface CentralPartyRole {
  term: number;
  term_label: string;
  role:
    | "politburo_standing"
    | "politburo_member"
    | "secretariat_member"
    | "discipline_secretary"
    | "military_chair"
    | "military_vice_chair"
    | "military_member";
  label: string;
  status: "active" | "expelled" | "retired" | "deceased" | "term_ended";
}

export interface CentralLeader {
  /** 机构岗位任职状态（按查看时点）；划线与在任人数只取这个字段。 */
  tenure_status?: "active" | "future" | "ended" | "uncertain";
  tenure_status_label?: string;
  is_acting?: boolean;
  full_title: string;
  verified?: boolean;
  is_concurrent?: boolean;
  is_plural?: boolean;
  source?: CareerSpan["source"];
  end_source?: CareerSpan["source"];
  source_locator?: string | null;
  end_locator?: string | null;
  tenure_id?: number;
  officer_slug?: string;
  name: string;
  title: string;
  seat_id?: string;
  position_uid?: string;
  start_date: string;
  end_date: string | null;
  seat_type: string;
  central_committee: CentralCommittee | null;
  party_roles: CentralPartyRole[];
  primary_post: string | null;
  officer_id: number | null;
  birth_year?: number | null;
  native_place?: string | null;
  rank_level?: string | null;
  rank_label?: string | null;
  rank_override?: string | null;
  concurrent_titles?: string[];
  /** 中央委员／候补委员身份变动状态，不是机构岗位离任状态。 */
  member_status?: string;
  member_status_label?: string;
}

export interface CentralTeamScopeSource {
  id: number;
  publisher?: string | null;
  title: string;
  url: string;
  published_at?: string | null;
  source_type?: string | null;
}

export interface CentralTeamScope {
  title: string;
  term?: string;
  nature?: string;
  functions?: string;
  classification_note?: string;
  scope_note?: string;
  budget_note?: string;
  counts?: Record<string, number>;
  count_notes?: Record<string, string>;
  group_notes?: Record<string, string>;
  sources?: CentralTeamScopeSource[];
  excluded?: { name: string; reason: string }[];
  gaps?: string[];
}

export interface CentralInstitution {
  id: string;
  parent_id: string | null;
  team: "party" | "congress" | "president" | "government" | "military" | "cppcc" | "other";
  group_type: string;
  /** Presentation section within a team; military keeps group_type="military". */
  section?: string;
  section_order?: number;
  institution_type: string;
  name: string;
  short_name: string;
  institution_rank: string;
  level: number;
  sort_order: number;
  created_at?: string | null;
  valid_from?: string | null;
  valid_to?: string | null;
  status?: string;
  status_at?: string;
  party_category?: string | null;
  aliases?: string[];
  verification_status?: "verified" | "provisional" | "unverified";
  nature?: string;
  counted?: boolean;
  hidden?: boolean;
  source_ids?: number[];
  data_note?: string;
  pending_fields?: string[];
  party_organization?: boolean;
  temporary?: boolean;
  leaders: CentralLeader[];
  elected_members?: CentralLeader[];
  roster_members?: CentralLeader[];
  composition?: {
    initial: number;
    removed: number;
    added: number;
    current: number;
    display: string;
  };
  membership_changes?: {
    event: string;
    change_type: "removed" | "added";
    label: string;
    members: string[];
  }[];
  leader: CentralLeader | null;
}

export interface CentralTeamSummary {
  key: string;
  label: string;
  short: string;
  color: string;
  count: number;
  leader: CentralLeader | null;
  term?: CentralTeamTerm | null;
  term_label?: string | null;
  terms?: CentralTeamTerm[];
}

export interface CentralOverview {
  as_of: string;
  coverage_start: string;
  team_coverage?: Record<string, { start: string; end: string; status: string }>;
  teams: Record<string, CentralTeamSummary>;
  term_anchors?: Record<string, CentralTeamTerm[]>;
  other: Array<{ key: string; label: string; count: number; color: string }>;
  coverage: { required: number; filled: number; missing: number; ratio: number };
}

export interface CentralOrgResponse {
  team: string;
  as_of: string;
  term?: CentralTeamTerm | null;
  term_label?: string | null;
  terms?: CentralTeamTerm[];
  scope?: CentralTeamScope | null;
  institutions: CentralInstitution[];
}

export interface CentralCommitteeResponse {
  officer_id: number;
  name: string;
  as_of: string;
  committee: CentralCommittee | null;
  party_roles: CentralPartyRole[];
}

export interface CentralCommitteeStats {
  term: number;
  term_label: string;
  elected_members: number | null;
  elected_alternates: number | null;
  probation_members: number;
  initial_members: number;
  departed_members: number;
  replacement_members: number;
  initial_members_remaining: number;
  member_list_collected: number;
  alternate_list_collected: number;
  initial_alternates?: number;
  departed_alternates?: number;
  promoted_alternates?: number;
  current_alternates?: number;
  under_investigation_alternates?: number;
  alternate_expelled?: number;
  alternate_removed?: number;
  alternate_deceased?: number;
  initial_alternates_remaining?: number;
  recorded_members: number;
  recorded_alternates: number;
  active_members: number;
  current_members: number;
  actual_members: number;
  resigned_members: number;
  deceased_members: number;
  actual_alternates: number;
  actual_total: number;
  expelled_members: number;
  expelled_alternates: number;
  under_investigation: number;
  pending_confirmation_members?: number;
  pending_confirmation_alternates?: number;
  recorded_total: number;
}

export interface CentralCommitteeMember {
  evidence: Array<{
    source_id: number;
    ordinal?: number;
    event_date?: string | null;
    scope: "election" | "promotion" | "resigned" | "expelled" | "removed" | "review" | "suspension" | "deceased" | "probation" | "judicial" | "profile" | "discipline_notice";
    title: string;
    publisher: string;
    published_at: string;
    url: string;
    review?: string;
  }>;
  name: string;
  type: "member" | "alternate";
  officer_id: number | null;
  roster_ref?: string | null;
  initial?: boolean;
  replacement?: boolean;
  status: string;
  status_label?: string;
  birth_year: number | null;
  native_place: string | null;
  gender?: string | null;
  ethnicity?: string | null;
  party_join_date?: string | null;
}

export interface CentralInstitutionDetail extends CentralInstitution {
  schema_version?: number;
  entity_type?: "central" | "province" | "prefecture" | "county" | "subordinate";
  term?: CentralTeamTerm | null;
  term_label?: string | null;
  sections?: { key: string; label: string; available: boolean }[];
  children?: Partial<CentralInstitution>[];
  leader_history?: CentralLeader[];
  history: CentralLeader[];
  seats?: Array<{
    id: string; title: string; is_principal?: boolean;
    leaders: CentralLeader[]; history: CentralLeader[];
  }>;
  committee_stats?: CentralCommitteeStats | null;
  committee_members?: {
    term: number;
    term_label: string;
    members: CentralCommitteeMember[];
  } | null;
  committee_alternates?: {
    term: number;
    term_label: string;
    members: CentralCommitteeMember[];
  } | null;
}
export interface QualityReport {
  dataset: string;
  verified_tenures: number;
  terms: { term: number; label: string; total: number; linked: number; documented: number }[];
  rows: {
    group: "roster" | "people" | "tenures" | "identities" | "organizations";
    end_source_id?: number;
    verified?: boolean; position_uid?: string;
    key: string; title: string; detail: string; issues: string[]; sources: number[];
    officer_id: number | null; term: number | null; region: string | null;
    initial?: boolean; related?: string[];
  }[];
  sources: {
    id: number; title: string; publisher: string; official: boolean;
    published_at: string | null; url: string | null;
  }[];
  total?: number;
  page?: number;
  page_size?: number;
  counts?: Record<string, number>;
  issues?: string[];
  regions?: string[];
  missing?: number;
  refs?: Record<string, number>;
}
