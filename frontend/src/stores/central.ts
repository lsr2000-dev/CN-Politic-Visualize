import { computed, ref, watch } from "vue";
import { defineStore } from "pinia";
import { getCentralCommittee, getCentralInstitution, getCentralOrg, getCentralOverview } from "@/api/client";
import { useTimelineStore } from "./timeline";
import type {
  CentralCommittee,
  CentralInstitution,
  CentralInstitutionDetail,
  CentralOrgResponse,
  CentralOverview,
  CentralPartyRole,
} from "@/types";

export const useCentralStore = defineStore("central", () => {
  const timeline = useTimelineStore();
  const overview = ref<CentralOverview | null>(null);
  const org = ref<CentralOrgResponse | null>(null);
  const selectedTeam = ref<string | null>(null);
  const selectedInstitution = ref<CentralInstitution | null>(null);
  const selectedDetail = ref<CentralInstitutionDetail | null>(null);
  const loading = ref(false);
  const detailLoading = ref(false);
  const error = ref<string | null>(null);
  const committeeCache = ref<Record<string, CentralCommittee | null>>({});
  const partyRoleCache = ref<Record<string, CentralPartyRole[]>>({});
  const MAX_CACHE_ENTRIES = 200;
  const loadedDate = ref<string | null>(null);

  function remember<T>(cache: Record<string, T>, key: string, value: T): void {
    cache[key] = value;
    const keys = Object.keys(cache);
    if (keys.length > MAX_CACHE_ENTRIES) {
      for (const old of keys.slice(0, keys.length - MAX_CACHE_ENTRIES)) delete cache[old];
    }
  }

  const isOpen = computed(() => Boolean(selectedTeam.value));
  let orgRequest: AbortController | undefined;
  let detailRequest: AbortController | undefined;
  let overviewRevision = 0;

  async function loadOverview(date: string): Promise<void> {
    const revision = ++overviewRevision;
    try {
      const next = await getCentralOverview(date);
      if (revision === overviewRevision) overview.value = next;
    } catch (caught) {
      if (revision !== overviewRevision) return;
      error.value = caught instanceof Error ? caught.message : "中央机构加载失败";
    }
  }

  async function openTeam(team: string, date: string): Promise<void> {
    close();
    selectedTeam.value = team;
    await refresh(date);
  }

  async function refresh(date: string): Promise<void> {
    if (!selectedTeam.value) return;
    orgRequest?.abort();
    const request = orgRequest = new AbortController();
    loading.value = true;
    error.value = null;
    try {
      const nextOrg = await getCentralOrg(selectedTeam.value, date, request.signal);
      if (request.signal.aborted || date !== timeline.currentDate) return;
      const currentId = selectedInstitution.value?.id;
      org.value = nextOrg;
      loadedDate.value = date;
      if (currentId) {
        const next = nextOrg.institutions.find((item) => item.id === currentId) ?? null;
        await selectInstitution(next, date);
      }
    } catch (caught) {
      if (!request.signal.aborted) error.value = caught instanceof Error ? caught.message : "中央机构加载失败";
    } finally {
      if (!request.signal.aborted) loading.value = false;
    }
  }

  let refreshTimer: number | undefined;

  // Single reactive bridge: every central board follows the global timeline.
  watch(
    () => timeline.currentDate,
    (date) => {
      orgRequest?.abort();
      detailRequest?.abort();
      if (refreshTimer) window.clearTimeout(refreshTimer);
      refreshTimer = window.setTimeout(() => {
        refreshTimer = undefined;
        void refresh(date);
      }, 180);
    },
  );

  function close(): void {
    if (refreshTimer) window.clearTimeout(refreshTimer);
    orgRequest?.abort();
    detailRequest?.abort();
    loading.value = detailLoading.value = false;
    selectedTeam.value = null;
    selectedInstitution.value = null;
    selectedDetail.value = null;
    org.value = null;
  }

  async function selectInstitution(inst: CentralInstitution | null, date: string): Promise<void> {
    detailRequest?.abort();
    detailLoading.value = false;
    selectedInstitution.value = inst;
    selectedDetail.value = null;
    if (!inst) return;
    const request = detailRequest = new AbortController();
    detailLoading.value = true;
    try {
      const next = await getCentralInstitution(inst.id, date, request.signal);
      if (!request.signal.aborted && date === timeline.currentDate) selectedDetail.value = next;
    } catch (caught) {
      if (!request.signal.aborted) error.value = caught instanceof Error ? caught.message : "机构详情加载失败";
    } finally {
      if (!request.signal.aborted) detailLoading.value = false;
    }
  }

  async function loadCommittee(officerId: number, date: string): Promise<CentralCommittee | null> {
    const key = `${officerId}:${date}`;
    if (key in committeeCache.value) return committeeCache.value[key];
    try {
      const response = await getCentralCommittee(officerId, date);
      remember(committeeCache.value, key, response.committee);
      remember(partyRoleCache.value, key, response.party_roles ?? []);
      return response.committee;
    } catch {
      return null;
    }
  }

  function committeeFor(officerId: number, date: string): CentralCommittee | null {
    return committeeCache.value[`${officerId}:${date}`] ?? null;
  }

  function partyRolesFor(officerId: number, date: string): CentralPartyRole[] {
    return partyRoleCache.value[`${officerId}:${date}`] ?? [];
  }

  return {
    overview,
    org,
    selectedTeam,
    selectedInstitution,
    selectedDetail,
    loading,
    detailLoading,
    error,
    loadedDate,
    isOpen,
    loadOverview,
    openTeam,
    refresh,
    close,
    selectInstitution,
    loadCommittee,
    committeeFor,
    partyRolesFor,
  };
});
