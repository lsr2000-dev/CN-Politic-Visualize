<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue";
import { API_BASE, getTermQuality } from "@/api/client";
import { progress, readLog, recordLinks, relatedIssues, storageKey } from "@/utils/quality";
import type { QualityIssue, ReviewLog, ReviewState, TermQuality } from "@/utils/quality";

const emit = defineEmits<{ profile: [id: number, day: string] }>();
const report = shallowRef<TermQuality>();
const loading = ref(false);
const error = ref("");
const group = ref("");
const resumeCode = ref("");
const search = ref("");
const priority = ref(0);
const stage = ref("");
const page = ref(1);
const size = 24;
const activeId = ref("");
const history = ref<string[]>([]);
const list = ref<HTMLElement>();
const details = ref<HTMLElement>();
const relatedLimit = ref(6);
const log = shallowRef<ReviewLog>({});
const storageWarning = ref("");
const note = ref("");
const rows = computed(() => report.value?.issues ?? []);
const resumeTypes = [
  ["profile_lead", "身份线索待核"], ["bio_only", "仅有摘记"],
  ["no_resume", "缺简历"], ["resume_review", "分段待复核"],
];
const resumeFilters = computed(() => resumeTypes.map(([code, label]) => ({
  code, label, count: rows.value.filter(r => r.group === "resume" && r.code === code).length,
})).filter(item => item.count));
const sources = computed(() => new Map(report.value?.sources.map(s => [s.id, s])));
const category = computed(() => new Map(report.value?.categories.map(c => [c.key, c.label])));
const selected = computed(() => rows.value.find(r => r.id === activeId.value));
const linked = computed(() => selected.value ? relatedIssues(selected.value, rows.value) : []);
const paths = computed(() => selected.value && report.value ? recordLinks(selected.value, report.value, API_BASE) : []);
const reviewed = computed(() => rows.value.filter(r => state(r) === "reviewed").length);
const working = computed(() => rows.value.filter(r => state(r) === "working").length);
const checkCount = computed(() => Object.values(report.value?.checks ?? {}).reduce((sum, n) => sum + n, 0));
const priorities = ["全部优先级", "优先核查", "补充依据", "完善记录"];
function state(row: QualityIssue) { return log.value[row.id]?.state ?? "open"; }
const filtered = computed(() => {
  const needle = search.value.trim().toLowerCase();
  return rows.value.filter(r => (!group.value || group.value === r.group)
    && (group.value !== "resume" || !resumeCode.value || r.code === resumeCode.value)
    && (!priority.value || priority.value === r.priority) && (!stage.value || stage.value === state(r))
    && (!needle || [r.title, r.detail, r.id, r.field, ...r.links, ...r.sources.map(s => "#" + s),
      ...(r.leads?.map(lead => lead.locator) ?? [])]
      .join(" ").toLowerCase().includes(needle)));
});
const pages = computed(() => Math.max(1, Math.ceil(filtered.value.length / size)));
const slice = computed(() => filtered.value.slice((page.value - 1) * size, page.value * size));
watch(group, () => { resumeCode.value = ""; });
watch([group, resumeCode, search, priority, stage], () => { page.value = 1; activeId.value = ""; });
watch(pages, n => { page.value = Math.min(n, page.value); });
watch([page, filtered], () => list.value?.scrollTo(0, 0));
watch(selected, item => {
  note.value = item ? log.value[item.id]?.note ?? "" : "";
  relatedLimit.value = 6;
  details.value?.scrollTo(0, 0);
});

function open(id: string, follow = false) {
  if (follow) history.value.push(activeId.value);
  else history.value = [];
  activeId.value = id;
}

function save(state: ReviewState) {
  const row = selected.value;
  if (!row || !report.value) return;
  const next = { ...log.value, [row.id]: { state, note: note.value.trim(), updated: new Date().toISOString() } };
  log.value = next;
  try {
    localStorage.setItem(storageKey(report.value.dataset_version), JSON.stringify(next));
    storageWarning.value = "";
  } catch {
    storageWarning.value = "浏览器无法保存进度，本次更新仅在当前窗口有效。";
  }
}

let qualityController: AbortController | null = null;
async function load(day?: string) {
  qualityController?.abort();
  const current = new AbortController();
  qualityController = current;
  loading.value = true;
  error.value = "";
  try {
    const result = await getTermQuality(day, current.signal);
    if (current.signal.aborted) return;
    if (result.dataset_version !== report.value?.dataset_version) {
      log.value = {};
      try {
        log.value = readLog(localStorage.getItem(storageKey(result.dataset_version)));
        storageWarning.value = "";
      } catch {
        storageWarning.value = "无法读取本机复核记录。";
      }
    }
    report.value = result;
    activeId.value = "";
    page.value = 1;
  } catch {
    if (!current.signal.aborted) error.value = "核查失败，请检查服务和数据版本后重试。";
  } finally {
    if (qualityController === current) loading.value = false;
  }
}
onMounted(() => load());
onBeforeUnmount(() => qualityController?.abort());
</script>

<template>
  <section class="flex min-h-0 flex-1 flex-col gap-3 text-xs">
    <div v-if="error" role="alert" class="text-amber-200">{{ error }} <button @click="load(report?.as_of)">重试</button></div>
    <p v-if="loading" role="status" class="text-paper-dim">正在核对任职、名册和地图…</p>
    <template v-if="report">
      <div class="flex flex-wrap items-center gap-x-5 gap-y-2 text-paper-dim">
        <div class="flex items-baseline gap-2">
          <strong class="font-display text-2xl text-paper">{{ rows.length.toLocaleString() }}</strong> 条核查事项
        </div>
        <div class="flex items-center gap-2 tabular-nums">
          <span>核查中 {{ working }}</span>
          <span class="text-emerald-300">已复核 {{ reviewed }}</span>
          <progress aria-label="复核进度" class="hidden h-1.5 w-24 accent-jade sm:block" :value="reviewed" :max="rows.length || 1" />
        </div>
        <span class="ml-auto hidden text-paper-faint md:inline">{{ report.coverage_start }} 至 {{ report.coverage_end }} · 版本 {{ report.dataset_version.slice(0, 8) }}</span>
        <button :disabled="loading" @click="load(report.as_of)">重新核查</button>
      </div>
      <div class="flex shrink-0 gap-1 overflow-x-auto pb-1" aria-label="问题分类">
        <button :aria-pressed="!group" @click="group = ''">全部 {{ rows.length }}</button>
        <button v-for="item in report.categories" :key="item.key" :aria-pressed="group === item.key"
          @click="group = item.key">{{ item.label }} <span class="tabular-nums opacity-75">{{ item.count }}</span></button>
      </div>
      <div v-if="group === 'resume'" class="flex flex-wrap items-center gap-1" role="group" aria-label="履历核查范围">
        <button :aria-pressed="!resumeCode" @click="resumeCode = ''">全部履历</button>
        <button v-for="item in resumeFilters" :key="item.code" :aria-pressed="resumeCode === item.code"
          @click="resumeCode = item.code">{{ item.label }} {{ item.count }}</button>
      </div>
      <div v-if="group === 'consistency'" class="flex flex-wrap items-center gap-2 text-paper-dim">
        <label>对照日 <input type="date" :value="report.as_of" :min="report.coverage_start" :max="report.coverage_end"
          :disabled="loading" @change="load(($event.target as HTMLInputElement).value || report.coverage_end)" /></label>
        <span>共对照 {{ checkCount }} 项</span>
        <span v-for="(n, key) in report.checks" :key="key">{{ key }} {{ n }}</span>
      </div>
      <p v-if="group === 'relations'" class="text-paper-dim">
        已检查 {{ report.relations_checked }} 条权责关系的信源、原文位置与存续期。目录层级不作为权责依据。
      </p>
      <div class="flex flex-wrap gap-2">
        <input v-model="search" type="search" aria-label="查找二十届问题" placeholder="按姓名、机构、岗位、记录 ID 或 #来源编号搜索"
          class="min-w-48 flex-1" />
        <select v-model="priority" aria-label="优先级">
          <option v-for="(label, n) in priorities" :key="n" :value="n">{{ label }}</option>
        </select>
        <select v-model="stage" aria-label="处理进度">
          <option value="">全部进度</option>
          <option v-for="(label, key) in progress" :key="key" :value="key">{{ label }}</option>
        </select>
        <button @click="search = stage = group = ''; priority = 0; activeId = ''">重置筛选</button>
      </div>
      <div class="audit-layout" :class="{ inspecting: selected }">
        <div class="queue">
          <div ref="list" class="min-h-0 flex-1 divide-y divide-white/5 overflow-y-auto border-y border-white/10">
            <p v-if="!filtered.length" class="p-6 text-center text-paper-dim">
              {{ group === "consistency" && !report.categories.find(c => c.key === group)?.count
                ? "该日各入口的在任记录与在册人数一致" : "没有匹配的核查事项" }}
            </p>
            <button v-for="r in slice" :key="r.id" class="issue" :aria-pressed="r.id === activeId" @click="open(r.id)">
              <span class="flex min-w-0 flex-1 flex-col gap-1">
                <span class="flex items-center gap-2">
                  <span :class="r.priority === 1 ? 'text-amber-300' : 'text-paper-dim'">{{ category.get(r.group) }}</span>
                  <b class="truncate text-sm font-medium text-paper">{{ r.title }}</b>
                </span>
                <span class="truncate text-paper-dim">{{ r.detail }}</span>
                <span class="truncate font-mono text-[11px] text-paper-faint">#{{ r.key }} · {{ priorities[r.priority] }}</span>
              </span>
              <span :class="state(r) === 'reviewed' ? 'text-emerald-300' : 'text-paper-dim'">{{ progress[state(r)] }} ›</span>
            </button>
          </div>
          <footer class="mt-2 flex items-center gap-2 tabular-nums">
            <span class="mr-auto" aria-live="polite">共 {{ filtered.length }} 条</span>
            <button :disabled="page === 1" @click="page--">上一页</button>{{ page }} / {{ pages }}
            <button :disabled="page === pages" @click="page++">下一页</button>
          </footer>
        </div>
        <aside ref="details" class="min-h-0 overflow-y-auto rounded-lg border border-white/10 bg-ink-900 p-4">
          <template v-if="selected">
            <div class="flex items-center gap-2">
              <button v-if="history.length" @click="activeId = history.pop() ?? ''">← 上一条</button>
              <span class="text-amber-200">{{ category.get(selected.group) }} · {{ priorities[selected.priority] }}</span>
              <button class="ml-auto" @click="activeId = ''">返回列表</button>
            </div>
            <h3 class="mt-3 font-display text-lg">{{ selected.title }}</h3>
            <p class="mt-1 break-all font-mono text-paper-faint">{{ selected.id }}</p>
            <p class="my-3 break-words leading-relaxed text-paper-dim">{{ selected.detail }}</p>
            <div class="flex flex-wrap items-center gap-2">
              <button v-if="selected.officer_id != null" @click="emit('profile', selected.officer_id, report.as_of)">查看档案 #{{ selected.officer_id }}</button>
              <a v-for="link in paths" :key="link.url" :href="link.url" target="_blank" rel="noopener noreferrer">{{ link.label }} ↗</a>
            </div>
            <p v-if="selected.leads?.length" class="mt-3 text-amber-200">以下为待核线索，尚未写入个人简历。</p>
            <details v-if="selected.sources.length" class="source-note mt-3">
              <summary><span class="source-note-mark">注</span> 来源注释 · {{ selected.sources.length }} 条</summary>
              <div class="source-note-body">
                <p v-for="id in selected.sources" :key="id" class="source-note-row break-words">
                  <a v-if="sources.get(id)?.url" :href="sources.get(id)?.url ?? undefined" target="_blank" rel="noopener noreferrer"
                    class="source-note-link">#{{ id }} {{ sources.get(id)?.title }} ↗</a>
                  <span v-else>#{{ id }} {{ sources.get(id)?.title ?? '来源未登记' }} · 待核验</span>
                  <span v-if="selected.leads" class="source-note-meta mt-1 block">{{ selected.leads.find(r => r.source_id === id)?.locator }}</span>
                </p>
              </div>
            </details>
            <h4>本机复核记录</h4>
            <textarea v-model="note" aria-label="复核备注" maxlength="500" class="w-full" rows="2" placeholder="记录核对结果或待补材料，点击下方进度保存" />
            <div class="my-2 flex flex-wrap gap-2">
              <button v-for="(label, key) in progress" :key="key" :aria-pressed="state(selected) === key" @click="save(key)">{{ label }}</button>
            </div>
            <p class="leading-relaxed text-paper-faint" role="status">
              {{ log[selected.id] ? "已记录 " + new Date(log[selected.id].updated).toLocaleString() + "。" : "" }}
              仅存于本机浏览器，不修改主数据。
            </p>
            <h4>关联问题 · {{ linked.length }}</h4>
            <button v-for="other in linked.slice(0, relatedLimit)" :key="other.id" class="related" @click="open(other.id, true)">
              <span class="block truncate">{{ other.title }}</span>
              <span class="block truncate text-paper-dim">{{ other.detail }}</span>
            </button>
            <button v-if="linked.length > relatedLimit" class="mt-2" @click="relatedLimit += 12">显示更多</button>
          </template>
          <template v-else>
            <h3 class="font-display text-lg">核查概览</h3>
            <p class="my-3 leading-relaxed text-paper-dim">选择左侧事项，查看记录、关联问题和原始依据。缺少依据或记录交叠仅提示复核。</p>
            <button v-for="n in [1, 2, 3]" :key="n" class="related flex justify-between" @click="priority = n">
              <span>{{ priorities[n] }}</span>
              <b class="text-gold">{{ rows.filter(r => r.priority === n).length }} ›</b>
            </button>
            <h4>跨入口一致性 · {{ report.as_of }}</h4>
            <p class="mb-3 text-paper-dim">共对照 {{ checkCount }} 项，发现 {{ report.categories.find(c => c.key === 'consistency')?.count }} 处差异。</p>
            <button @click="group = 'consistency'; stage = search = ''; priority = 0">查看对照结果</button>
          </template>
        </aside>
      </div>
      <p v-if="storageWarning" role="alert" class="text-amber-300">{{ storageWarning }}</p>
    </template>
  </section>
</template>

<style scoped>
.audit-layout {
  display: grid; flex: 1; gap: 12px; min-height: 0;
  grid-template-columns: minmax(0, 1.5fr) minmax(18rem, 1fr);
  grid-template-rows: minmax(0, 1fr);
}
.queue { min-height: 0; min-width: 0; display: flex; flex-direction: column; }
.audit-layout aside { min-width: 0; overflow-wrap: anywhere; }
@media (max-width: 767px) {
  .audit-layout { grid-template-columns: minmax(0, 1fr); }
  .audit-layout:not(.inspecting) aside, .inspecting .queue { display: none; }
}
button,input,select,textarea { @apply rounded border border-white/10 bg-ink-800 px-2 py-1.5 text-xs; }
button { @apply whitespace-nowrap; }
button:hover:not(:disabled),button[aria-pressed=true] { @apply border-jade/70 bg-jade/10 text-emerald-200; }
button:disabled { @apply opacity-40; }
.issue { @apply flex w-full items-center gap-2 rounded-none border-transparent bg-transparent px-2 py-3 text-left; }
.related { @apply w-full rounded-none border-x-0 border-b border-t-0 border-white/5 bg-transparent py-2 text-left; }
h4 { @apply mb-2 mt-4 border-t border-white/10 pt-3 font-medium; }
a { @apply text-emerald-300 hover:underline; }
</style>
