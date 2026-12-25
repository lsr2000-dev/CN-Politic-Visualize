import { computed, onScopeDispose, watch } from "vue";
import { useDebounceFn } from "@vueuse/core";
import { useAppStore, useOfficerStore } from "@/stores/app";
import { useMapStore } from "@/stores/map";
import { useTimelineStore } from "@/stores/timeline";
import { historyStep, type Route } from "@/utils/navigation";

/** The session journal stores destinations only. Scroll positions and filters live in mounted parents. */
export function useUrlState() {
  const app = useAppStore();
  const timeline = useTimelineStore();
  const map = useMapStore();
  const officer = useOfficerStore();
  const route = computed<Route>(()=>({
    directory:app.directoryOpen, search:app.searchOpen, graph:app.graphRequest, details:officer.trail,
    panel:app.graphRequest ? "graph" : app.evolutionOpen ? "evolution" : app.qualityOpen ? "quality"
      : app.helpOpen ? "help" : map.compareOpen ? "compare" : null,
  }));
  const session=performance.timeOrigin;
  const pages:Route[]=[];
  let index=-1;
  let pending=false;
  function url(r:Route) {
    const params=new URLSearchParams(location.search);
    for (const key of ["region","directory","officer","compare","panel","root","team"]) params.delete(key);
    params.set("date",timeline.currentDate);
    if (map.selectedRegionCode) params.set("region",map.selectedRegionCode);
    params.set("view",map.viewMode);
    if (r.directory) params.set("directory","1");
    if (r.panel==="compare") params.set("compare","1");
    if (r.panel==="graph" || r.panel==="evolution") params.set("panel",r.panel);
    if (r.graph?.root) params.set("root",r.graph.root);
    if (r.graph?.team) params.set("team",r.graph.team);
    const top=r.details.at(-1);
    if (top?.kind==="officer" && top.date===timeline.currentDate) params.set("officer",String(top.id));
    return location.pathname+"?"+params+location.hash;
  }
  function write(push=false) {
    if (index<0 || pending) return;
    const state={...history.state,polvis:{session,index}};
    if (push) history.pushState(state,"",url(pages[index]));
    else history.replaceState(state,"",url(pages[index]));
  }
  const sync=useDebounceFn(()=>write(),300,{maxWait:1200});
  watch([()=>timeline.currentDate,()=>map.selectedRegionCode,()=>map.viewMode],()=>sync());

  function record() {
    if (!app.ready || pending) return;
    const next=route.value;
    if (index<0) {
      pages.push(next);
      index=0;
      write();
      return;
    }
    const step=historyStep(pages,index,next);
    if (step<0) {
      pending=true;
      history.go(step);
      return;
    }
    if (step>0) {
      write();
      pages.splice(++index);
    }
    pages[index]=next;
    write(step>0);
  }
  watch([()=>app.ready,route],record);
  function restore(event:PopStateEvent) {
    const state=event.state?.polvis;
    if (!state || state.session!==session || !pages[state.index]) {
      if (state && state.session!==session) location.reload();
      return;
    }
    const returning=pending;
    pending=false;
    index=state.index;
    const r=pages[index];
    if (returning) {
      // A second UI action may have happened before history.go completed.
      record();
      return;
    }
    timeline.pause();
    app.directoryOpen=r.directory;
    app.graphRequest=r.graph;
    app.evolutionOpen=r.panel==="evolution";
    app.qualityOpen=r.panel==="quality";
    app.searchOpen=r.search;
    app.helpOpen=r.panel==="help";
    map.compareOpen=r.panel==="compare";
    officer.trail=r.details;
    write();
  }
  window.addEventListener("popstate",restore);
  onScopeDispose(()=>window.removeEventListener("popstate",restore));
}
