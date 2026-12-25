import { computed, ref, shallowRef, watch } from "vue";
import { defineStore } from "pinia";
import dayjs from "dayjs";
import { getSnapshot } from "@/api/client";
import type { RegionSnapshot, SnapshotResponse } from "@/types";
import { compareRegions, dateIssue } from "@/utils/changes";
import { useMapStore } from "./map";
import { useTimelineStore } from "./timeline";

export const useChangesStore = defineStore("changes", () => {
  const map = useMapStore();
  const timeline = useTimelineStore();
  const enabled = ref(false);
  const team = ref<keyof RegionSnapshot["teams"]>("party");
  const start = ref("");
  const previous = shallowRef<SnapshotResponse | null>(null);
  const failed = ref(false);
  const retry = ref(0);
  const maxStart = computed(() => dayjs(timeline.currentDate).subtract(1, "day").format("YYYY-MM-DD"));
  const issue = computed(() => dateIssue(start.value, timeline.currentDate, timeline.rangeStart, timeline.coverageEnd));

  function toggle() {
    if (!enabled.value && !start.value) {
      const priorYear = dayjs(timeline.currentDate).subtract(1, "year").format("YYYY-MM-DD");
      start.value = priorYear < timeline.rangeStart ? timeline.rangeStart : priorYear;
    }
    enabled.value = !enabled.value;
  }

  watch([enabled, start, issue, retry], async ([active, date, problem], _, cleanup) => {
    failed.value = false;
    previous.value = null;
    if (!active || problem) return;
    const controller = new AbortController();
    cleanup(() => controller.abort());
    try {
      const result = await getSnapshot(date, { signal: controller.signal });
      if (!controller.signal.aborted) previous.value = result;
    } catch {
      if (!controller.signal.aborted) failed.value = true;
    }
  });

  const rows = computed(() => {
    if (!enabled.value || issue.value || previous.value?.as_of !== start.value ||
        map.snapshot?.as_of !== timeline.currentDate || map.loading || map.error) return null;
    return compareRegions(previous.value.regions, map.regions, team.value);
  });

  return { enabled, team, start, toggle, issue, maxStart, rows, failed, retry };
});
