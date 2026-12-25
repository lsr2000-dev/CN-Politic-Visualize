<script setup lang="ts">
import { usePanelDialog } from "@/composables/usePanelDialog";
import { computed, nextTick, ref, shallowRef, watch } from "vue";
import dayjs from "dayjs";
import { getCommitteeEvolution } from "@/api/client";
import { useAppStore, useOfficerStore } from "@/stores/app";
import { useChangesStore } from "@/stores/changes";
import { useTimelineStore } from "@/stores/timeline";
import { chronology, matchesTopic, roster, searchMandates, type Change, type Evolution, type Group, type Topic,
  type Mandate, type Movement, type Reference, type Role } from "@/utils/committeeEvolution";
import OrganizationCitation from "./OrganizationCitation.vue";
import AppIcon from "./ui/AppIcon.vue";
import CommitteeOverview from "./CommitteeOverview.vue";

const emit = defineEmits<{ close: [] }>();
const app = useAppStore();
const timeline = useTimelineStore();
const changes = useChangesStore();
const officer = useOfficerStore();
const vocab = computed(() => app.vocabulary);
const day = computed(() => timeline.currentDate);
const dialog = usePanelDialog();
const view = shallowRef<Evolution>();
const term = ref<string>();
const published = ref(false);
const error = ref("");
const retry = ref(0);
const group = ref<Group>("current");
const role = ref<Role | "">("");
const query = ref("");
const status = ref("");
const mode = ref<"roster"|"events">("roster");
const overview = ref(true);
const focusDate = ref("");
const movement = ref<Movement>();
const home = ref<HTMLElement>();
let origin: HTMLElement | null = null;
const kind = ref("");
const selected = ref("");
const highlight = ref(-1);
const sheet = ref(false);
const list = ref<HTMLElement>();
const groups: { key: Group; title: string; note: string }[] = [
  {key:"initial",title:"初始名册",note:"按届初身份归类。"},
  {key:"current",title:"在册",note:"按当日有效资格统计。"},
  {key:"actual",title:"实际履职",note:"在册扣除审查、停职和待核。"},
  {key:"departed",title:"离任",note:"按离任前最后身份归类。"},
  {key:"pending",title:"待核",note:"缺依据或关联待核，与其他组重叠。"},
];
const sources = computed(() => new Map(view.value?.sources.map(s=>[s.id,s])));
const rows = computed(() => searchMandates(view.value?.mandates ?? [], query.value));
const members = computed(() => roster(rows.value,group.value,role.value,status.value));
const dates = computed(() => chronology(rows.value,kind.value,movement.value)
  .filter(d=>!focusDate.value || d.date===focusDate.value));
const statuses = computed(() => [...new Set(view.value?.mandates.map(m=>m.status))]);
const kinds = computed(() => [...new Set(view.value?.mandates.flatMap(m=>m.history.map(e=>e.kind)))]);
const entries = computed(() => mode.value==="roster" ? members.value : dates.value.flatMap(d=>d.entries.map(item=>item.row)));
const current = computed(() => selected.value ? entries.value.find(r=>r.mandate_id===selected.value) : undefined);
const selectedEvent = computed(() => {
  if (mode.value !== "events" || !current.value) return -1;
  if (selected.value === current.value.mandate_id && current.value.history[highlight.value]
    && (!kind.value || current.value.history[highlight.value].kind === kind.value ||
        (kind.value==="duty" && matchesTopic(current.value.history[highlight.value].kind,"duty")))) return highlight.value;
  return dates.value[0]?.entries[0]?.index ?? -1;
});
const meetings = computed(() => new Map(timeline.events.map(e=>[e.date,e.label])));
const nodes = computed(() => timeline.events.filter(e=>view.value && e.date>=view.value.scope.coverage_start
  && e.date<=(view.value.known_at ?? view.value.scope.coverage_end)));
const labels = computed(() => vocab.value?.committee_roles);
function action(key: string) {
  if (key==="review") return "履职状态";
  if (key==="term_ended") return vocab.value?.identity_status.term_ended;
  return vocab.value?.committee_actions[key] ?? key;
}
function describe(e: Change) {
  if (e.kind==="review") return vocab.value?.identity_status[e.reason!] || action(e.kind);
  return [action(e.kind), e.reason && vocab.value?.identity_status[e.reason],
    e.after && e.after!==e.before && labels.value?.[e.after]].filter(Boolean).join(" · ");
}
function locator(r: Reference) {
  return r.locator || (r.ordinal != null ? "原文第 "+r.ordinal+" 项" : undefined);
}
function choose(m: Mandate, index = -1) {
  selected.value = m.mandate_id;
  highlight.value = index;
  sheet.value = true;
}
function exploreMap(day: string) {
  if (!day) return;
  const min = app.vocabulary?.temporal_scope?.coverage_start ?? timeline.rangeStart;
  const max = day > timeline.coverageEnd ? timeline.coverageEnd : day;
  const candidate = dayjs(max).subtract(1, "year").format("YYYY-MM-DD");
  changes.start = candidate < min ? min : candidate >= max ? min : candidate;
  changes.enabled = true;
  timeline.setDate(day);
  emit("close");
}
function chooseGroup(key: Group) {
  movement.value = undefined;
  group.value = key;
  focusDate.value = "";
  mode.value = "roster";
  role.value = "";
  query.value = status.value = "";
}
function allEvents() {
  movement.value = undefined;
  focusDate.value = kind.value = "";
  mode.value = "events";
}
function explore(date = "", filter: Topic = "all", flow?: Movement) {
  if (overview.value) origin = document.activeElement as HTMLElement;
  overview.value = false;
  selected.value = query.value = "";
  sheet.value = false;
  focusDate.value = date;
  movement.value = flow;
  kind.value = flow?.kind ?? (filter==="all"?"":filter);
  if (date) mode.value = "events";
  else chooseGroup("current");
  nextTick(()=>home.value?.focus({preventScroll:true}));
}
function back() {
  if (sheet.value) {
    sheet.value = false;
    selected.value = "";
    return;
  }
  selected.value = "";
  overview.value = true;
  nextTick(()=>origin?.focus({preventScroll:true}));
}
function cancel(e: Event) {
  if (!overview.value) { e.preventDefault(); back(); }
}
function setDate(e: Event) {
  const input = e.target as HTMLInputElement;
  if (input.value && input.checkValidity()) timeline.setDate(input.value);
  else input.value = day.value;
}
function profile(id: number) {
  void officer.openOfficer(id, day.value);
}
watch([mode,group,role,status,kind,query,focusDate,movement], () => {
  selected.value = "";
  highlight.value = -1;
  sheet.value = false;
  list.value?.scrollTo(0,0);
});
watch([day,published,term,retry], ([date,publicOnly,tid],previous,cleanup) => {
  const controller = new AbortController();
  cleanup(()=>controller.abort());
  view.value = undefined;
  movement.value = undefined;
  focusDate.value = "";
  error.value = "";
  if (previous?.[1] !== publicOnly || previous?.[2] !== tid) {
    selected.value = query.value = "";
    sheet.value = false;
  }
  getCommitteeEvolution(date, publicOnly, tid, controller.signal).then(result => {
    if (controller.signal.aborted) return;
    view.value = result;
    if (!statuses.value.includes(status.value)) status.value = "";
    if (kind.value!=="duty" && !kinds.value.includes(kind.value)) kind.value = "";
    if (selected.value && !entries.value.some(r=>r.mandate_id===selected.value)) {
      sheet.value = false;
      selected.value = "";
    }
  }).catch(e=>{ if (!controller.signal.aborted) error.value = e.message; });
}, { immediate:true });
</script>

<template>
  <Teleport to="body">
    <dialog ref="dialog" class="evolution" :class="{exploring:overview}" aria-labelledby="committee-heading"
      @close="emit('close')" @keydown.stop @keydown.esc.prevent="overview ? dialog?.close() : back()" @cancel="cancel">
      <header>
        <button v-if="!overview" ref="home" class="ctrl home" @click="sheet=false;back()">← 返回总览</button>
        <h2 id="committee-heading" class="font-display text-lg text-paper">委员会成员演变</h2>
        <button class="ctrl close" aria-label="关闭委员会成员演变" @click="dialog?.close()"><AppIcon name="close" /></button>
        <div class="tools">
          <label>观察日 <input type="date" class="ctrl" aria-label="观察日" :value="day"
            :min="vocab?.temporal_scope.coverage_start" :max="vocab?.temporal_scope.coverage_end" @change="setDate"/></label>
          <select v-if="view" class="ctrl meetings" aria-label="定位会议闭幕日" :value="meetings.has(day)?day:''" @change="setDate">
            <option disabled value="">会议节点</option>
            <option v-for="n in nodes" :key="n.date" :value="n.date">{{ n.label }} · {{ n.date }}</option>
          </select>
          <label><input type="checkbox" v-model="published" /> 仅用当日已公开材料</label>
        </div>
      </header>
      <p v-if="error" class="m-auto" role="alert">{{ error }} <button class="ctrl" @click="term=undefined;retry++">重新加载</button></p>
      <p v-else-if="!view" class="m-auto" role="status">正在还原观察日名册…</p>
      <template v-else>
        <div class="term-line">
          <select v-if="view.terms.length>1" v-model="term" class="ctrl" aria-label="委员会届次">
            <option v-for="(t,i) in view.terms" :key="t.id" :value="i===0?undefined:t.id">{{ t.organization_name }} · {{ t.term_label }}</option>
          </select>
          <strong v-else>{{ view.committee_term.organization_name }} · {{ view.committee_term.term_label }}</strong>
          <span>{{ view.committee_term.start_date }} 起{{ view.committee_term.end_date?'，至 '+view.committee_term.end_date:'' }}</span>
          <span class="ml-auto">{{ published ? "仅用当日公开材料" : "按现有材料回溯" }}</span>
        </div>
        <CommitteeOverview v-show="overview" :view="view" @inspect="explore" @roster="explore()"/>
        <template v-if="!overview">
        <OrganizationCitation v-if="view.committee_term.source_id && sources.has(view.committee_term.source_id)" class="px-4"
          :source="sources.get(view.committee_term.source_id)!" :day="day" :locator="view.committee_term.locator"/>
        <div v-if="!focusDate" class="metrics" aria-label="资格统计">
          <button v-for="g in groups" :key="g.key" :data-group="g.key" :aria-pressed="mode==='roster' && group===g.key" @click="chooseGroup(g.key)">
            <span>{{ g.title }}</span>
            <b>{{ view.groups[g.key].member+view.groups[g.key].alternate }}</b>
            <small>{{ labels?.member }} {{ view.groups[g.key].member }} · {{ labels?.alternate }} {{ view.groups[g.key].alternate }}</small>
          </button>
        </div>
        <div class="filters">
          <div class="switch">
            <button class="ctrl" :aria-pressed="mode==='roster'" @click="chooseGroup('current')">动态名册</button>
            <button class="ctrl" :aria-pressed="mode==='events' && !focusDate" @click="allEvents">全部变动</button>
          </div>
          <template v-if="mode==='roster'">
            <select v-model="role" class="ctrl" aria-label="身份筛选">
              <option value="">全部身份</option>
              <option v-for="(label,key) in labels" :key="key" :value="key">{{ label }}</option>
            </select>
            <select v-model="status" class="ctrl" aria-label="观察日状态">
              <option value="">全部状态</option>
              <option v-for="s in statuses" :key="s" :value="s">{{ vocab?.identity_status[s] }}</option>
            </select>
          </template>
          <select v-else v-model="kind" class="ctrl" aria-label="变动类型" @change="movement=undefined">
            <option value="">全部类型</option>
            <option value="duty">履职状态汇总</option>
            <option v-for="k in kinds" :key="k" :value="k">{{ action(k) }}</option>
          </select>
          <button v-if="movement" class="ctrl" aria-label="清除流向筛选" @click="movement=undefined">
            {{ movement.before ? labels?.[movement.before] : '新进入' }} → {{ movement.after ? labels?.[movement.after] : '离开名册' }} ×
          </button>
          <input v-model="query" class="ctrl search" type="search" aria-label="搜索资格" :placeholder="published?'资格或人员 ID':'姓名、资格或人员 ID'"/>
        </div>
        <div class="note">
          <span v-if="focusDate">{{ focusDate }} · {{ meetings.get(focusDate) || '当日变动' }}　选择记录查看历次身份与原文依据。</span>
          <span v-else>{{ mode==='roster' ? groups.find(g=>g.key===group)?.note : '按日期倒序；点击记录查看变动与依据。' }}</span>
          <span aria-live="polite">{{ entries.length }} {{ mode==='roster'?'份资格':'条记录' }}</span>
        </div>
        <div class="workspace">
          <section ref="list" class="list">
            <p v-if="!entries.length" class="p-6 text-center">当前日期和筛选条件下暂无记录。</p>
            <template v-else-if="mode==='roster'">
              <div class="line headings"><span>姓名 / 资格编号</span><span>{{ groups.find(g=>g.key===group)?.title }}身份</span><span>观察日状态</span><span>最近变动</span></div>
              <button v-for="m in members" :key="m.mandate_id" class="line record" :data-mandate="m.mandate_id"
                :aria-pressed="current?.mandate_id===m.mandate_id" @click="choose(m)">
                <span class="identity">{{ m.name || m.mandate_id }}<i v-if="m.flags.length" class="flag">待核</i></span>
                <span>{{ labels?.[m.roles[group]!] }}</span>
                <span :class="{warn:m.status!=='active'}">{{ vocab?.identity_status[m.status] }}</span>
                <span>{{ m.history.at(-1)?.date }} · {{ describe(m.history.at(-1)!) }}</span>
              </button>
            </template>
            <template v-else>
              <article v-for="d in dates" :key="d.date" class="event-day">
                <div class="day-heading">
                  <button @click="timeline.setDate(d.date)">{{ d.date }} ↗</button>
                  <strong v-if="meetings.has(d.date)">{{ meetings.get(d.date) }}</strong>
                  <span v-for="[k,n] in d.counts" :key="k">{{ action(k) }} {{ n }}</span>
                  <button class="explore" @click="exploreMap(d.date)">探索省级变化 ↗</button>
                </div>
                <div class="event-items">
                  <button v-for="item in d.entries" :key="item.row.mandate_id+'-'+item.index" class="record"
                    :data-event="item.event.kind" :aria-pressed="current===item.row && selectedEvent===item.index" @click="choose(item.row,item.index)">
                    <span class="identity">{{ item.row.name || item.row.mandate_id }}<i v-if="item.row.binding!=='linked'" class="flag">待核</i></span>
                    <span>{{ describe(item.event) }}</span>
                    <span v-if="!item.event.refs.length" class="flag">缺依据</span>
                    <span v-else-if="item.event.refs.some(r=>r.verified===false)" class="flag">依据待核</span>
                  </button>
                </div>
              </article>
            </template>
          </section>
          <aside v-if="current" :key="current.mandate_id+selectedEvent" :class="{sheet}" aria-label="资格演变详情">
            <button class="ctrl dismiss" @click="back">返回列表</button>
            <div class="flex flex-wrap items-center gap-2">
              <h3 class="font-display text-lg text-paper">{{ current.name || current.mandate_id }}</h3>
              <button v-if="current.name && current.officer_id!=null" class="text-jade" @click="profile(current.officer_id)">人物档案 ↗</button>
              <button class="text-jade" @click="exploreMap(selectedEvent >= 0 ? current.history[selectedEvent]?.date ?? day : day)">探索省级变化 ↗</button>
            </div>
            <p class="mt-1 break-all text-[11px]">{{ current.mandate_id }} · {{ vocab?.identity_status[current.status] }}</p>
            <p v-if="current.binding!=='linked'" class="warning">
              {{ current.binding_note || (current.binding==='disputed'?'人员关联存在争议':'尚未绑定人员档案') }}。按一份资格计数。
            </p>
            <OrganizationCitation v-if="current.profile_evidence && sources.has(current.profile_evidence.source_id)" label="档案关联"
              :source="sources.get(current.profile_evidence.source_id)!" :day="day" :locator="locator(current.profile_evidence)"/>
            <h4>资格区间</h4>
            <div v-for="p in current.periods" :key="p.start_date" class="period">
              <span>{{ labels?.[p.role] }}</span><span>{{ p.start_date }} — {{ p.end_date ?? '至今' }}</span>
            </div>
            <h4>历次变动与依据</h4>
            <div v-for="(e,i) in current.history" :key="i" class="change" :class="{highlight:i===selectedEvent}">
              <button class="text-jade" @click="timeline.setDate(e.date)">{{ e.date }} ↗</button>
              <strong class="ml-2 text-paper">{{ describe(e) }}</strong>
              <p v-if="e.before && e.after && e.before!==e.after">{{ labels?.[e.before] }} → {{ labels?.[e.after] }}</p>
              <p v-if="e.replaces_id">补选对应原资格 {{ e.replaces_id }}</p>
              <p v-if="!e.refs.length" class="source-note-meta">尚缺独立依据 · {{ vocab?.evidence_status.unknown }}</p>
              <template v-for="(r,j) in e.refs" :key="j">
                <span v-if="r.verified===false" class="warn">{{ vocab?.evidence_status.provisional }}</span>
                <OrganizationCitation v-if="sources.has(r.source_id)" :source="sources.get(r.source_id)!" :day="day" :locator="locator(r)" inline />
              </template>
            </div>
          </aside>
        </div>
        </template>
      </template>
    </dialog>
  </Teleport>
</template>

<style scoped>
.evolution { @apply m-auto max-h-none max-w-none overflow-hidden rounded-xl border border-white/10 bg-ink-950 text-xs text-paper-dim shadow-2xl backdrop:bg-black/70;
  width:min(1220px,96vw); height:92dvh; color-scheme:dark; font-variant-numeric:tabular-nums }
.evolution[open] { display:flex; flex-direction:column }
header,.tools,.tools label,.filters,.term-line,.switch,.day-heading,.period,.note { display:flex; align-items:center; gap:9px; flex-wrap:wrap }
header { border-bottom:1px solid #ffffff17; padding:13px 18px }
.tools { margin-left:auto }
.close { order:3 }
.ctrl { @apply rounded-md border border-white/10 bg-ink-900 px-2.5 py-2 text-xs text-paper-dim; min-width:0; max-width:100% }
.ctrl:hover,button[aria-pressed=true] { color:#8ad6c5; background:#13332f; border-color:#528a7c }
.explore { margin-left:auto; color:#9fd8c7; font-size:11px; padding:4px 6px; border-radius:6px }
.explore:hover { background:#13332f }
.meetings { max-width:210px }
.term-line { padding:13px 18px; color:#a8b0b9; font-size:11px }
.term-line strong { color:#e1c18d; font-size:14px; font-weight:500 }
.metrics { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:8px; padding:0 18px }
.metrics button { @apply rounded-lg border border-white/10 bg-ink-900; display:grid; grid-template-columns:1fr auto; text-align:left; align-items:baseline; padding:10px 14px; gap:6px; color:#c9c6bd }
.metrics button:hover,.metrics button[aria-pressed=true] { border-color:#458676; background:#102824 }
.metrics b { color:#e8e0cd; font:500 25px/1.15 Georgia,serif }
.metrics button[aria-pressed=true] b { color:#7ad6bd }
.metrics small { grid-column:1/-1; font-size:11px; color:#a3b2ba }
.filters { padding:15px 18px 9px }
.switch { gap:3px }
.search { margin-left:auto; width:min(250px,28%) }
.note { padding:0 18px 12px; font-size:11px; line-height:1.6; color:#a3b2ba }
.note span:last-child { margin-left:auto; color:#dbb878 }
.workspace { display:flex; flex:1; min-height:0; border-top:1px solid #ffffff16; position:relative }
.list,aside { min-height:0; overflow:auto; overscroll-behavior:contain }
.list { flex:1; min-width:0 }
.line { display:grid; width:100%; grid-template-columns:1.05fr .85fr .95fr 1.6fr; gap:6px; padding:10px 14px; text-align:left; align-items:center }
.record { border-bottom:1px solid #ffffff0d; font-size:12px; line-height:1.6; overflow-wrap:anywhere }
.record:hover { background:#ffffff09 }
.record[aria-pressed=true] { box-shadow:inset 3px 0 #7ac5b1 }
.headings,.day-heading { position:sticky; top:0; color:#a5b4c0; font-size:11px; background:#131e29; z-index:1 }
.identity { font-size:13px; color:#e8e0cd }
.line span:last-child { font-size:11px }
.flag { font-style:normal; font-size:10px; margin-left:6px; color:#e2b86d }
.day-heading { padding:10px 14px }
.day-heading button { color:#84cdbb; font-size:13px }
.day-heading strong { color:#e8e0cd }
.day-heading span { color:#e0ba79 }
.event-items { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(48%,175px),1fr)) }
.event-items .record { text-align:left; padding:9px 14px; border-right:1px solid #ffffff10 }
.event-items .identity { display:block }
aside { width:35%; min-width:310px; background:#0c131b; border-left:1px solid #ffffff18; line-height:1.75; padding:18px; overflow-wrap:anywhere }
.dismiss { float:right; display:block }
h4 { color:#d5ba84; margin:17px 0 7px; font-weight:500 }
.period { justify-content:space-between; border-top:1px solid #ffffff0c; padding:5px 0 }
.period span:first-child { color:#e8e0cd }
.change { padding:8px 12px 14px; border-left:2px solid #304f48; margin-left:3px; position:relative }
.change::before { content:""; position:absolute; left:-5px; top:15px; width:8px; height:8px; border-radius:50%; background:#78b9aa }
.highlight { background:#163029; border-color:#71c7af }
.warning,.warn { color:#e2b86d }
.warning { padding:8px; border-radius:5px; margin:8px 0; background:#d5a35010 }
@media(max-width:960px){
  .metrics button { padding:9px 7px; gap:4px }
  .metrics b { font-size:20px }
  .metrics small { font-size:10px }
  .line { grid-template-columns:1.2fr .9fr 1fr 1.3fr; padding:8px 10px }
  .meetings { max-width:120px }
}
@media(max-width:760px){
  .evolution { width:100vw; height:100dvh; border-radius:0; overflow-y:auto }
  header,.term-line,.filters,.note { padding:8px 10px; gap:6px }
  .filters { padding-bottom:0 }
  .tools { order:4; margin:0; width:100%; gap:6px; font-size:11px }
  .close { margin-left:auto }
  .ctrl { padding:6px; font-size:11px }
  .metrics { padding:0 9px; gap:4px }
  .metrics button { display:flex; flex-direction:column; align-items:center; justify-content:center; padding:6px 1px; font-size:11px }
  .metrics small { display:none }
  .search { width:auto; min-width:130px; flex:1 }
  .workspace { min-height:260px }
  .line { grid-template-columns:1.2fr 1fr 1fr; gap:3px; font-size:11px; padding:9px }
  .line span:last-child { display:none }
  .record .identity { font-size:12px }
  aside { display:none }
  aside.sheet { display:block; position:absolute; inset:0; width:100%; min-width:0; z-index:2; padding:12px }
  .dismiss { display:block; float:right }
  .term-line strong { font-size:12px }
}
@media(max-width:480px) { .meetings { max-width:95px } .tools label:last-child { margin-left:auto } }
.exploring { width:min(1080px,96vw); height:min(810px,94dvh) }
.exploring .term-line { padding-block:9px; background:#0b121b }
.home { color:#8cdbc6 }
.event-items .record { padding:14px; font-size:13px }
.event-items .identity { font-size:15px; margin-bottom:4px }
@media(max-width:760px){
  .exploring { width:100vw; height:100dvh }
  .exploring .term-line { font-size:10px }
  .evolution.exploring .tools { gap:4px }
  .exploring .tools label:last-child { margin-left:0 }
  .exploring .meetings { display:none }
  .evolution header h2 { font-size:16px }
  .evolution .home { padding-inline:4px }
}
</style>
