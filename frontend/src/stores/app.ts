import { computed, ref, shallowRef } from "vue";
import { defineStore } from "pinia";
import { visitDetail, type Detail, type SeatContext } from "@/utils/navigation";
import { getMeta, getVocabulary } from "@/api/client";
import type {
  GeoJson,
  MetaResponse,
  Vocabulary,
} from "@/types";
import { useMapStore } from "./map";
import { useTimelineStore } from "./timeline";

export const useAppStore = defineStore("app", () => {
  const meta = ref<MetaResponse | null>(null);
  const vocabulary = ref<Vocabulary | null>(null);
  const geo = shallowRef<GeoJson | null>(null);
  const ready = ref(false);
  const booting = ref(false);
  const bootError = ref<string | null>(null);
  const searchOpen = ref(false);
  const qualityOpen = ref(false);
  const helpOpen = ref(false);
  const feedbackOpen = ref(false);
  const directoryOpen = ref(false);
  const graphRequest = ref<{ root?: string; team?: string } | null>(null);
  const evolutionOpen = ref(false);
  const diffOpen = ref(false);
  function openEvolution() {
    useTimelineStore().pause();
    evolutionOpen.value = true;
  }
  function openGraph(root?: string, team?: string) {
    useTimelineStore().pause();
    graphRequest.value = { root, team };
  }

  async function loadGeo(): Promise<GeoJson> {
    const response = await fetch(`${import.meta.env.BASE_URL}geo/china-provinces.json`);
    if (!response.ok) throw new Error("地图边界数据加载失败");
    return (await response.json()) as GeoJson;
  }

  async function bootstrap(): Promise<void> {
    if (ready.value || booting.value) return;
    booting.value = true;
    bootError.value = null;
    try {
      const [metaResponse, vocabResponse, geoJson] = await Promise.all([
        getMeta(), getVocabulary(), loadGeo(),
      ]);
      meta.value = metaResponse;
      vocabulary.value = vocabResponse;
      geo.value = geoJson;
      const timeline = useTimelineStore();
      timeline.initialize(metaResponse);

      // Deep link: /?date=2017-10-25&region=310000&view=fullscreen
      const params = new URLSearchParams(window.location.search);
      const requestedDate = params.get("date");
      if (requestedDate && /^\d{4}-\d{2}-\d{2}$/.test(requestedDate)) {
        timeline.setDate(requestedDate);
      }

      const map = useMapStore();
      await map.loadSnapshot(timeline.currentDate);
      const requestedRegion = params.get("region");
      if (requestedRegion && map.regionByCode(requestedRegion)) {
        map.selectRegion(requestedRegion);
      }
      const requestedView = params.get("view");
      if (requestedView === "sidebar" || requestedView === "floating" || requestedView === "fullscreen") {
        map.setViewMode(requestedView);
      }
      ready.value = true;

      const scope = vocabResponse.temporal_scope;
      if (timeline.currentDate>=scope.coverage_start && timeline.currentDate<=scope.coverage_end) {
        if (params.get("panel")==="graph") openGraph(params.get("root") || undefined,params.get("team") || undefined);
        if (params.get("panel")==="evolution") openEvolution();
      }
      const officerParam = params.get("officer");
      if (officerParam && Number.isFinite(Number(officerParam))) {
        void useOfficerStore().openOfficer(Number(officerParam), timeline.currentDate);
      }
      if (!graphRequest.value && !evolutionOpen.value && params.get("compare") === "1") {
        map.openCompare();
      }
      if (params.get("directory") === "1") {
        directoryOpen.value = true;
      }
    } catch (caught) {
      bootError.value = caught instanceof Error ? caught.message : "初始化失败";
    } finally {
      booting.value = false;
    }
  }

  function openSearch(): void {
    useTimelineStore().pause();
    searchOpen.value = true;
  }

  function closeSearch(): void {
    searchOpen.value = false;
  }

  function openFeedback(): void {
    feedbackOpen.value = true;
  }

  function closeFeedback(): void {
    feedbackOpen.value = false;
  }

  function openDirectory(): void {
    useTimelineStore().pause();
    directoryOpen.value = true;
  }

  function closeDirectory(): void {
    directoryOpen.value = false;
  }

  return {
    meta,
    vocabulary,
    geo,
    ready,
    booting,
    bootError,
    searchOpen,
    helpOpen,
    feedbackOpen,
    qualityOpen,
    directoryOpen,
    graphRequest,
    evolutionOpen,
    diffOpen,
    openEvolution,
    openGraph,
    bootstrap,
    openSearch,
    closeSearch,
    openDirectory,
    closeDirectory,
    openFeedback,
    closeFeedback,
  };
});

export const useOfficerStore = defineStore("officer", () => {
  const trail = shallowRef<Detail[]>([]);
  const overlay = computed(()=>trail.value.at(-1)?.kind ?? null);
  function visit(item:Detail) {
    useTimelineStore().pause();
    trail.value = visitDetail(trail.value,item);
  }
  function openOfficer(id:number,date:string) { visit({kind:"officer",id,date}); }
  function openSeat(context:SeatContext,date:string) { visit({kind:"seat",context,date}); }
  function back() { trail.value = trail.value.slice(0,-1); }
  return {trail,overlay,openOfficer,openSeat,back};
});
