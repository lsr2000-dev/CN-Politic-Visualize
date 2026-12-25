<script setup lang="ts">
import { defineAsyncComponent, onMounted } from "vue";
import AppHeader from "./components/AppHeader.vue";
import MapStage from "./components/MapStage.vue";
import TimelineScrubber from "./components/TimelineScrubber.vue";
import DetailPanel from "./components/DetailPanel.vue";
import SearchPalette from "./components/SearchPalette.vue";
import HelpDialog from "./components/HelpDialog.vue";
import FeedbackDialog from "./components/FeedbackDialog.vue";
const DetailDrawer = defineAsyncComponent(() => import("./components/DetailDrawer.vue"));
const QualityCenter = defineAsyncComponent(() => import("./components/QualityCenter.vue"));
const OrganizationGraph = defineAsyncComponent(() => import("./components/OrganizationGraph.vue"));
const CommitteeEvolution = defineAsyncComponent(() => import("./components/CommitteeEvolution.vue"));
const CompareOverlay = defineAsyncComponent(() => import("./components/CompareOverlay.vue"));
const TemporalDiff = defineAsyncComponent(() => import("./components/TemporalDiff.vue"));
const DirectoryView = defineAsyncComponent(() => import("./components/DirectoryView.vue"));
import CentralPinnedBar from "./components/central/CentralPinnedBar.vue";
import { useAppStore, useOfficerStore } from "./stores/app";
import { useMapStore } from "./stores/map";
import { useSnapshotSync } from "./composables/useSnapshotSync";
import { useKeyboardShortcuts } from "./composables/useKeyboardShortcuts";
import { useUrlState } from "./composables/useUrlState";

const app = useAppStore();
const officer = useOfficerStore();
const map = useMapStore();

useSnapshotSync();
useKeyboardShortcuts();
useUrlState();

onMounted(() => {
  void app.bootstrap();
});

function retry(): void {
  app.ready = false;
  app.bootError = null;
  void app.bootstrap();
}
</script>

<template>
  <div class="flex h-full flex-col">
    <AppHeader />

    <main class="relative isolate flex min-h-0 flex-1" :inert="app.directoryOpen">
      <section class="relative flex min-w-0 flex-1 flex-col">
        <MapStage />
        <TimelineScrubber />
      </section>
      <DetailPanel />
    <CentralPinnedBar />
    </main>

    <SearchPalette />
    <HelpDialog />
    <FeedbackDialog />
    <DirectoryView v-if="app.directoryOpen" />
    <OrganizationGraph v-if="app.graphRequest" v-bind="app.graphRequest" />
    <CommitteeEvolution v-if="app.evolutionOpen" @close="app.evolutionOpen=false" />
    <QualityCenter v-if="app.qualityOpen" @close="app.qualityOpen=false" />
    <DetailDrawer v-if="officer.overlay" />
    <CompareOverlay v-if="map.compareOpen" />
    <TemporalDiff v-if="app.diffOpen" @close="app.diffOpen=false" />

    <Transition name="fade">
      <div
        v-if="!app.ready"
        class="fixed inset-0 z-[90] flex flex-col items-center justify-center overflow-hidden bg-ink-950"
      >
        <div class="pointer-events-none absolute inset-0 bg-grid-faint bg-grid opacity-[0.3]" />
        <div class="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_50%_40%_at_50%_45%,rgba(200,73,47,.12),transparent_70%)]" />
        <div class="noise absolute inset-0" />

        <div class="relative flex flex-col items-center px-6 text-center">
          <div class="seal h-16 w-16 rounded-sm text-[30px]">政</div>
          <h1 class="mt-5 font-display text-[26px] tracking-[0.16em] text-paper">中国政治人事 · 时空图谱</h1>
          <p class="mt-2 text-[10px] tracking-[0.16em] text-paper-faint">2012 年 11 月至今 · 31 个省级行政区</p>

          <div v-if="app.bootError" class="mt-8 w-[360px] max-w-full rounded-xl border border-vermilion/25 bg-ink-900/80 p-5 text-left">
            <div class="flex items-center gap-2 text-[12px] text-paper">
              <span class="h-1.5 w-1.5 rounded-full bg-vermilion" />
              无法连接数据服务
            </div>
            <p class="mt-2 break-words text-[10px] leading-relaxed text-paper-faint">{{ app.bootError }}</p>
            <p class="mt-2 text-[9px] leading-relaxed text-paper-faint/70">
              请确认 FastAPI 已启动：<code class="rounded bg-white/5 px-1 py-0.5 font-mono">uvicorn app.main:app --reload</code>
            </p>
            <button class="btn-ghost mt-4 w-full justify-center" @click="retry">
              重新连接
            </button>
          </div>

          <div v-else class="mt-8 flex flex-col items-center gap-3">
            <div class="flex items-center gap-1.5">
              <span
                v-for="index in 3"
                :key="index"
                class="h-1 w-1 rounded-full bg-vermilion"
                :style="{ animation: `pulse-dot 1.4s ${index * 0.18}s infinite ease-in-out` }"
              />
            </div>
            <p class="text-[10px] tracking-[0.14em] text-paper-faint">正在加载数据</p>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>
