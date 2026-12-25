<script setup lang="ts">
import { computed, nextTick, ref, shallowRef, watch } from "vue";
import { getDossier } from "@/api/client";
import { useAppStore } from "@/stores/app";
import { useElementSize } from "@vueuse/core";
import { careerWindow, decades, group, inTab, intersects, period, rowKey, scale, tabs, type Dossier, type Span, type Tab } from "@/utils/dossier";
import DossierEvidence from "./DossierEvidence.vue";
import IdentityBands from "./IdentityBands.vue";
import { focusChartItem } from "@/utils/chartNavigation";
import { formatTenureDuration } from "@/utils/format";

const props = defineProps<{ officerId: number; day: string; scope: { coverage_start: string; coverage_end: string } }>();
const emit = defineEmits<{ linked: [value: boolean]; available: [value: boolean] }>();
const resumeOnly = computed(() => props.day < props.scope.coverage_start || props.day > props.scope.coverage_end);
const app = useAppStore();
const data = shallowRef<Dossier>();
const published = ref(false);
const retry = ref(0);
const failed = ref("");
const tab = ref<Tab>("all");
const selected = ref("");
const chart = ref<HTMLElement>();
const rail = ref<HTMLElement>();
const { width } = useElementSize(rail);
const decade = ref<number>();

watch(() => [props.officerId, props.day, published.value, retry.value] as const,
  ([id, day, cutoff], _, cleanup) => {
    const controller = new AbortController();
    data.value = undefined;
    selected.value = failed.value = "";
    tab.value = "all";
    decade.value = undefined;
    const timer = setTimeout(async () => {
      try {
        // The dossier endpoint bounds its political snapshot. Independent resume
        // records span all years. Keep the actual publication cutoff when browsing older maps.
        const queryDay = day < props.scope.coverage_start ? props.scope.coverage_start
          : day > props.scope.coverage_end ? props.scope.coverage_end : day;
        const response = await getDossier(id, queryDay, cutoff ? day : undefined, controller.signal);
        if (!controller.signal.aborted) {
          const resume = response.rows.filter(row => row.kind === "resume");
          data.value = resumeOnly.value
            ? { ...response, rows: resume, alerts: [], identity_bands: [] }
            : response;
          if (!cutoff) {
            emit("available", !!resume.length);
            if (!resumeOnly.value) emit("linked", response.central_mandate_linked);
          }
        }
      } catch (e) {
        if (!controller.signal.aborted) {
          failed.value = (e as Error).message;
          if (resumeOnly.value && !cutoff) emit("available", true);
        }
      }
    }, 120);
    cleanup(() => { clearTimeout(timer); controller.abort(); });
  }, { immediate: true });

const sources = computed(() => new Map(data.value?.sources.map(s => [s.id, s])));
const all = computed(() => data.value?.rows ?? []);
const identityBands = computed(() => data.value?.identity_bands ?? []);
const bandSpans = computed(() => identityBands.value as unknown as Span[]);
const range = computed(() => careerWindow([...all.value, ...bandSpans.value], props.scope));
const bands = computed(() => decades(range.value).map(band => ({
  ...band, count: all.value.filter(row => inTab(row, tab.value) && intersects(row, band, props.day)).length
    + (tab.value === "all" || tab.value === "membership"
      ? bandSpans.value.filter(row => intersects(row, band, props.day)).length : 0),
})));
const windowRange = computed(() => bands.value.find(b => b.year === decade.value) ?? range.value);
const axis = computed(() => scale(windowRange.value, props.day, width.value));
const visible = computed(() => all.value.filter(r => intersects(r, windowRange.value, props.day)));
const visibleBands = computed(() => bandSpans.value.filter(r => intersects(r, windowRange.value, props.day)));
const choices = computed(() => (Object.keys(tabs) as Tab[]).map(key => ({
  key, label: tabs[key], count: visible.value.filter(r => inTab(r, key)).length
    + (key === "membership" ? visibleBands.value.length : 0),
})).filter(t => t.count));
const rows = computed(() => visible.value.filter(r => inTab(r, tab.value)).map(row => ({
  row, key: rowKey(row), bar: axis.value.bar(row),
  future: resumeOnly.value ? !!row.bounds[0] && row.bounds[0] > props.day : row.status === "future",
})));
function durationText(row: Span): string {
  if (row.kind !== "tenure" || row.duration_days == null) return "";
  if (row.status === "future" || row.duration_days <= 0) return "—";
  const approximate = row.start_precision !== "day" || (!!row.end_date && row.end_precision !== "day");
  return (approximate ? "约 " : "") + formatTenureDuration(row.duration_days);
}
function zoom(year?: number) {
  decade.value = year;
  selected.value = "";
}
const places = computed(() => data.value?.rows.filter(r => r.kind === "tenure" && r.region_code) ?? []);
const issues: Record<string, string> = {
  missing_organization: "机构关联缺失", provisional_organization: "机构关联待核",
  before_organization: "任职早于机构观察窗口", after_organization: "任职晚于机构观察窗口",
  outside_position_lifetime: "超出岗位存续期",
};
function status(row: Span) {
  if (resumeOnly.value) return "";
  const v = app.vocabulary;
  if (row.kind === "event") return "";
  if (row.kind === "tenure") return v?.tenure_status[row.status === "ended" ? "left" : row.status];
  if (row.kind === "membership" && row.status === "active" && row.duty) return v?.identity_status[row.duty];
  if (row.kind === "identity" && row.status === "active") return v?.identity_status.active;
  return v?.experience_status[row.status];
}
function title(row: Span) {
  if (tab.value === "rank" && row.rank) return row.rank;
  return row.title;
}
function subtitle(row: Span) {
  if (row.kind === "tenure") return [
    row.region, tab.value === "rank" ? row.title : row.rank, row.is_acting && "代理",
    row.is_concurrent && "兼任", row.is_plural && "多人岗位",
  ].filter(Boolean).join(" · ");
  if (row.resume_kind) return [app.vocabulary?.resume_kinds[row.resume_kind], row.rank, row.detail?.rank_system].filter(Boolean).join(" · ");
  return tabs[group(row)];
}
async function locate(row: Span) {
  zoom();
  tab.value = "tenure";
  selected.value = rowKey(row);
  await nextTick();
  const item = chart.value?.querySelector<HTMLElement>('[aria-expanded="true"]');
  item?.focus({preventScroll:true});
  item?.scrollIntoView({ block: "center" });
}
</script>

<template>
  <div class="dossier chart-surface min-w-0 text-xs text-paper-dim">
    <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2 tabular-nums">
        <span class="h-3 w-px bg-gold"></span>观察日 <strong class="text-gold">{{ day }}</strong>
      </div>
      <span v-if="data?.resume_coverage" class="text-[10px] text-paper-faint"
        :title="`独立履历覆盖 ${data.resume_coverage.covered_officers}/${data.resume_coverage.total_officers} 人`">
        独立履历 {{ data.resume_coverage.covered_officers }}/{{ data.resume_coverage.total_officers }}
      </span>
      <label class="flex cursor-pointer items-center gap-1.5">
        <input v-model="published" type="checkbox" class="accent-jade" />仅看当日已公开材料
      </label>
    </div>
    <p v-if="failed" role="alert">{{ failed }} <button class="text-jade" @click="retry++">重新加载</button></p>
    <p v-else-if="!data" role="status" class="py-6 text-center">正在读取履历和依据…</p>
    <template v-else>
      <details v-for="alert in data.alerts" :key="alert.kind + alert.record_id"
        class="mb-3 rounded-lg border border-gold/25 bg-gold/[0.04] p-3">
        <summary class="cursor-pointer break-all text-gold">◇ 待核 · {{ alert.title }} · {{ alert.record_id }}</summary>
        <DossierEvidence class="mt-2" :row="alert" :sources="sources" />
      </details>
      <p v-if="!data.rows.length && !identityBands.length" class="rounded-lg border border-dashed border-white/10 p-6 text-center leading-6">
        {{ published ? "当日已公开材料中暂无履历记录。" : "暂无履历记录。" }}
        未补录不代表没有公开经历。{{ data.alerts.length ? "待核记录未计入。" : "" }}
      </p>
      <template v-else>
        <section class="overview mb-3 rounded-lg border border-white/10 p-3" aria-label="个人履历概览">
          <div class="flex flex-wrap items-baseline justify-between gap-1">
            <h3 class="font-display text-lg text-paper">
              {{ windowRange.coverage_start.slice(0,4) }} — {{ windowRange.coverage_end.slice(0,4) }}
            </h3>
            <span aria-live="polite">显示 {{ rows.length }} / {{ all.length }} 条记录</span>
          </div>
          <div v-if="bands.length" class="mt-2 flex flex-wrap gap-1" role="group" aria-label="按年代放大">
            <button class="band" :aria-pressed="decade === undefined" @click="zoom()">全程</button>
            <button v-for="b in bands" :key="b.year" class="band" :aria-pressed="decade === b.year"
              :disabled="!b.count" :title="b.year + ' 年代 · ' + b.count + ' 条记录'"
              @click="zoom(b.year)">{{ b.year }} 年代</button>
          </div>
          <p v-if="resumeOnly" class="mt-2 leading-5">当前仅列简历经历；查看该时点岗位请切换「十八大以来任职」。</p>
          <p v-else-if="decade !== undefined" class="mt-2 leading-5">保留原始起止日期；点「全程」恢复全部年代。</p>
        </section>
        <div v-if="places.length" class="mb-3 flex flex-wrap items-center gap-1.5 border-y border-white/[0.06] py-2">
          <span class="mr-1 text-[11px] text-paper-faint">地方任职 · 按起任排序</span>
          <button v-for="place in places" :key="rowKey(place)" class="place rounded px-2 py-1 text-jade hover:bg-jade/15"
            :class="{ 'opacity-60': place.status === 'future' }" :title="place.title + ' · ' + period(place)" @click="locate(place)">
            {{ place.region }} <span class="text-[10px]">{{ period(place).split(' — ')[0] }}</span>
          </button>
        </div>
        <div class="mb-3 flex flex-wrap gap-1">
          <button v-for="option in choices" :key="option.key" :aria-pressed="option.key === tab" class="filter rounded border px-2 py-1.5"
            @click="tab = option.key; selected = ''">{{ option.label }} <span class="ml-1 tabular-nums opacity-75">{{ option.count }}</span></button>
        </div>
        <p v-if="tab === 'rank'" class="mb-2 text-[11px]">此处按任职级别显示；个人职级见独立履历。</p>
        <div v-if="tab !== 'membership'" ref="chart" role="group" aria-label="履历时间图，方向键切换，回车展开依据" class="overflow-clip rounded-lg border border-white/[0.08] bg-ink-950/50">
          <div class="line chart-hint sticky top-0 z-10 border-b border-white/10 bg-ink-950">
            <span class="p-2.5">点击记录展开详情与来源</span>
            <div ref="rail" class="relative mr-3">
              <span v-for="t in axis.ticks" :key="t.year" class="absolute top-2.5 -translate-x-1/2 tabular-nums"
                :style="{left: t.left + '%'}">{{ t.year }}</span>
            </div>
          </div>
          <template v-for="{row, bar, key, future} in rows" :key="key">
            <button class="line track w-full text-left" :class="[group(row), { future, study: inTab(row,'study') }]" :aria-expanded="key === selected"
              :title="row.title + ' · ' + period(row) + (durationText(row) ? ' · ' + durationText(row) : '')" @click="selected = selected === key ? '' : key"
              @keydown="focusChartItem($event,chart!,'.track')">
              <span class="min-w-0 px-2.5 py-2">
                <span class="track-title block text-paper">{{ title(row) }}</span>
                <span class="chart-hint mt-1 block truncate">{{ subtitle(row) }}</span>
              </span>
              <span class="relative mr-3 min-w-0">
                <span v-for="t in axis.ticks" :key="t.year" class="absolute inset-y-0 w-px bg-white/[0.06]" :style="{left: t.left + '%'}" />
                <span v-if="row.kind === 'event'" class="marker absolute top-3 h-2 w-2 -translate-x-1/2 rotate-45" :style="{left: bar.left + '%'}" />
                <template v-else>
                  <span class="extent" :class="{ fuzzy: bar.uncertain, acting: row.is_acting }"
                    :style="{left: bar.left + '%', width: bar.width + '%'}" />
                  <span v-if="bar.solidWidth > 0 && !future" class="solid" :class="{ acting: row.is_acting }"
                    :style="{left: bar.solidStart + '%', width: bar.solidWidth + '%'}" />
                </template>
                <span v-if="axis.showCursor" class="absolute top-0 h-[22px] w-px bg-gold/80" :style="{ left: axis.cursor + '%' }" />
                <span class="chart-hint relative mt-6 flex flex-wrap items-center justify-between gap-x-1 pb-1.5">
                  <span>{{ period(row) }}<template v-if="durationText(row)"> · {{ durationText(row) }}</template></span>
                  <span :class="{ 'text-gold': row.status === 'uncertain' || Object.values(row.fields).some(f => f.status === 'disputed') }">
                    {{ Object.values(row.fields).some(f => f.status === 'disputed') ? app.vocabulary?.evidence_status.disputed : status(row) }}
                  </span>
                </span>
              </span>
            </button>
            <section v-if="key === selected" class="space-y-2 break-words bg-white/[0.035] p-3 leading-5">
              <h4 class="text-sm text-paper">{{ row.title }}</h4>
              <div class="break-all text-[11px]">{{ period(row) }}<template v-if="durationText(row)"> · {{ durationText(row) }}</template> · {{ subtitle(row) }} · #{{ row.record_id }}
                <span v-if="row.position_uid" class="block text-paper-faint">{{ row.position_uid }}</span>
              </div>
              <p v-if="row.issues?.length" class="text-gold">{{ row.issues.map(k => issues[k] ?? k).join(" · ") }}</p>
              <template v-if="row.detail">
                <p>{{ [row.detail.school, row.detail.program, row.detail.education_level, row.detail.degree,
                  row.detail.in_service === true ? '在职学习' : ''].filter(Boolean).join(' · ') }}</p>
                <p v-if="row.detail.reported_text !== row.title">原文 · {{ row.detail.reported_text }}</p>
                <p v-if="row.detail.tenure_ids?.length">关联任职 #{{ row.detail.tenure_ids.join(' · #') }}</p>
              </template>
              <p v-for="entry in row.excerpts" :key="entry.id">{{ app.vocabulary?.resume_kinds[entry.kind] }}原文 · {{ entry.text }}</p>
              <DossierEvidence :row="row" :sources="sources" />
            </section>
          </template>
        </div>
        <p v-else class="rounded-lg border border-white/[0.08] bg-ink-950/50 px-4 py-3 text-[11px] text-paper-faint">
          政治身份不作为职务行展示，见下方时间轴色块。
        </p>
        <IdentityBands v-if="identityBands.length" :bands="identityBands" :range="windowRange"
          :as-of="day" :sources="sources" show-evidence />
        <p class="mt-2 text-[11px] leading-5 text-paper-faint">
          {{ axis.showCursor ? '金线为观察日' : '观察日在所选年代之外' }} · 虚线未开始 · 斜纹为代理或日期待核
          <template v-if="published"> · 隐藏无公开日期的材料</template>
          · 点击记录查看来源
        </p>
      </template>
    </template>
  </div>
</template>

<style scoped>
.line { display:grid; grid-template-columns: 38% 1fr; }
.overview { background:linear-gradient(110deg, rgb(84 193 170 / .08), rgb(255 255 255 / .015)); }
.band { flex:1 0 auto; min-height:32px; border-radius:5px; padding:4px 7px; font-variant-numeric:tabular-nums; background:#ffffff08; }
.band:not(:disabled):hover { background:#ffffff12 }
.band[aria-pressed=true] { color:var(--chart-accent); box-shadow:inset 0 0 0 1px rgb(84 193 170 / .35); background:rgb(84 193 170 / .12) }
.band:disabled { opacity:.4; cursor:default }
.track { border-bottom:1px solid rgb(255 255 255 / .05); --color:var(--chart-accent); scroll-margin-block:44px }
.track-title { font-size:var(--chart-body); line-height:1.55; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden }
.track:is(:focus-visible,[aria-expanded=true],:hover) .track-title { display:block; overflow-wrap:anywhere }
.membership { --color:var(--chart-gold); }
.resume { --color:#7da8da; }
.study { --color:#b295df; }
.event { --color:var(--chart-loss); }
.rank { --color:#b295df; }
.track:hover,.track[aria-expanded=true],.place { background:rgb(84 193 170 / .07); }
.track[aria-expanded=true] { box-shadow:inset 3px 0 var(--chart-accent); background:var(--chart-highlight) }
.marker,.solid { background:var(--color); }
.extent,.solid { position:absolute; top:10px; height:9px; min-width:2px; border-radius:2px; }
.extent { border:1px solid var(--color); }
.solid { background:var(--color); }
.fuzzy,.acting { background:repeating-linear-gradient(125deg,var(--color) 0 1px,transparent 1px 4px); }
.future { opacity:.6; }
.future .extent { border-style:dashed; background:transparent; }
.filter { @apply border-transparent text-paper-dim; }
.filter:hover,.filter[aria-pressed=true] { @apply border-jade/25 bg-jade/10 text-jade; }
@media (max-width:500px) {
  .line { grid-template-columns: 40% minmax(0,1fr); }
  .track-title { font-size:12px; -webkit-line-clamp:3 }
  .band { min-height:36px }
}
</style>
