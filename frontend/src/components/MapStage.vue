<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useCentralStore } from "@/stores/central";
import ChinaMap from "./ChinaMap.vue";
import ChangeLegend from "./ChangeLegend.vue";
import MapLegend from "./MapLegend.vue";
import MeetingReferenceButton from "./MeetingReferenceButton.vue";
import CentralBlock from "./central/CentralBlock.vue";
import AppIcon from "./ui/AppIcon.vue";
import { useAppStore } from "@/stores/app";
import { useChangesStore } from "@/stores/changes";
import { useMapStore } from "@/stores/map";
import { useTimelineStore } from "@/stores/timeline";
import { formatDate } from "@/utils/format";

const app = useAppStore();
const map = useMapStore();
const changes = useChangesStore();
const timeline = useTimelineStore();

const snapshotDate = computed(() => formatDate(map.snapshot?.as_of ?? timeline.currentDate, "YYYY 年 MM 月 DD 日"));
const hovering = computed(() => map.hoveredRegion);
const central = useCentralStore();
const controls = ref<"central"|"legend">();
watch([()=>central.selectedTeam,()=>map.selectedRegionCode],()=>{ controls.value=undefined; });
</script>

<template>
  <div class="map-stage relative min-h-0 w-full flex-1 overflow-hidden bg-ink-950">
    <!-- atmosphere -->
    <div class="pointer-events-none absolute inset-0 bg-grid-faint bg-grid opacity-[0.35]" />
    <div class="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_60%_55%_at_52%_46%,rgba(58,86,101,0.18),transparent_70%)]" />
    <div class="pointer-events-none absolute inset-x-0 bottom-0 h-52 bg-gradient-to-t from-ink-950 via-ink-950/70 to-transparent" />

    <ChinaMap
      v-if="app.geo"
      :geo="app.geo"
      class="absolute inset-0"
      @pointerdown="controls=undefined"
    />

    <!-- central leadership block -->
    <div class="central-tools absolute left-5 top-[132px] z-20" :class="{expanded:controls==='central'}">
      <CentralBlock v-if="!changes.enabled" />
    </div>
    <div class="map-tools chart-surface">
      <button v-if="!changes.enabled" :aria-expanded="controls==='central'"
        @click="controls=controls==='central'?undefined:'central'"><AppIcon name="layers"/>中央机构</button>
      <button :aria-expanded="controls==='legend'" @click="controls=controls==='legend'?undefined:'legend'">
        <AppIcon name="panel"/>{{ changes.enabled?'变动筛选与图例':'着色指标与对比' }}
      </button>
    </div>

    <!-- loading shimmer -->
    <div
      v-if="map.loading"
      class="pointer-events-none absolute inset-x-0 top-0 z-30 h-[2px] overflow-hidden bg-white/5"
    >
      <div class="h-full w-1/3 animate-[shimmer_1.4s_infinite_linear] bg-gradient-to-r from-transparent via-vermilion to-transparent" />
    </div>

    <!-- title -->
    <div class="map-title pointer-events-none absolute left-6 top-5 z-10 max-w-[360px]">
      <div class="flex items-center gap-2">
        <span class="h-3 w-[2px] bg-vermilion" />
        <span class="label-eyebrow">全国概览</span>
      </div>
      <h2 class="mt-2 font-display text-[26px] leading-tight tracking-wide text-paper text-shadow">
        {{ changes.enabled ? "省级人事变动" : "全国省级领导班子" }}
      </h2>
      <p class="mt-1.5 text-[11px] leading-relaxed text-paper-faint">
        <template v-if="changes.enabled">{{ changes.start || "选择基准日" }} → {{ timeline.currentDate }} · {{ map.regions[0]?.teams[changes.team].label }}</template>
        <template v-else>{{ snapshotDate }} · 点击省份查看四套班子，点击时间轴切换日期</template>
      </p>
      <MeetingReferenceButton class="mt-3" />
    </div>

    <!-- stats -->
    <div class="map-stats absolute right-5 top-5 z-10 hidden items-stretch gap-px overflow-hidden rounded-lg border border-white/10 bg-ink-900/70 backdrop-blur-md lg:flex">
      <div class="px-3 py-2">
        <div class="label-eyebrow">省级</div>
        <div class="font-display text-lg leading-tight text-paper tabular-nums">
          {{ map.snapshot?.stats.region_count ?? 31 }}
        </div>
      </div>
      <div class="w-px bg-white/10" />
      <div class="px-3 py-2">
        <div class="label-eyebrow">在任</div>
        <div class="font-display text-lg leading-tight text-paper tabular-nums">
          {{ map.snapshot?.stats.member_count ?? "—" }}
        </div>
      </div>
      <div class="w-px bg-white/10" />
      <div class="px-3 py-2">
        <div class="label-eyebrow">代理</div>
        <div class="font-display text-lg leading-tight text-vermilion-bright tabular-nums">
          {{ map.snapshot?.stats.acting_count ?? 0 }}
        </div>
      </div>
    </div>

    <!-- hovered province -->
    <Transition name="fade">
      <div
        v-if="hovering && !changes.enabled"
        class="pointer-events-none absolute right-5 top-[86px] z-10 hidden w-[190px] rounded-lg border border-white/10 bg-ink-900/80 p-3 backdrop-blur-md lg:block"
      >
        <div class="flex items-baseline justify-between">
          <span class="font-display text-sm text-paper">{{ hovering.region_name }}</span>
          <span class="text-[9px] tracking-widest text-paper-faint">{{ hovering.region_code }}</span>
        </div>
        <div class="mt-2 space-y-1 text-[11px]">
          <div class="flex justify-between gap-2">
            <span class="text-paper-faint">书记</span>
            <span class="truncate" :class="hovering.teams.party.members[0] ? 'text-paper-dim' : (hovering.teams.party.vacant ? 'text-gold' : 'text-paper-faint')">
              {{ hovering.teams.party.members[0]?.officer.name ?? (hovering.teams.party.vacant ? "空缺" : "未收录") }}
            </span>
          </div>
          <div class="flex justify-between gap-2">
            <span class="text-paper-faint">省长</span>
            <span class="truncate" :class="hovering.teams.government.members[0] ? 'text-paper-dim' : (hovering.teams.government.vacant ? 'text-gold' : 'text-paper-faint')">
              {{ hovering.teams.government.members[0]?.officer.name ?? (hovering.teams.government.vacant ? "空缺" : "未收录") }}
            </span>
          </div>
        </div>
      </div>
    </Transition>

    <!-- legend -->
    <div class="map-legend absolute bottom-4 left-5 z-10" :class="{expanded:controls==='legend'}">
      <ChangeLegend v-if="changes.enabled" />
      <div v-else>
        <MapLegend />
        <button class="glass hairline mt-1.5 w-full rounded-lg py-2 text-xs text-gold hover:text-paper"
          @click="changes.toggle()">人事变动 · 两期对比</button>
      </div>
    </div>

    <!-- hint -->
    <div class="map-hint pointer-events-none absolute bottom-4 right-5 z-10 hidden flex-col items-end gap-1.5 text-right md:flex">
      <span class="chip">
        <span class="h-1 w-1 rounded-full bg-jade" />
        数据截至 {{ formatDate(map.snapshot?.coverage.coverage_end ?? timeline.coverageEnd, "YYYY.MM.DD") }}
      </span>
      <span class="text-[10px] text-paper-faint">点击省份看班子 · 滚轮缩放 · 拖拽平移</span>
    </div>

    <!-- error -->
    <div
      v-if="map.error"
      class="absolute inset-0 z-20 flex items-center justify-center bg-ink-950/60 backdrop-blur-sm"
    >
      <div class="w-[320px] rounded-xl border border-vermilion/25 bg-ink-900/90 p-5 text-center shadow-panel">
        <AppIcon name="info" :size="22" class="mx-auto text-vermilion-bright" />
        <p class="mt-3 text-sm text-paper">地图数据加载失败</p>
        <p class="mt-1 text-[11px] leading-relaxed text-paper-faint">{{ map.error }}</p>
        <button class="btn-ghost mt-4" @click="map.loadSnapshot(timeline.currentDate, true)">
          <AppIcon name="refresh" :size="13" /> 重试
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.map-stage { container-type:size }
.map-tools { display:none }
/* Above this height the title, central block and legend fit as three
   non-overlapping rows. Below it, collapse them into the bottom tools. */
@container (max-width:960px) or (max-height:660px) {
  .map-tools { display:flex; position:absolute; bottom:12px; left:12px; gap:8px; z-index:21 }
  .map-tools button { display:flex; align-items:center; justify-content:center; gap:6px; background:#101c28f7; border:1px solid var(--chart-line); border-radius:8px; height:44px; padding:0 12px; font-size:13px }
  .map-tools button[aria-expanded=true] { border-color:var(--chart-accent); color:var(--chart-accent); background:var(--chart-highlight) }
  .central-tools,.map-legend { top:auto; bottom:64px; left:12px; z-index:21; display:none }
  .expanded { display:block }
  .map-title { left:16px; top:14px }
  .map-title h2 { font-size:20px }
  .map-title p { font-size:12px }
}
@container (max-width:650px) {
  .map-stats,.map-hint,.map-title>div { display:none }
  .map-title { right:12px }
  .map-title h2 { margin-top:0 }
}
@container (max-height:400px) {
  .map-title,.map-hint,.map-stats { display:none }
  .expanded { max-height:calc(100% - 70px); overflow:auto }
  .map-legend :deep(.bottom-full) { position:static; margin-top:8px }
}
</style>
