<script setup lang="ts">
import { computed, ref, shallowRef, watch } from "vue";
import { ApiError, getOrganizationHistory, getRegionalDirectory } from "@/api/client";
import { useAppStore, useOfficerStore } from "@/stores/app";
import { useTimelineStore } from "@/stores/timeline";
import { containsDate, durationLabel, findPositions, tenureDates, type OrganizationEvent,
  type OrganizationHistory, type RegionalDirectory } from "@/utils/organizationHistory";
import OrganizationCitation from "./OrganizationCitation.vue";

const props = defineProps<{ organizationId?: string; regionCode?: string; graphVersion?: string }>();
const emit = defineEmits<{ profile: [id: number] }>();
const app = useAppStore();
const officer = useOfficerStore();
const timeline = useTimelineStore();
const day = computed(() => timeline.currentDate);
const vocab = computed(() => app.vocabulary);
const view = shallowRef<OrganizationHistory>();
const directory = shallowRef<RegionalDirectory>();
const selected = ref("");
const path = ref<string[]>([]);
const search = ref("");
const retry = ref(0);
const failed = ref("");
const sources = computed(() => new Map(view.value?.sources.map(s => [s.id, s])));
const posts = computed(() => findPositions(view.value?.positions ?? [], search.value));
const total = computed(() => view.value?.positions.reduce((n, p) => n + p.tenures.length, 0));
const messages: Record<string, string> = {
  before_organization: "起任早于机构观察窗口", after_organization: "任职延续至机构观察窗口之后",
  outside_position_lifetime: "任职超出岗位观察窗口", missing_organization: "缺少归属机构",
  provisional_organization: "机构关联待核",
};
const labels: Record<string, string> = {
  name: "名称", short_name: "简称", institution_rank: "机构级别", aliases: "别名",
  institution_type: "机构类型", rank_level: "岗位级别", title: "岗位名称",
  organization_id: "归属", is_singular: "单人岗位",
};
function fieldValue(key: string, value: unknown) {
  if (value == null) return "未登记";
  if (key === "rank_level" || key === "institution_rank") return vocab.value?.ranks[String(value)] ?? value;
  if (key === "institution_type") return vocab.value?.institution_types[String(value)]?.label ?? value;
  if (typeof value === "boolean") return value ? "是" : "否";
  return Array.isArray(value) ? value.join("、") || "无" : value;
}
function changes(event: OrganizationEvent) {
  return Object.entries(event.fields ?? {}).map(([key, value]) => {
    const prior = event.previous && key in event.previous ? fieldValue(key, event.previous[key]) + " → " : "";
    const next = key === "organization_id" ? event.owner_name : fieldValue(key, value);
    return labels[key] + " · " + prior + next;
  });
}
function changeDate(event: Event) {
  const input = event.target as HTMLInputElement;
  if (input.value && input.checkValidity()) timeline.setDate(input.value);
  else input.value = day.value;
}
function reset() {
  path.value = [];
  directory.value = undefined;
  selected.value = search.value = "";
  retry.value++;
}

watch([() => props.organizationId, () => props.regionCode], reset);
watch([day, selected, () => path.value.at(-1), retry], ([date, regionalId, related], previous, cleanup) => {
  const controller = new AbortController();
  const signal = controller.signal;
  const prior = view.value;
  if (previous?.[0] !== date) directory.value = undefined;
  const pinned = prior?.as_of === date && path.value.length ? prior.dataset_version : undefined;
  failed.value = "";
  view.value = undefined;
  const timer = setTimeout(async () => {
    try {
      if (props.regionCode && !directory.value) {
        const list = await getRegionalDirectory(props.regionCode, date, signal);
        if (signal.aborted) return;
        directory.value = list;
      }
      const id = related || props.organizationId || regionalId || directory.value?.organizations[0]?.id;
      if (!id) { failed.value = "本地区尚未登记机构"; return; }
      const result = await getOrganizationHistory(id, date, signal, props.graphVersion ?? directory.value?.dataset_version ?? pinned);
      if (!signal.aborted) view.value = result;
    } catch (error) {
      if (signal.aborted) return;
      failed.value = error instanceof ApiError && error.status === 409 ? "数据版本已变化，请重新加载"
        : error instanceof ApiError && error.status === 404 ? "此目录项没有独立的机构沿革" : (error as Error).message;
    }
  }, 100);
  cleanup(() => { clearTimeout(timer); controller.abort(); });
}, { immediate: true });
</script>

<template>
  <section class="org-history min-w-0 break-words text-xs leading-5 text-paper-dim">
    <div class="mb-3 flex flex-wrap items-center gap-2">
      <button v-if="path.length" class="action" @click="path.pop(); search = ''">← 返回上一机构</button>
      <select v-else-if="directory?.organizations.length" class="action min-w-0 max-w-full" aria-label="地区机构"
        :value="selected || directory.organizations[0].id" @change="selected = ($event.target as HTMLSelectElement).value; search = ''">
        <option v-for="o in directory.organizations" :key="o.id" :value="o.id">{{ o.name }}</option>
      </select>
      <label class="ml-auto flex items-center gap-2">观察日
        <input type="date" class="action tabular-nums" :value="day" :min="vocab?.temporal_scope.organization_coverage_start ?? vocab?.temporal_scope.coverage_start"
          :max="vocab?.temporal_scope.coverage_end" @change="changeDate" />
      </label>
    </div>
    <p v-if="failed" role="alert">{{ failed }} <button class="action" @click="reset">重试</button></p>
    <p v-else-if="!view" role="status" class="py-5 text-center">正在读取机构版本和岗位历任…</p>
    <template v-else>
      <div class="rounded-lg border border-jade/20 bg-jade/[0.04] p-3">
        <div class="flex flex-wrap items-center gap-2">
          <span v-if="path.length" class="text-gold">关联机构</span>
          <h3 class="font-display text-base text-paper">{{ view.name }}</h3>
          <button v-if="!graphVersion" class="action order-last ml-auto text-jade" @click="app.openGraph(view.organization_id)">关系图谱 ↗</button>
          <span class="text-jade">{{ vocab?.organization_status[view.status] }}</span>
          <span v-if="view.verification_status" class="text-[10px]">{{ vocab?.verification_status[view.verification_status] }}</span>
        </div>
        <p class="mt-1 tabular-nums">{{ view.positions.length }} 个已收录岗位 · {{ total }} 段任职 · 当日在任 {{ view.active_tenure_ids.length }} 段</p>
        <OrganizationCitation v-if="view.source_id && sources.has(view.source_id)" :source="sources.get(view.source_id)!" :day="day" />
      </div>
      <h4>机构版本 <span>{{ view.versions.length }}</span></h4>
      <p class="mb-2 text-[11px] text-paper-faint">区间为收录范围，不代表设立或撤销日期。</p>
      <article v-for="v in view.versions" :key="v.start_date" class="version" :class="{ current: containsDate(v, day), future: v.start_date > day }">
        <button class="date" title="定位到区间起点" @click="timeline.setDate(v.start_date)">{{ v.start_date }} — {{ v.end_date }}</button>
        <span v-if="containsDate(v, day)" class="ml-2 text-jade">观察日版本</span>
        <p class="text-paper">{{ v.name }} <span v-if="v.short_name && v.short_name !== v.name"> · {{ v.short_name }}</span></p>
        <p>{{ vocab?.institution_types[v.institution_type]?.label || v.institution_type }} <span v-if="v.institution_rank">· {{ vocab?.ranks[v.institution_rank] }}</span></p>
        <p v-if="v.aliases?.length">别名或牌子 · {{ v.aliases.join("、") }}</p>
      </article>
      <h4>沿革与职能承继 <span>截至观察日</span></h4>
      <p v-if="!view.events.length" class="text-[11px] text-paper-faint">暂无变更记录</p>
      <div v-for="(e,i) in view.events" :key="e.id ?? i" class="event">
        <button class="date" @click="timeline.setDate(e.date)">{{ e.date }}</button>
        <strong class="ml-2 text-paper">{{ vocab?.organization_events[e.kind] ?? e.kind }}</strong>
        <p v-for="change in changes(e)" :key="change">{{ change }}</p>
        <template v-if="e.related_id">
          <p>职能范围 · {{ e.scope }}</p>
          <button class="text-left text-jade underline" @click="path.push(e.related_id); search = ''">
            {{ e.outbound ? "移交至" : "承接自" }} {{ e.related_name }} ↗
          </button>
        </template>
        <OrganizationCitation v-if="e.source_id && sources.has(e.source_id)" :source="sources.get(e.source_id)!" :day="day" :locator="e.locator" />
        <p v-else class="source-note-meta">该日期未单列依据</p>
      </div>
      <h4>岗位历任 <span>{{ posts.length }} 个岗位</span></h4>
      <p v-if="!view.positions.length">本期暂无已收录的岗位任职。</p>
      <template v-else>
        <input v-model="search" class="action mb-2 w-full" type="search" aria-label="查找岗位或人员" placeholder="查找岗位、人员或记录 ID" />
        <p class="mb-2 text-[11px] text-paper-faint">按原始日期显示；任期含首尾日，最多计至观察日；转隶不拆分任期。</p>
        <p v-if="!posts.length">没有匹配的岗位或人员。</p>
        <details v-for="p in posts" :key="p.position_uid" class="post" :open="posts.length <= 2 || !!search">
          <summary class="cursor-pointer px-3 py-2 text-paper">
            {{ p.title }} <span class="ml-1 text-[11px] text-jade">{{ vocab?.position_status[p.status] }} · {{ p.tenures.length }} 段</span>
          </summary>
          <div class="space-y-2 px-3 pb-3">
            <p class="break-all text-[10px] text-paper-faint">{{ p.position_uid }}</p>
            <div v-for="v in p.versions" :key="v.start_date" class="text-[11px]">
              <span class="text-paper-faint">归属期 </span><span class="tabular-nums">{{ v.start_date }} — {{ v.end_date }}</span>
              · {{ v.title }} · {{ vocab?.ranks[v.rank_level] }}
            </div>
            <div v-for="e in p.changes" :key="e.id" class="event">
              <button class="date" @click="timeline.setDate(e.date)">{{ e.date }}</button> · {{ vocab?.organization_events[e.kind] }}
              <p v-for="change in changes(e)" :key="change">{{ change }}</p>
              <OrganizationCitation v-if="e.source_id && sources.has(e.source_id)" :source="sources.get(e.source_id)!" :day="day" :locator="e.locator" />
            </div>
            <article v-for="t in p.tenures" :key="t.tenure_id" class="appointment" :class="t.status">
              <div class="flex flex-wrap items-center gap-x-2">
              <button class="text-[13px] text-paper hover:text-jade hover:underline" @click="graphVersion ? emit('profile', t.officer_id) : officer.openOfficer(t.officer_id, day)">{{ t.officer_name }} ↗</button>
                <span :class="t.status === 'active' ? 'text-jade' : 'text-gold'">{{ t.other_organization ? vocab?.position_status[t.status] : vocab?.tenure_status[t.status === 'ended' ? 'left' : t.status] }}</span>
                <span v-if="t.is_acting">代理</span><span v-if="t.is_concurrent">兼任</span><span v-if="t.is_plural">多人岗位</span>
                <span class="ml-auto text-[10px]">#{{ t.tenure_id }}</span>
              </div>
              <p class="text-[11px]">{{ t.position_title }}</p>
              <p class="flex flex-wrap justify-between gap-x-2 tabular-nums"><span>{{ tenureDates(t) }}</span><span>{{ durationLabel(t) }}</span></p>
              <p v-if="t.issues.length" class="text-[11px] text-gold">{{ t.issues.map(k => messages[k] ?? k).join(" · ") }}</p>
              <details class="mt-1">
                <summary class="cursor-pointer text-[11px] text-paper-dim"><span class="source-note-mark">注</span> 任职依据 · 起任{{ vocab?.evidence_status[t.verified ? 'verified' : 'provisional'] }}</summary>
                <OrganizationCitation v-if="sources.has(t.source_id)" label="起任" :source="sources.get(t.source_id)!" :day="day" inline />
                <OrganizationCitation v-if="t.end_source_id && sources.has(t.end_source_id)" label="离任" :source="sources.get(t.end_source_id)!" :day="day" inline />
                <p v-else-if="t.end_date" class="text-[10px] text-paper-faint">离任未单列依据</p>
              </details>
            </article>
          </div>
        </details>
      </template>
      <p class="mt-3 break-all text-[10px] text-paper-faint">{{ view.organization_id }} · 版本 {{ view.dataset_version.slice(0,10) }}</p>
    </template>
  </section>
</template>

<style scoped>
h4 { @apply mb-2 mt-5 flex items-center justify-between text-sm text-paper; }
h4 span { @apply text-[10px] text-paper-faint; }
.action { @apply rounded border border-white/10 bg-ink-900 px-2 py-1.5 text-[11px]; color-scheme:dark; }
.date { @apply text-[11px] tabular-nums text-gold hover:underline; }
.version,.appointment,.post { @apply mb-2 rounded-lg border border-white/10 bg-white/[0.015]; }
.version,.appointment { @apply px-3 py-2; }
.current,.active { @apply border-jade/30; }
.future { @apply border-dashed border-gold/40 opacity-60; }
.future:focus-within,.future:hover { opacity:1; }
.event { @apply relative ml-1 border-l border-white/10 pb-3 pl-4; }
.event::before { content:""; @apply absolute -left-1 top-1.5 h-2 w-2 rounded-full border border-gold/70 bg-ink-900; }
</style>
