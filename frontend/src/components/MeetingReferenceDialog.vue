<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import AppIcon from "./ui/AppIcon.vue";
import { usePanelDialog } from "@/composables/usePanelDialog";
import {
  filterMeetings,
  formatDateRange,
  groupMeetingsByTerm,
  kindLabel,
  termLabel,
  termYearRange,
  type MeetingDataset,
  type MeetingEntry,
  type MeetingKind,
  type MeetingSource,
} from "@/utils/meetingReference";

const emit = defineEmits<{ close: [] }>();
const dialog = usePanelDialog();
const dataset = ref<MeetingDataset | null>(null);
const loading = ref(true);
const error = ref("");
const term = ref<number | "all">("all");
const kind = ref<MeetingKind | "all">("all");
const query = ref("");
let controller: AbortController | null = null;

async function load(): Promise<void> {
  controller?.abort();
  const current = new AbortController();
  controller = current;
  loading.value = true;
  error.value = "";
  try {
    const response = await fetch("/data/party-meetings.json", { signal: current.signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    dataset.value = await response.json() as MeetingDataset;
  } catch (caught) {
    if (current.signal.aborted) return;
    error.value = caught instanceof Error ? caught.message : "加载失败";
  } finally {
    if (!current.signal.aborted) loading.value = false;
  }
}

onMounted(load);
onBeforeUnmount(() => controller?.abort());

const visibleMeetings = computed(() => filterMeetings(dataset.value?.meetings ?? [], {
  term: term.value === "all" ? null : term.value,
  kind: kind.value === "all" ? "" : kind.value,
  query: query.value,
}));
const groups = computed(() => groupMeetingsByTerm(visibleMeetings.value));

function hasDetail(meeting: MeetingEntry): boolean {
  const detail = meeting.detail;
  if (!detail) return false;
  return Boolean(
    (detail.theme && detail.theme !== meeting.theme)
    || (detail.documents && detail.documents !== meeting.documents)
    || (detail.personnel && detail.personnel !== meeting.personnel),
  );
}

function sourceLabel(source: MeetingSource): string {
  return source.title || source.id || "来源";
}

function sourceMeta(source: MeetingSource): string {
  return [source.id, source.publisher].filter(Boolean).join(" · ");
}
</script>

<template>
  <Teleport to="body">
    <dialog
      ref="dialog"
      class="meetings-dialog chart-surface"
      aria-labelledby="meetings-title"
      @keydown.stop
      @keydown.esc.prevent="emit('close')"
      @close="emit('close')"
      @click.self="emit('close')"
    >
      <div class="meetings-shell">
        <header>
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <span class="h-3 w-[2px] bg-vermilion" />
              <span class="label-eyebrow">会议资料</span>
            </div>
            <h2 id="meetings-title">中共八大以来重要会议资料</h2>
            <p>
              中共八大（1956）— 二十届五中全会（2026）
              <template v-if="dataset"> · 共 {{ dataset.counts.total }} 场会议（全国代表大会 {{ dataset.counts.congresses }} · 中央全会 {{ dataset.counts.plenums }} · 全国代表会议 {{ dataset.counts.conferences }} · 政治局会议 {{ dataset.counts.politburo_meetings }} · 政治局常委会议 {{ dataset.counts.standing_committees }} · 中央工作会议 {{ dataset.counts.work_conferences }} · 文革碰头会 {{ dataset.counts.cr_groups }}）</template>
            </p>
          </div>
          <button class="close" aria-label="关闭会议资料" @click="emit('close')">
            <AppIcon name="close" :size="16" />
          </button>
        </header>

        <div class="meetings-toolbar">
          <div class="term-chips" role="group" aria-label="按届次筛选">
            <button :aria-pressed="term === 'all'" @click="term = 'all'">全部</button>
            <button
              v-for="value in dataset?.terms ?? []"
              :key="value"
              :aria-pressed="term === value"
              @click="term = value"
            >{{ termLabel(value) }}</button>
          </div>
          <div class="kind-switch" role="group" aria-label="按会议类型筛选">
            <button :aria-pressed="kind === 'all'" @click="kind = 'all'">全部</button>
            <button :aria-pressed="kind === 'congress'" @click="kind = 'congress'">全国代表大会</button>
            <button :aria-pressed="kind === 'plenum'" @click="kind = 'plenum'">中央全会</button>
            <button :aria-pressed="kind === 'conference'" @click="kind = 'conference'">全国代表会议</button>
            <button :aria-pressed="kind === 'politburo'" @click="kind = 'politburo'">政治局会议</button>
            <button :aria-pressed="kind === 'standing_committee'" @click="kind = 'standing_committee'">政治局常委会议</button>
            <button :aria-pressed="kind === 'work_conference'" @click="kind = 'work_conference'">中央工作会议</button>
            <button :aria-pressed="kind === 'cr_group'" @click="kind = 'cr_group'">文革碰头会</button>
          </div>
          <label class="search">
            <AppIcon name="search" :size="13" />
            <input v-model="query" type="search" aria-label="搜索会议资料" placeholder="搜索会议、主题、文件或人事变动" />
          </label>
        </div>

        <div class="meetings-body">
          <p v-if="loading" class="state">正在加载会议资料…</p>
          <div v-else-if="error" class="state warn" role="alert">
            会议资料加载失败：{{ error }}
            <button class="retry" @click="load">重试</button>
          </div>
          <template v-else-if="dataset">
            <p v-if="!visibleMeetings.length" class="state">没有符合条件的会议资料。</p>
            <section v-for="group in groups" :key="group.term" class="term-group">
              <div class="term-heading">
                <h3>{{ group.label }}</h3>
                <span>{{ termYearRange(group.meetings) }} · {{ group.meetings.length }} 场</span>
              </div>
              <article v-for="meeting in group.meetings" :key="meeting.id" class="meeting-card">
                <div class="meeting-top">
                  <time class="meeting-date">{{ formatDateRange(meeting.start, meeting.end) }}</time>
                  <span class="meeting-kind" :class="meeting.kind">{{ kindLabel(meeting.kind) }}</span>
                  <span v-if="meeting.location" class="meeting-location">{{ meeting.location }}</span>
                </div>
                <h4>{{ meeting.short }}</h4>
                <p v-if="meeting.name && meeting.name !== meeting.short" class="meeting-fullname">{{ meeting.name }}</p>
                <dl class="meeting-fields">
                  <template v-if="meeting.theme">
                    <dt>主题</dt><dd>{{ meeting.theme }}</dd>
                  </template>
                  <template v-if="meeting.documents">
                    <dt>文件</dt><dd>{{ meeting.documents }}</dd>
                  </template>
                  <template v-if="meeting.personnel">
                    <dt>人事</dt><dd>{{ meeting.personnel }}</dd>
                  </template>
                </dl>
                <details v-if="hasDetail(meeting)" class="meeting-more">
                  <summary>详细资料</summary>
                  <dl class="meeting-fields">
                    <template v-if="meeting.detail?.theme && meeting.detail.theme !== meeting.theme">
                      <dt>主题</dt><dd>{{ meeting.detail.theme }}</dd>
                    </template>
                    <template v-if="meeting.detail?.documents && meeting.detail.documents !== meeting.documents">
                      <dt>文件</dt><dd>{{ meeting.detail.documents }}</dd>
                    </template>
                    <template v-if="meeting.detail?.personnel && meeting.detail.personnel !== meeting.personnel">
                      <dt>人事</dt><dd>{{ meeting.detail.personnel }}</dd>
                    </template>
                  </dl>
                </details>
                <details v-if="meeting.sources?.length" class="source-note">
                  <summary><span class="source-note-mark">注</span> 来源（{{ meeting.sources.length }}）</summary>
                  <div class="source-note-body">
                    <p v-for="(source, index) in meeting.sources" :key="source.id ?? `${meeting.id}-${index}`" class="source-note-meta">
                      <a
                        v-if="source.url"
                        :href="source.url"
                        class="source-note-link"
                        target="_blank"
                        rel="noopener noreferrer"
                      >{{ sourceLabel(source) }} ↗</a>
                      <span v-else>{{ sourceLabel(source) }}</span>
                      <template v-if="sourceMeta(source)"> · {{ sourceMeta(source) }}</template>
                    </p>
                  </div>
                </details>
              </article>
            </section>
            <footer class="meetings-footer">
              <p>资料整理自项目 Reference 汇编，仅作查阅，不参与当前数据、主时间轴或统计计算。</p>
              <p v-if="dataset.excluded_notes.length">
                <template v-for="note in dataset.excluded_notes" :key="note.name">
                  {{ note.name }}（{{ note.start }}—{{ note.end }}）：{{ note.reason }}
                </template>
              </p>
            </footer>
          </template>
        </div>
      </div>
    </dialog>
  </Teleport>
</template>

<style scoped>
.meetings-dialog {
  margin: auto;
  width: min(980px, 96vw);
  max-width: none;
  max-height: 92dvh;
  padding: 0;
  border: 1px solid #263545;
  border-radius: 14px;
  background: #0d131b;
  color: #dce3e8;
  box-shadow: 0 24px 60px #000a;
}
.meetings-dialog::backdrop {
  background: #04090ee8;
  backdrop-filter: blur(3px);
}
.meetings-shell {
  display: flex;
  flex-direction: column;
  max-height: 92dvh;
  font-size: 12px;
}
header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px 14px;
  border-bottom: 1px solid #ffffff14;
}
h2 {
  margin: 4px 0 0;
  font-family: Georgia, serif;
  font-size: 22px;
  color: #f0e8d4;
}
header p {
  margin: 6px 0 0;
  color: #9eafbd;
  font-size: 11px;
  line-height: 1.5;
}
.close {
  flex: none;
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 8px;
  color: #aebdca;
}
.close:hover {
  background: #ffffff12;
  color: #fff;
}
.meetings-toolbar {
  display: grid;
  gap: 10px;
  padding: 12px 20px;
  border-bottom: 1px solid #ffffff10;
}
.term-chips,
.kind-switch {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.term-chips button,
.kind-switch button,
.retry {
  padding: 5px 9px;
  border: 1px solid #ffffff18;
  border-radius: 999px;
  color: #9eafbd;
  font-size: 11px;
}
.term-chips button:hover,
.kind-switch button:hover,
.retry:hover {
  color: #e7e0ce;
  background: #182532;
}
.term-chips button[aria-pressed="true"],
.kind-switch button[aria-pressed="true"] {
  color: #8bdcc6;
  border-color: #477c6f;
  background: #153330;
}
.search {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 9px;
  border: 1px solid #ffffff20;
  border-radius: 8px;
  background: #111b26;
  color: #8a9ba9;
}
.search input {
  min-width: 0;
  flex: 1;
  background: transparent;
  border: 0;
  outline: none;
  color: #e7e0ce;
  font-size: 12px;
}
.meetings-body {
  min-height: 0;
  overflow: auto;
  padding: 14px 20px 24px;
}
.state {
  padding: 32px 0;
  text-align: center;
  color: #aab8c4;
}
.state.warn {
  color: #e4b476;
}
.retry {
  margin-left: 8px;
  border-radius: 8px;
}
.term-group + .term-group {
  margin-top: 22px;
}
.term-heading {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 8px;
  padding-bottom: 6px;
  border-bottom: 1px solid #ffffff12;
}
.term-heading h3 {
  margin: 0;
  font-family: Georgia, serif;
  font-size: 17px;
  color: #efbf77;
}
.term-heading span {
  color: #8a9ba9;
  font-size: 11px;
}
.meeting-card {
  padding: 12px 13px;
  border: 1px solid #ffffff12;
  border-radius: 10px;
  background: #111b26;
}
.meeting-card + .meeting-card {
  margin-top: 8px;
}
.meeting-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  color: #93a5b4;
  font-size: 11px;
}
.meeting-date {
  font-variant-numeric: tabular-nums;
  color: #c8d0d8;
}
.meeting-kind {
  padding: 1px 7px;
  border: 1px solid #477c6f;
  border-radius: 999px;
  color: #8bdcc6;
  font-size: 10px;
}
.meeting-kind.plenum {
  border-color: #80653c;
  color: #efbf77;
}
.meeting-kind.conference {
  border-color: #5c7fa3;
  color: #a8c7e8;
}
.meeting-kind.politburo {
  border-color: #3f7a86;
  color: #90d3de;
}
.meeting-kind.standing_committee {
  border-color: #7a5b8c;
  color: #d3b3e6;
}
.meeting-kind.work_conference {
  border-color: #6b6f58;
  color: #d3d69e;
}
.meeting-kind.cr_group {
  border-color: #8a4a4a;
  color: #e2a6a6;
}
.meeting-location {
  margin-left: auto;
}
.meeting-card h4 {
  margin: 6px 0 0;
  font-size: 15px;
  color: #f0e8d4;
}
.meeting-fullname {
  margin: 3px 0 0;
  color: #8fa0ae;
  font-size: 11px;
}
.meeting-fields {
  display: grid;
  grid-template-columns: 34px minmax(0, 1fr);
  gap: 4px 8px;
  margin: 9px 0 0;
  line-height: 1.55;
}
.meeting-fields dt {
  color: #8a9ba9;
}
.meeting-fields dd {
  margin: 0;
  color: #d6dde4;
}
.meeting-more,
.meeting-card .source-note {
  margin-top: 9px;
}
.meeting-more summary {
  cursor: pointer;
  color: #9fd8c7;
  font-size: 11px;
}
.meetings-footer {
  margin-top: 20px;
  padding-top: 12px;
  border-top: 1px solid #ffffff12;
  color: #8394a3;
  font-size: 10px;
  line-height: 1.6;
}
@media (max-width: 640px) {
  header {
    padding: 14px 14px 12px;
  }
  h2 {
    font-size: 19px;
  }
  .meetings-toolbar {
    padding: 10px 14px;
  }
  .meetings-body {
    padding: 12px 14px 20px;
  }
  .meeting-location {
    width: 100%;
    margin-left: 0;
  }
}
</style>
