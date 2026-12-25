import { onMounted, onScopeDispose } from "vue";
import { useAppStore, useOfficerStore } from "@/stores/app";
import { useMapStore } from "@/stores/map";
import { useTimelineStore } from "@/stores/timeline";
import { useCentralStore } from "@/stores/central";

export function useKeyboardShortcuts() {
  const timeline = useTimelineStore();
  const map = useMapStore();
  const app = useAppStore();
  const officer = useOfficerStore();
  const central = useCentralStore();

  function handler(event: KeyboardEvent): void {
    if (event.defaultPrevented || event.ctrlKey || event.altKey || event.metaKey) return;
    if (officer.overlay || app.graphRequest || app.evolutionOpen || app.qualityOpen || app.feedbackOpen) return;
    const target = event.target as HTMLElement | null;
    if (event.key==="Escape") {
      if (app.searchOpen) app.closeSearch();
      else if (app.helpOpen) app.helpOpen=false;
      else if (app.feedbackOpen) app.closeFeedback();
      else if (map.compareOpen) map.compareOpen=false;
      else if (app.directoryOpen) app.closeDirectory();
      else if (central.selectedInstitution) return; // InstitutionDrawer owns its Escape event.
      else if (central.selectedTeam) central.close();
      else if (map.selectedRegionCode) map.selectRegion(null);
      else return;
      event.preventDefault();
      return;
    }
    if (app.helpOpen || app.searchOpen || map.compareOpen || app.feedbackOpen) return;
    if (app.directoryOpen && event.key!=="/") return;
    if (event.key===" " && target?.closest("button,[role=button],a,summary")) return;
    if (
      target &&
      (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable)
    ) {
      return;
    }

    switch (event.key) {
      case "/":
        event.preventDefault();
        app.openSearch();
        break;
      case " ":
        event.preventDefault();
        timeline.togglePlay();
        break;
      case "ArrowLeft":
        event.preventDefault();
        if (event.shiftKey) timeline.stepMonth(-1);
        else timeline.step(-1);
        break;
      case "ArrowRight":
        event.preventDefault();
        if (event.shiftKey) timeline.stepMonth(1);
        else timeline.step(1);
        break;
      case "Home":
        event.preventDefault();
        timeline.setDate(timeline.rangeStart);
        break;
      case "End":
        event.preventDefault();
        timeline.setDate(timeline.rangeEnd);
        break;
      default:
        break;
    }
  }

  onMounted(() => window.addEventListener("keydown", handler));
  onScopeDispose(() => window.removeEventListener("keydown", handler));
}
