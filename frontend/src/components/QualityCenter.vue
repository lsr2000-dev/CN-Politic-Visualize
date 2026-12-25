<script setup lang="ts">
import { usePanelDialog } from "@/composables/usePanelDialog";
import { useDebounceFn } from "@vueuse/core";
import { computed, defineAsyncComponent, onBeforeUnmount, ref, shallowRef, watch } from "vue";
import { getQuality } from "@/api/client";
import { useOfficerStore } from "@/stores/app";
import { useTimelineStore } from "@/stores/timeline";
import type { QualityReport } from "@/types";
import TermQuality from "./TermQuality.vue";
const TermMaintenance = defineAsyncComponent(() => import("./TermMaintenance.vue"));
const maintenance = ref(false);

const emit = defineEmits<{ close: [] }>();
const dialog = usePanelDialog();
const termAudit = ref(true);
const list = ref<HTMLElement>();
const officer = useOfficerStore();
const timeline = useTimelineStore();
const report = shallowRef<QualityReport>();
const failed = ref(false);
const tabs = { roster: "中央名册", people: "人物档案", tenures: "任职记录", identities: "党内身份", organizations: "组建依据", sources: "信源索引" };
const tab = ref<keyof typeof tabs>("roster");
const issue = ref("unlinked");
const term = ref(0);
const region = ref("");
const search = ref("");
const selected = ref<number>();
const page = ref(1);
const size = 30;
const rows = computed(() => report.value?.rows ?? []);
const sources = computed(() => report.value?.sources ?? []);
const index = computed(() => new Map(sources.value.map(s => [s.id, s])));
const refs = computed(() => new Map(Object.entries(report.value?.refs ?? {}).map(([id, count]) => [Number(id), count])));
const counts = computed<Record<string, number>>(() => report.value?.counts ?? {});
const issues = computed(() => report.value?.issues ?? []);
const regions = computed(() => report.value?.regions ?? []);
const docs = computed(() => sources.value.filter(s =>
  [s.id, s.title, s.publisher, s.published_at].join(" ").includes(search.value.trim())));
const showDocs = computed(() => tab.value === "sources" && selected.value == null);
const total = computed(() => showDocs.value ? docs.value.length : report.value?.total ?? 0);
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size)));
const offset = computed(() => (page.value - 1) * size);
const missing = computed(() => report.value?.missing ?? 0);
let qualityController: AbortController | null = null;
async function load() {
  qualityController?.abort();
  const current = new AbortController();
  qualityController = current;
  failed.value = false;
  try {
    report.value = await getQuality({
      page: page.value,
      page_size: size,
      group: tab.value,
      term: term.value || undefined,
      region: region.value || undefined,
      issue: issue.value || undefined,
      search: search.value.trim() || undefined,
      source: selected.value ?? undefined,
    }, current.signal);
  } catch {
    if (!current.signal.aborted) failed.value = true;
  } finally {
    if (qualityController === current) qualityController = null;
  }
}
const debouncedLoad = useDebounceFn(() => {
  if (!showDocs.value) void load();
}, 160);
watch([search, term, issue, region, selected, tab], () => {
  if (page.value !== 1) {
    page.value = 1;
    return;
  }
  list.value?.scrollTo(0, 0);
  void debouncedLoad();
});
watch(page, () => {
  list.value?.scrollTo(0, 0);
  if (!showDocs.value) void debouncedLoad();
});
function switchTab(key: keyof typeof tabs, ordinal = 0, id?: number) {
  tab.value = key;
  term.value = ordinal;
  search.value = region.value = "";
  issue.value = key === "roster" && !ordinal ? "unlinked" : "";
  selected.value = id;
}
onBeforeUnmount(() => qualityController?.abort());
function profile(id: number, day = timeline.currentDate) {
  void officer.openOfficer(id, day);
}
function showLibrary() {
  maintenance.value = false;
  termAudit.value = false;
  if (!report.value) void load();
}
</script>

<template>
  <Teleport to="body">
    <dialog ref="dialog" aria-labelledby="quality-title" @keydown.stop @close="emit('close')"
      class="m-auto h-[92dvh] max-h-none w-[96vw] max-w-6xl rounded-xl border border-white/10 bg-ink-950 text-sm text-paper shadow-2xl backdrop:bg-black/70">
      <div class="flex h-full flex-col gap-3 p-3 sm:p-6">
        <div class="quality-heading flex flex-wrap items-center gap-2">
          <h2 id="quality-title" class="font-display text-xl">数据质量中心</h2>
          <button :aria-pressed="!maintenance && termAudit" @click="maintenance = false; termAudit = true">二十届问题清单</button>
          <button :aria-pressed="!maintenance && !termAudit" @click="showLibrary">全库审计</button>
          <button :aria-pressed="maintenance" @click="maintenance = true">数据维护</button>
          <button class="ml-auto" aria-label="关闭数据质量中心" @click="dialog?.close()">关闭 ×</button>
        </div>
        <TermMaintenance v-if="maintenance" />
        <TermQuality v-show="termAudit && !maintenance" @profile="profile" />
        <template v-if="!termAudit && !maintenance">
        <div v-if="failed">读取失败 <button @click="load">重新加载</button></div>
        <p v-else-if="!report" role="status">正在核对档案与信源…</p>
        <template v-else>
          <div class="flex flex-wrap gap-x-5 gap-y-1 text-xs text-paper-dim">
            <span>初始名册待关联 <b class="text-gold">{{ missing }}</b></span>
            <span>任职已核验 {{ report.verified_tenures }} / {{ counts.tenures ?? 0 }}</span>
            <span>官方及官方媒体 {{ sources.filter(s => s.official).length }} 篇</span>
          </div>
          <div class="grid grid-cols-3 gap-2">
            <button v-for="t in report.terms" :key="t.term" class="text-left" @click="switchTab('roster', t.term)">
              <span class="flex flex-wrap justify-between gap-1">{{ t.label }} <b class="text-jade">{{ (100*t.linked/t.total).toFixed(1) }}%</b></span>
              <span class="my-2 block h-1 rounded bg-white/10"><span class="block h-full rounded bg-jade" :style="{width: (100*t.linked/t.total)+'%'}" /></span>
              <span class="text-xs text-paper-dim">已关联 {{ t.linked }}/{{ t.total }} <span class="hidden sm:inline">· 名单有据 {{ t.documented }}</span></span>
            </button>
          </div>
          <div class="flex shrink-0 gap-1 overflow-x-auto">
            <button v-for="(label, key) in tabs" :key="key" class="whitespace-nowrap" :aria-pressed="tab === key"
              @click="switchTab(key)">{{ label }} {{ key === 'sources' ? sources.length : counts[key] ?? 0 }}</button>
          </div>
          <div v-if="selected != null" class="flex items-center gap-3 text-xs text-jade">
            <button class="shrink-0" @click="switchTab('sources')">← 信源索引</button>
            <span class="truncate">{{ index.get(selected)?.title }}</span>
          </div>
          <div class="flex flex-wrap gap-2">
            <input v-model="search" type="search" class="min-w-24 flex-1" aria-label="检索审计记录"
              :placeholder="showDocs ? '标题、机构、日期或来源编号' : '搜索姓名、编号、岗位或原文位置'" />
            <select v-if="tab === 'roster'" v-model="term" aria-label="届次">
              <option :value="0">全部届次</option><option v-for="t in report.terms" :key="t.term" :value="t.term">{{ t.label }}</option>
            </select>
            <select v-if="tab === 'tenures'" v-model="region" aria-label="地区">
              <option value="">全部地区</option><option v-for="r in regions" :key="r">{{ r }}</option>
            </select>
            <select v-if="!showDocs" v-model="issue" aria-label="核查事项">
              <option value="">全部记录</option><option value="*">全部待核项</option>
              <option v-if="tab === 'roster'" value="unlinked">初始名单待关联</option>
              <option v-if="tab === 'tenures'" value="verified">任职已核验</option>
              <option v-if="tab === 'tenures'" value="unverified">任职待核验（全部）</option>
              <option v-for="label in issues" :key="label">{{ label }}</option>
            </select>
          </div>
          <p class="text-xs text-paper-faint">
            {{ tab === 'tenures' ? '日期含首尾日；交叠/间隔仅作复核线索。' :
               tab === 'roster' ? '进度按初始名单位置统计。' :
               tab === 'sources' ? '引用数按记录去重。' : '待核项按已有字段检查；缺项不代表事实不存在。' }}
          </p>
          <div ref="list" class="min-h-0 flex-1 divide-y divide-white/5 overflow-y-auto border-y border-white/10">
            <p v-if="!total" class="p-5 text-center text-paper-dim">没有匹配的记录</p>
            <template v-if="showDocs">
              <article v-for="s in docs.slice(offset, offset+size)" :key="s.id">
                <div class="flex-1">
                  <a v-if="s.url" :href="s.url" target="_blank" rel="noopener noreferrer">{{ s.title }} ↗</a>
                  <span v-else>{{ s.title }} · 待核验</span>
                  <p class="text-xs text-paper-faint">#{{ s.id }} · {{ s.publisher }} {{ s.published_at }}</p>
                </div>
                <button @click="switchTab('sources', 0, s.id)">引用 {{ refs.get(s.id) ?? 0 }} 条</button>
              </article>
            </template>
            <template v-else>
              <article v-for="r in rows" :key="r.group+r.key">
                <div class="w-32">
                  <button v-if="r.officer_id" @click="profile(r.officer_id)">{{ r.title }} ↗</button>
                  <span v-else>{{ r.title }}</span>
                  <div class="text-xs text-paper-faint">{{ tabs[r.group] }} · {{ r.key }}</div>
                </div>
                <div class="min-w-40 flex-1 text-xs text-paper-dim">
                  <span v-if="r.verified" class="mr-1 text-jade">已核验</span>{{ r.detail }}
                  <div v-if="r.issues.length" class="mt-1 text-gold">{{ r.issues.join(" · ") }}</div>
                  <div v-for="item in r.related" :key="item" class="mt-1 text-paper-faint">{{ item }}</div>
                </div>
                <div class="flex max-w-64 flex-wrap gap-2 text-xs">
                  <template v-for="id in r.sources" :key="id">
                    <a v-if="index.get(id)?.url" :href="index.get(id)?.url ?? undefined" :title="index.get(id)?.title"
                      target="_blank" rel="noopener noreferrer" class="source-note-link inline-flex items-center gap-0.5 text-[10px]">
                      <span class="source-note-mark">注</span>{{ r.group === "tenures" ? (r.end_source_id === id ? "结束" : "任职") : "原文" }} #{{ id }} ↗
                    </a>
                    <span v-else class="source-note-meta">{{ index.get(id)?.title ?? '来源缺失' }}</span>
                  </template>
                </div>
              </article>
            </template>
          </div>
          <div class="flex items-center gap-3 text-xs tabular-nums">
            <span class="mr-auto" aria-live="polite">共 {{ total }} 条</span>
            <button :disabled="page <= 1" @click="page--">上一页</button>
            {{ page }} / {{ totalPages }}
            <button :disabled="page >= totalPages" @click="page++">下一页</button>
          </div>
        </template>
        </template>
      </div>
    </dialog>
  </Teleport>
</template>

<style scoped>
.quality-heading { display: grid; grid-template-columns: auto auto auto 1fr auto; justify-items: start; }
@media (max-width: 640px) {
  .quality-heading { display: flex; }
  .quality-heading h2 { flex: 1 0 60%; }
  .quality-heading button:not(:last-child) { order: 1; }
}
button,input,select { @apply rounded border border-white/10 bg-ink-900 px-2 py-1.5 text-xs; }
button:hover:not(:disabled),button[aria-pressed=true] { @apply border-jade/50 text-jade; }
button:disabled { @apply opacity-40; }
article { @apply flex flex-wrap items-center gap-3 px-1 py-3; }
a { @apply text-jade hover:underline; }
</style>
