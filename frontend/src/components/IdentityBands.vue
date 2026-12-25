<script setup lang="ts">
import { computed, ref } from "vue";
import { useElementSize } from "@vueuse/core";
import DossierEvidence from "./DossierEvidence.vue";
import { intersects, scale, type IdentityBand, type Source, type Span } from "@/utils/dossier";
import { identityBandPeriod, identityColor } from "@/utils/identity";
import { identityTracks, segmentPeriod, type IdentitySegment } from "@/utils/identityTimeline";

const props = withDefaults(defineProps<{
  bands: IdentityBand[];
  range: { coverage_start: string; coverage_end: string };
  asOf: string;
  sources?: Map<number, Source>;
  compact?: boolean;
  showEvidence?: boolean;
}>(), { compact: false, showEvidence: false });

const selected = ref("");
const rail = ref<HTMLElement>();
const { width } = useElementSize(rail);
const axis = computed(() => scale(props.range, props.asOf, width.value || 360));
const visibleBands = computed(() => props.bands
  .filter(band => intersects(band as unknown as Span, props.range, props.asOf)));
const tracks = computed(() => identityTracks(visibleBands.value).map(track => ({
  ...track,
  positioned: track.segments.map(segment => {
    const bar = axis.value.bar({
      ...segment,
      kind: "membership",
      bounds: [segment.start_date, segment.start_date, segment.end_date, segment.end_date],
      end_state: segment.end_date ? "bounded" : "open",
      fields: {},
    } as unknown as Span);
    return { ...segment, bar };
  }),
})));
const selectedSegment = computed<IdentitySegment | null>(() => {
  for (const track of tracks.value) {
    const found = track.positioned.find(segment => segment.key === selected.value);
    if (found) return found;
  }
  return null;
});
function toggle(key: string) {
  if (!props.showEvidence) return;
  selected.value = selected.value === key ? "" : key;
}
</script>

<template>
  <section v-if="tracks.length" class="identity-bands" :class="{ compact }" aria-label="党内身份时间轴">
    <div class="identity-head">
      <span class="label-eyebrow">党内身份</span>
      <span class="chart-hint">非职务 · 按时间分阶段显示</span>
    </div>
    <div class="identity-list">
      <div class="identity-axis" aria-hidden="true">
        <div ref="rail" class="identity-axis-rail">
          <span v-for="t in axis.ticks" :key="t.year" class="identity-year" :style="{ left: t.left + '%' }">{{ t.year }}</span>
        </div>
      </div>
      <div v-for="track in tracks" :key="track.key" class="identity-track">
        <div class="identity-track-head">
          <span class="identity-track-label">{{ track.label }}</span>
          <span class="identity-track-hint">{{ track.key.startsWith("local_") ? "地方" : "中央" }}</span>
        </div>
        <div class="identity-rail" role="group" :aria-label="track.label + ' 时间轴'">
          <span v-for="t in axis.ticks" :key="t.year" class="identity-tick" :style="{ left: t.left + '%' }" />
          <button v-for="segment in track.positioned" :key="segment.key" type="button"
            class="identity-segment" :class="{ selected: selected === segment.key }"
            :style="{ left: segment.bar.left + '%', width: segment.bar.width + '%', '--band': identityColor(segment.role, track.key) }"
            :aria-label="segment.label + ' · ' + segmentPeriod(segment)"
            :aria-pressed="selected === segment.key"
            :title="segment.label + ' · ' + segmentPeriod(segment)"
            @click="toggle(segment.key)" />
        </div>
        <div class="identity-legend">
          <button v-for="segment in track.positioned" :key="segment.key" type="button"
            class="identity-legend-item" :aria-pressed="selected === segment.key"
            @click="toggle(segment.key)">
            <span class="identity-dot" :style="{ backgroundColor: identityColor(segment.role, track.key) }" />
            <span>{{ segment.label }}</span>
            <small>{{ segmentPeriod(segment) }}</small>
          </button>
        </div>
        <section v-if="showEvidence && selectedSegment?.key === selected && track.segments.some(s => s.key === selected)"
          class="identity-detail">
          <template v-for="band in selectedSegment.bands" :key="band.band_id">
            <h4>{{ band.title }}</h4>
            <p>{{ identityBandPeriod(band) }} · #{{ band.record_ids.join(" · #") }}
              <template v-if="band.term_labels?.length">· {{ band.term_labels.join("、") }}</template>
            </p>
            <DossierEvidence v-if="sources" :row="band" :sources="sources" />
          </template>
        </section>
      </div>
    </div>
  </section>
</template>

<style scoped>
.identity-bands { margin-top: 14px; }
.identity-head { display:flex; align-items:baseline; justify-content:space-between; gap:10px; padding:0 2px 6px; }
.identity-list { display:flex; flex-direction:column; gap:8px; }
.identity-axis { height:16px; padding:0 12px; }
.identity-axis-rail { position:relative; height:100%; margin-right:0; }
.identity-year { position:absolute; top:0; transform:translateX(-50%); color:var(--chart-muted, #8b93a1);
  font-size:var(--chart-note, 10px); font-variant-numeric:tabular-nums; white-space:nowrap; }
.identity-track { border:1px solid rgb(255 255 255 / .08); border-radius:10px; background:rgb(9 14 21 / .45); padding:9px 11px; }
.identity-track-head { display:flex; align-items:baseline; justify-content:space-between; gap:8px; margin-bottom:6px; }
.identity-track-label { color:var(--paper, #e5e7eb); font-size:var(--chart-body, 12px); }
.identity-track-hint { color:var(--chart-muted, #8b93a1); font-size:var(--chart-note, 10px); }
.identity-rail { position:relative; height:26px; margin-right:0; border-radius:5px; background:rgb(255 255 255 / .035); }
.identity-tick { position:absolute; inset-block:0; width:1px; background:rgb(255 255 255 / .07); }
.identity-segment { position:absolute; top:4px; height:18px; min-width:3px; border-radius:4px; background:var(--band);
  box-shadow:inset 0 0 0 1px rgb(255 255 255 / .14); transition:filter .15s ease, box-shadow .15s ease; }
.identity-segment:hover,.identity-segment.selected { filter:brightness(1.12); box-shadow:0 0 0 2px rgb(255 255 255 / .32); }
.identity-legend { display:flex; flex-wrap:wrap; gap:4px 10px; margin-top:7px; }
.identity-legend-item { display:inline-flex; align-items:baseline; gap:4px; color:var(--paper-dim, #b8bdc7); font-size:var(--chart-note, 10px); text-align:left; border-radius:3px; padding:1px 2px; }
.identity-legend-item:hover,.identity-legend-item[aria-pressed=true] { background:rgb(255 255 255 / .07); color:var(--paper, #fff); }
.identity-dot { width:8px; height:8px; border-radius:2px; flex:none; }
.identity-legend-item small { color:var(--chart-muted, #8b93a1); font-variant-numeric:tabular-nums; }
.identity-detail { margin-top:8px; padding:8px 10px; border-top:1px solid rgb(255 255 255 / .07); line-height:1.6; }
.identity-detail h4 { color:var(--paper, #e5e7eb); font-size:12px; }
.identity-detail p { color:var(--chart-muted, #8b93a1); font-size:10px; margin-bottom:5px; }
.compact .identity-track { padding:7px 9px; }
.compact .identity-head { padding-bottom:4px; }
@media (max-width:500px) {
  .identity-track { padding:8px; }
}
</style>
