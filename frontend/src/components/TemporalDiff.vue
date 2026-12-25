<script setup lang="ts">
import { usePanelDialog } from "@/composables/usePanelDialog";
import { useDebounceFn } from "@vueuse/core";
import dayjs from "dayjs";
import { computed, onBeforeUnmount, ref, shallowRef, watch } from "vue";
import { getTemporalDiff } from "@/api/client";
import { useAppStore, useOfficerStore } from "@/stores/app";
import { useMapStore } from "@/stores/map";
import { useTimelineStore } from "@/stores/timeline";
import AppIcon from "./ui/AppIcon.vue";
import type { TemporalDiff } from "@/types";

const emit = defineEmits<{ close: [] }>();
const dialog = usePanelDialog();
const app = useAppStore();
const officer = useOfficerStore();
const map = useMapStore();
const timeline = useTimelineStore();

const scopeStart = computed(() => app.vocabulary?.temporal_scope?.coverage_start ?? "2012-11-15");
const scopeEnd = computed(() => app.vocabulary?.temporal_scope?.coverage_end ?? timeline.coverageEnd);
const clamp = (value: string, min: string, max: string) => value < min ? min : value > max ? max : value;

const after = ref(clamp(timeline.currentDate, scopeStart.value, scopeEnd.value));
const before = ref(clamp(dayjs(after.value).subtract(1, "year").format("YYYY-MM-DD"), scopeStart.value, after.value));
const report = shallowRef<TemporalDiff>();
const error = ref("");
const loading = ref(false);
const showAllTenures = ref(false);
let controller: AbortController | null = null;

const valid = computed(() => before.value >= scopeStart.value && after.value <= scopeEnd.value && before.value < after.value);
const issue = computed(() => {
  if (before.value < scopeStart.value || after.value > scopeEnd.value) return `可选范围 ${scopeStart.value} 至 ${scopeEnd.value}`;
  if (before.value >= after.value) return "起始日必须早于结束日";
  return "";
});

const teamLabel = computed<Record<string, string>>(() => {
  const mapLabels: Record<string, string> = {};
  for (const category of app.meta?.categories ?? []) mapLabels[category.key] = category.label;
  return { party: "党委", congress: "人大", government: "政府", cppcc: "政协", ...mapLabels };
});

function actionLabel(kind: string, reason?: string | null) {
  if (reason) return app.vocabulary?.identity_status?.[reason] ?? reason;
  return app.vocabulary?.committee_actions?.[kind] ?? ({ leave: "离任", promote: "递补", review: "履职状态" }[kind] ?? kind);
}

function regionKindLabel(kind: string) {
  return ({ filled: "新收录", vacated: "未收录", changed: "交接" } as Record<string, string>)[kind] ?? kind;
}

async function load() {
  controller?.abort();
  const current = new AbortController();
  controller = current;
  loading.value = true;
  error.value = "";
  if (!valid.value) {
    report.value = undefined;
    loading.value = false;
    return;
  }
  try {
    report.value = await getTemporalDiff(before.value, after.value, current.signal);
    showAllTenures.value = false;
  } catch (caught) {
    if (current.signal.aborted || (caught as Error).name === "CanceledError") return;
    report.value = undefined;
    error.value = caught instanceof Error ? caught.message : "对比加载失败";
  } finally {
    if (controller === current) loading.value = false;
  }
}

const debouncedLoad = useDebounceFn(load, 180);
watch([before, after], () => void debouncedLoad(), { immediate: true });
onBeforeUnmount(() => controller?.abort());

function preset(from: string, to: string) {
  before.value = from;
  after.value = to;
}

function openOfficer(id: number | null | undefined) {
  if (id == null) return;
  emit("close");
  void officer.openOfficer(id, after.value);
}

function locateRegion(code: string) {
  timeline.setDate(after.value);
  map.selectRegion(code);
  emit("close");
}

const tenures = computed(() => {
  const rows = report.value?.tenures.changes ?? [];
  return showAllTenures.value ? rows : rows.slice(0, 40);
});
</script>

<template>
  <Teleport to="body">
    <dialog ref="dialog" class="diff-dialog chart-surface" aria-labelledby="diff-title"
      @keydown.stop @keydown.esc.prevent="emit('close')" @close="emit('close')">
      <section class="diff-shell">
        <header>
          <div>
            <div class="label-eyebrow">时点对比</div>
            <h2 id="diff-title">历史时点对比</h2>
          </div>
          <button class="close" aria-label="关闭历史时点对比" @click="emit('close')">
            <AppIcon name="close" :size="16" />
          </button>
        </header>

        <div class="controls">
          <label>起始日
            <input v-model="before" type="date" :min="scopeStart" :max="scopeEnd" />
          </label>
          <label>结束日
            <input v-model="after" type="date" :min="scopeStart" :max="scopeEnd" />
          </label>
          <div class="presets">
            <button @click="preset('2024-07-17', '2024-07-18')">三中全会</button>
            <button @click="preset('2026-10-28', '2026-10-29')">五中全会</button>
            <button @click="preset('2023-03-12', '2023-03-13')">十四届全国人大</button>
          </div>
        </div>

        <p v-if="issue" class="state warn">{{ issue }}</p>
        <p v-else-if="loading && !report" class="state">正在对齐两个时点…</p>
        <p v-else-if="error" class="state warn" role="alert">{{ error }} <button class="text-jade" @click="load">重试</button></p>
        <p v-else-if="!report" class="state">正在对齐两个时点…</p>

        <div v-else class="diff-body">
          <p class="scope-line">{{ report.before }} → {{ report.after }}</p>
          <details v-if="report.notes?.length" class="source-note">
            <summary><span class="source-note-mark">注</span> 对比口径</summary>
            <div class="source-note-body">
              <p v-for="note in report.notes" :key="note" class="source-note-meta">{{ note }}</p>
            </div>
          </details>

          <div class="summary-grid">
            <div class="summary-card">
              <span>省级班子</span>
              <b>{{ report.summary.regions.changed_teams }}</b>
              <small>{{ report.summary.regions.changed_regions }} 个地区有差异</small>
            </div>
            <div class="summary-card">
              <span>委员资格</span>
              <b>{{ report.summary.committee.events }}</b>
              <small>待核 {{ report.summary.committee.pending }} 条</small>
            </div>
            <div class="summary-card">
              <span>任职变化</span>
              <b>{{ report.summary.tenures.events }}</b>
              <small>任命 {{ report.summary.tenures.by_kind.appointed ?? 0 }} · 离任 {{ report.summary.tenures.by_kind.departed ?? 0 }}</small>
            </div>
            <div class="summary-card">
              <span>机构与关系</span>
              <b>{{ report.summary.organizations + report.summary.relations.added + report.summary.relations.removed }}</b>
              <small>机构 {{ report.summary.organizations }} · 关系 +{{ report.summary.relations.added }} / -{{ report.summary.relations.removed }}</small>
            </div>
          </div>

          <section class="block">
            <h3>省级班子变化 <span>{{ report.regions.changes.length }}</span></h3>
            <p v-if="!report.regions.changes.length" class="empty">两个时点之间省级四套班子在现有快照中无差异。</p>
            <article v-for="change in report.regions.changes" :key="`${change.region_code}:${change.team}`" class="change-row">
              <div class="row-head">
                <strong>{{ change.short_name }} · {{ teamLabel[change.team] ?? change.team }}</strong>
                <span class="badge" :class="{ pending: !change.verified }">{{ regionKindLabel(change.kind) }}{{ change.verified ? "" : " · 待核" }}</span>
                <button class="link" @click="locateRegion(change.region_code)">查看地图 ↗</button>
              </div>
              <div class="flow">
                <button v-for="member in change.before" :key="`b-${member.tenure_id}`" class="person old" @click="openOfficer(member.officer_id)">
                  {{ member.name }}<small>{{ member.title }}{{ member.is_acting ? "（代）" : "" }}</small>
                </button>
                <span v-if="!change.before.length" class="person old">未收录</span>
                <span class="arrow">→</span>
                <button v-for="member in change.after" :key="`a-${member.tenure_id}`" class="person" @click="openOfficer(member.officer_id)">
                  {{ member.name }}<small>{{ member.title }}{{ member.is_acting ? "（代）" : "" }}</small>
                </button>
                <span v-if="!change.after.length" class="person">未收录</span>
              </div>
            </article>
          </section>

          <section class="block">
            <h3>中央委员 / 候补委员变动 <span>{{ report.committee.events.length }}</span></h3>
            <p v-if="!report.committee.events.length" class="empty">两个时点之间没有名册资格状态变动。</p>
            <div v-else class="list">
              <article v-for="event in report.committee.events" :key="`${event.mandate_id}:${event.kind}:${event.date}`" class="compact-row">
                <span class="date">{{ event.date }}</span>
                <button v-if="event.officer_id" class="name" @click="openOfficer(event.officer_id)">{{ event.name ?? "未绑定" }}</button>
                <span v-else class="name">{{ event.name ?? "未绑定" }}</span>
                <span class="detail">{{ actionLabel(event.kind, event.reason) }}</span>
                <span v-if="!event.verified" class="badge pending">待核</span>
              </article>
            </div>
          </section>

          <section class="block">
            <h3>任职变化 <span>{{ report.tenures.changes.length }}</span>
              <small v-if="report.tenures.changes.length > 40">
                <button class="link" @click="showAllTenures = !showAllTenures">{{ showAllTenures ? "收起" : "展开全部" }}</button>
              </small>
            </h3>
            <p v-if="!report.tenures.changes.length" class="empty">两个时点之间没有任职起止变化。</p>
            <div v-else class="list">
              <article v-for="row in tenures" :key="row.tenure_id" class="compact-row">
                <span class="date">{{ row.kind === "appointed" ? row.start_date : (row.end_date ?? "—") }}</span>
                <button class="name" @click="openOfficer(row.officer_id)">{{ row.officer_name }}</button>
                <span class="detail">{{ row.kind === "appointed" ? "任命" : "离任" }} · {{ row.title }}</span>
                <span v-if="!row.verified" class="badge pending">待核</span>
              </article>
            </div>
            <p v-if="!showAllTenures && report.tenures.changes.length > 40" class="more">
              当前显示前 40 条，共 {{ report.tenures.changes.length }} 条。
            </p>
          </section>

          <section class="block">
            <h3>机构与组织关系变化 <span>{{ report.summary.organizations + report.summary.relations.added + report.summary.relations.removed }}</span></h3>
            <p v-if="!report.organizations.length && !report.relations.added.length && !report.relations.removed.length" class="empty">两个时点之间没有机构版本或权责关系变动。</p>
            <div v-else class="list">
              <article v-for="change in report.organizations" :key="change.id" class="compact-row">
                <span class="date">{{ change.effective_on }}</span>
                <span class="name">{{ change.organization_name ?? change.organization_id ?? change.position_id }}</span>
                <span class="detail">机构 · {{ change.kind }}</span>
                <span v-if="!change.verified" class="badge pending">待核</span>
              </article>
              <article v-for="edge in report.relations.added" :key="`add-${edge.id}`" class="compact-row">
                <span class="date">{{ edge.start_date }}</span>
                <span class="name">{{ edge.from_name }} → {{ edge.to_name }}</span>
                <span class="detail">新增关系 · {{ edge.kind }}</span>
              </article>
              <article v-for="edge in report.relations.removed" :key="`rem-${edge.id}`" class="compact-row">
                <span class="date">{{ edge.end_date ?? "—" }}</span>
                <span class="name">{{ edge.from_name }} → {{ edge.to_name }}</span>
                <span class="detail">关系结束 · {{ edge.kind }}</span>
              </article>
            </div>
          </section>
        </div>
      </section>
    </dialog>
  </Teleport>
</template>

<style scoped>
.diff-dialog { margin:auto; width:min(960px,96vw); max-width:none; max-height:92dvh; padding:0; border:1px solid #263545;
  border-radius:14px; background:#0d131b; color:#dce3e8; box-shadow:0 24px 60px #000a; }
.diff-dialog::backdrop { background:#04090ee8; backdrop-filter:blur(3px); }
.diff-shell { display:flex; flex-direction:column; max-height:92dvh; font-size:12px; }
header { display:flex; align-items:center; justify-content:space-between; padding:16px 20px; border-bottom:1px solid #ffffff14; }
h2 { margin:4px 0 0; font-family:Georgia,serif; font-size:22px; color:#f0e8d4; }
.close { border:1px solid transparent; border-radius:8px; padding:8px; color:#aebdca; }
.close:hover { background:#ffffff12; color:#fff; }
.controls { display:flex; flex-wrap:wrap; align-items:end; gap:12px; padding:14px 20px; border-bottom:1px solid #ffffff10; }
.controls label { display:grid; gap:5px; color:#9eafbd; font-size:11px; }
input { padding:6px 8px; border:1px solid #ffffff24; border-radius:7px; background:#111b26; color:#e7e0ce; color-scheme:dark; }
.presets { display:flex; flex-wrap:wrap; gap:6px; margin-left:auto; }
.presets button, .link { padding:6px 9px; border:1px solid #ffffff18; border-radius:7px; color:#9fd8c7; }
.presets button:hover, .link:hover { background:#153330; border-color:#477c6f; }
.state { padding:32px 20px; text-align:center; color:#aab8c4; }
.state.warn { color:#e4b476; }
.diff-body { min-height:0; overflow:auto; padding:14px 20px 24px; }
.scope-line { color:#9eafbd; font-size:11px; }
.notes { margin:8px 0 14px; padding-left:18px; color:#94a4b2; font-size:11px; line-height:1.6; }
.summary-grid { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:8px; margin-bottom:16px; }
.summary-card { display:grid; gap:4px; padding:10px 12px; border:1px solid #ffffff12; border-radius:10px; background:#111b26; }
.summary-card span { color:#9eafbd; font-size:11px; }
.summary-card b { font:500 24px/1.1 Georgia,serif; color:#8bdcc6; }
.summary-card small { color:#91a1af; font-size:10px; }
.block { margin-top:18px; }
.block h3 { display:flex; align-items:center; gap:8px; margin:0 0 8px; padding-bottom:6px; border-bottom:1px solid #ffffff10; color:#eadfc8; font-size:13px; }
.block h3 span { color:#8bdcc6; font-weight:400; }
.block h3 small { margin-left:auto; }
.empty, .more { padding:12px; border:1px dashed #ffffff18; border-radius:8px; color:#8fa0af; font-size:11px; }
.change-row { padding:10px 0; border-bottom:1px solid #ffffff0d; }
.row-head { display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
.row-head strong { color:#e7e0ce; }
.badge { padding:2px 6px; border:1px solid #477c6f; border-radius:999px; color:#8bdcc6; font-size:10px; }
.badge.pending { border-color:#8b6a3e; color:#efbf77; }
.flow { display:flex; flex-wrap:wrap; align-items:center; gap:6px; margin-top:7px; }
.person { display:grid; gap:2px; padding:6px 8px; border:1px solid #ffffff16; border-radius:8px; background:#111b26; color:#e7e0ce; text-align:left; }
.person small { color:#93a4b2; font-size:10px; }
.person.old { opacity:.72; }
.person:hover { border-color:#477c6f; background:#14302d; }
.arrow { color:#efbf77; }
.list { display:grid; gap:2px; }
.compact-row { display:grid; grid-template-columns:92px minmax(100px,1fr) minmax(120px,1.4fr) auto; align-items:center; gap:8px; padding:7px 4px; border-bottom:1px solid #ffffff0b; }
.date { color:#8fa0af; font-variant-numeric:tabular-nums; }
.name { color:#9fd8c7; text-align:left; }
.name:hover { text-decoration:underline; }
.detail { color:#c5d0d9; }
@media (max-width:760px) {
  .summary-grid { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .compact-row { grid-template-columns:1fr auto; }
  .compact-row .detail { grid-column:1/-1; }
  .controls { padding:12px 14px; }
  .presets { margin-left:0; }
  .presets button, .link { min-height:40px; }
  .diff-body { padding:12px 14px 20px; }
  header { padding:14px; }
}
</style>
