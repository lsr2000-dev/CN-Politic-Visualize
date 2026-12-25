<script setup lang="ts">
import { computed, ref } from "vue";
import { useTimelineStore } from "@/stores/timeline";
import { useAppStore } from "@/stores/app";
import { count, focusDays, isDuty, movementSummary, stepSeries, transfers, type Evolution, type Metric, type Movement, type Topic, type TimelinePoint } from "@/utils/committeeEvolution";
import { zoomAround, type Mark } from "@/utils/eventTimeline";
import EventTimeline from "./charts/EventTimeline.vue";
import ChartStepper from "./charts/ChartStepper.vue";
import CommitteeBreakdown from "./CommitteeBreakdown.vue";
import AppIcon from "./ui/AppIcon.vue";

const props = defineProps<{ view: Evolution }>();
const emit = defineEmits<{ inspect: [date: string, topic: Topic, movement?: Movement]; roster: [] }>();
const timeline = useTimelineStore();
const app = useAppStore();
const vocab = computed(()=>app.vocabulary!);
const metrics = computed(()=>({total:"全体", ...vocab.value.committee_roles}));
const topics = computed(()=>({all:"全部变动",promote:vocab.value.committee_actions.promote,
  leave:vocab.value.committee_actions.leave,duty:"履职状态"}));
const metric = ref<Metric>("total");
const topic = ref<Topic>("all");
const range = ref<[string,string]>();
const pinned = ref("");
const preview = ref("");
const charts = ref(false);
const start = computed(()=>range.value?.[0] ?? props.view.committee_term.start_date);
const end = computed(()=>range.value?.[1] ?? props.view.as_of);
const scope = computed(()=>props.view.timeline.filter(p=>p.date>=start.value && p.date<=end.value));
const series = computed(()=>stepSeries(props.view.timeline,start.value,end.value,metric.value));
const eligible = computed(()=>focusDays(scope.value,topic.value,!!range.value));
const selection = computed(()=>eligible.value.find(p=>p.date===pinned.value) ?? eligible.value.at(-1));
const active = computed(()=>eligible.value.find(p=>p.date===preview.value) ?? selection.value);
const at = computed(()=>eligible.value.findIndex(p=>p===selection.value));
const summary = computed(()=>active.value && movementSummary(active.value));
const label = computed(()=>metric.value==="total" ? "在册" : vocab.value.committee_roles[metric.value]);
const calendar = computed(()=>timeline.events.filter(e=>(e.type==="plenum" || e.type==="npc")
  && e.date>=start.value && e.date<=end.value && props.view.committee_term.organization_id===props.view.scope.organization_id));
const meetings = computed(()=>new Map(calendar.value.filter(e=>e.type==="plenum").map(e=>[e.date,e.label])));
const context = computed(()=>calendar.value.filter(e=>!scope.value.some(p=>p.date===e.date))
  .map(e=>({date:e.date,name:e.label,npc:e.type==="npc",
    label:e.type==="npc" ? e.label.replace(/^.*?全国人大/,"人大") : e.label.replace(props.view.committee_term.term_label,"")})));
function caption(p: TimelinePoint) {
  const meeting = meetings.value.get(p.date);
  if (meeting) return meeting.replace(props.view.committee_term.term_label,"");
  if (p.date===props.view.committee_term.start_date) return "届初";
  if (p.changes.some(c=>c.pending)) return "待核";
  const k = p.changes[0].kind;
  if (isDuty(k)) return "履职状态";
  return vocab.value.committee_actions[k] ?? "届满";
}
const marks = computed<Mark[]>(()=>scope.value.flatMap(p=>{
  const secondary = p.changes.every(c=>isDuty(c.kind));
  if (secondary && !range.value && topic.value!=="duty") return [];
  return [{date:p.date,label:caption(p),enabled:eligible.value.includes(p),secondary,
    value:count(p.after,metric.value),pending:p.changes.some(c=>c.pending)}];
}));
const headline = computed(()=>{
  const p = active.value, s = summary.value;
  if (!p || !s) return "";
  const total = count(p.after,"total"), diff = total-count(p.before,"total");
  if (p.date===props.view.committee_term.start_date) return "本届起点，共有 "+total+" 份在册资格";
  if (topic.value==="duty" || s.duty===s.total) return s.duty+" 条履职状态记录"+(s.duty===s.total?"，在册人数不变":"");
  if (s.pending===s.total) return "这次变动仍缺少已核验的依据";
  if (topic.value==="promote") return s.promotions+" 名候补委员递补为委员";
  if (topic.value==="leave") return "当日离任 "+(s.memberExits+s.alternateExits)+" 人";
  if (s.promotions && !s.other) {
    const change = p.after.member-p.before.member;
    if (!change) return "委员仍是 "+p.after.member+" 人，为什么名单变了？";
    if (change>0 && diff<0) return "委员增加 "+change+" 人，在册总数却减少 "+(-diff)+" 人";
    if (change<0) return s.memberExits+" 名委员离任，为什么委员只减少 "+(-change)+" 人？";
  }
  return diff ? "当日在册人数"+(diff>0?"增加 ":"减少 ")+Math.abs(diff)+" 人" : "名单有变动，在册人数不变";
});
const story = computed(()=>{
  const p = active.value, s = summary.value;
  if (!p || !s) return "";
  if (p.date===props.view.committee_term.start_date)
    return "初始名册包括 "+p.after.member+" 名委员和 "+p.after.alternate+" 名候补委员。";
  if (s.duty===s.total || topic.value==="duty") return "审查、暂停或恢复履职均不直接改变委员资格。";
  if (s.other) return p.changes.map(c=>(vocab.value.committee_actions[c.kind] ?? caption(p))+" "+c.count+" 人").join("，")+"。";
  return "";
});
const links = computed(()=>{
  if (!active.value || story.value) return [];
  const order = (m: Movement) => m.before==="member" ? 0 : m.kind==="promote" ? 1 : 2;
  return transfers(active.value).sort((a,b)=>order(a)-order(b));
});
function pin(date: string) {
  preview.value = "";
  pinned.value = date;
}
function move(step: number) {
  const point = eligible.value[at.value+step];
  if (point) pin(point.date);
}
function setTopic(next: Topic) {
  topic.value = next;
  preview.value = "";
  if (!scope.value.some(p=>p.date===pinned.value && eligible.value.includes(p))) pinned.value="";
}
function zoom(a: string,b: string) {
  range.value=[a,b];
  preview.value="";
}
function resetRange() {
  range.value=undefined;
  preview.value="";
}
function magnify() {
  if (range.value) return resetRange();
  const p = selection.value;
  if (!p) return;
  const bounds = zoomAround(marks.value.map(m=>m.date),p.date);
  if (bounds) {
    pin(p.date);
    zoom(...bounds);
  }
}
function openDay(date: string, filter: Topic, movement?: Movement) {
  pin(date);
  emit("inspect",date,filter,movement);
}
</script>

<template>
  <section class="overview chart-surface" aria-label="成员演变总览">
    <div class="bar">
      <h3>{{ label }}人数如何变化？</h3>
      <div class="seg" role="group" aria-label="统计范围">
        <button v-for="(name,key) in metrics" :key="key" :data-metric="key" :aria-pressed="metric===key" @click="metric=key as Metric">{{ name }}</button>
      </div>
      <button class="plain roster" @click="emit('roster')"><AppIcon name="users" :size="15"/>完整名册</button>
    </div>
    <div v-if="!view.timeline.length" class="empty">截至观察日，当前材料范围内没有可展示的资格记录。</div>
    <template v-else>
      <div class="bar options">
        <div class="topics" role="group" aria-label="节点筛选">
          <button v-for="(name,key) in topics" :key="key" :data-topic="key" :aria-pressed="topic===key"
            @click="setTopic(key)">{{ name }}</button>
        </div>
        <div class="range">
          <span>{{ start }} — {{ end }}</span>
          <button class="plain" :disabled="!range && (!selection || marks.length<2)" data-action="zoom" @click="magnify">
            <AppIcon :name="range?'refresh':'plus'" :size="14"/>{{ range?'恢复全程':'放大选段' }}
          </button>
        </div>
      </div>
      <EventTimeline :start="start" :end="end" :series="series" :marks="marks" :context="context" :label="label+'人数'"
        :selected="selection?.date ?? ''" :active="active?.date ?? ''" @select="pin" @preview="preview=$event" @zoom="zoom"/>
      <div class="key">
        <span>●　名册变化</span><span v-if="marks.some(m=>m.pending)" class="gold">◇　依据待核</span>
        <span v-if="marks.some(m=>m.secondary)" class="blue">○　履职状态</span>
        <span class="guide">拖选时间段放大 · 点击节点固定预览 · 方向键切换</span>
      </div>
      <section v-if="active && summary" class="preview chart-preview" aria-label="节点预览">
        <div class="bar">
          <div class="stamp"><strong>{{ meetings.get(active.date) || caption(active) }}</strong>
            <time>{{ active.date }}</time>
            <span v-if="summary.pending" class="gold">◇ {{ summary.pending }} 条依据待核</span>
          </div>
          <ChartStepper unit="节点" :index="eligible.indexOf(active)" :total="eligible.length" @move="move" />
        </div>
        <div class="explanation">
          <div aria-live="polite">
            <h4>{{ headline }}</h4>
            <p v-if="story">{{ story }}</p>
            <p v-else>
              <template v-for="(m,i) in links" :key="i">
                <button class="drill" @click="openDay(active.date,'all',m)">{{ m.count }} 名{{ m.before && vocab.committee_roles[m.before] }}{{ vocab.committee_actions[m.kind] }}</button>{{ i===links.length-1?'。':'，' }}
              </template>
              <span v-if="summary.promotions">递补只改变身份，不增加在册总数。</span>
            </p>
          </div>
          <div class="balance">
            <div v-for="k in (['total','member','alternate'] as const)" :key="k" :class="{ accented:metric===k }">
              <span>{{ k==='total'?'在册':vocab.committee_roles[k] }}</span>
              <template v-if="active.date!==view.committee_term.start_date">
                <b>{{ count(active.before,k) }}</b><span>→</span>
              </template>
              <template v-else><span/><span/></template>
              <b>{{ count(active.after,k) }}</b>
            </div>
          </div>
        </div>
        <div class="actions">
          <button class="primary" data-action="detail" @click="openDay(active.date,topic)">
            {{ topic==='all'?'查看当日记录':('查看'+topics[topic]) }} <AppIcon name="chevron-right" :size="15"/>
          </button>
          <button class="plain" :aria-expanded="charts" @click="charts=!charts">{{ charts?'收起图解':'变动图解' }}
            <AppIcon name="chevron-down" :class="{'rotate-180':charts}" :size="14"/></button>
          <button v-if="active.date!==view.as_of" class="plain" @click="timeline.setDate(active.date)">定位到当天</button>
        </div>
        <CommitteeBreakdown v-if="charts" :point="active" :metric="metric" @inspect="openDay(active.date,'all',$event)"/>
      </section>
      <div v-else class="empty">所选时段未收录匹配的变动。<button class="plain" @click="resetRange();setTopic('all')">查看全部节点</button></div>
    </template>
  </section>
</template>

<style scoped>
.overview { flex:1; overflow-y:auto; min-height:0; padding:16px clamp(16px,3.4vw,52px) 24px; font-size:14px; color:#bdcad3; background:linear-gradient(#0b121b,#0a1017); overscroll-behavior:contain }
.bar,.seg,.topics,.plain,.range,.stamp,.actions,.primary,.key { display:flex; align-items:center; gap:10px }
.bar,.actions,.stamp,.key,.options { flex-wrap:wrap }
h3,h4 { @apply font-display text-paper; font-size:clamp(20px,2vw,26px); line-height:1.45; font-weight:600 }
.seg { margin-left:auto; background:#151f2b; border:1px solid #2a3744; border-radius:9px; gap:2px; padding:3px }
.seg button,.topics button,.primary,.plain { min-height:34px; border-radius:6px; font-size:13px; padding:5px 12px; white-space:nowrap; justify-content:center }
.seg button[aria-pressed=true] { background:#183b38; color:#98e7d2 }
.plain { border:1px solid #354659; color:#c1d1de; gap:6px }
button:disabled { opacity:.4 }
button:not(:disabled):hover { color:#91e4d0; background:#15322f }
.options { margin-top:14px; padding-bottom:6px }
.topics { gap:4px; margin-left:-7px }
.topics button { padding:3px 8px; color:#a7b6c4 }
.topics button[aria-pressed=true] { color:#edc784; box-shadow:inset 0 -2px #c79851; border-radius:0 }
.range { margin-left:auto; color:var(--chart-muted); font-size:var(--chart-note); font-variant-numeric:tabular-nums }
.range .plain { padding:4px 8px; min-height:30px; font-size:12px }
.key { color:#83d2be; font-size:12px; gap:15px; padding:3px 0 16px }
.gold,.stamp strong { color:#e6bc76 }
.blue { color:#9cc2ed }
.guide { margin-left:auto; color:#94a7b6 }
.preview { padding:15px 22px 18px }
.stamp { font-size:13px; gap:14px }
.stamp strong { letter-spacing:.04em; font-weight:500; font-size:15px }

.explanation { display:grid; grid-template-columns:1fr minmax(190px,26%); gap:24px; align-items:center; margin:12px 0 14px }
h4 { font-size:clamp(18px,1.8vw,23px); margin-bottom:6px }
p { line-height:1.85 }
.drill { color:#a6e3d8; text-decoration:underline dotted #699e99; text-underline-offset:4px }
.balance { display:grid; gap:5px; border-left:1px solid #324456; padding-left:22px }
.balance div { display:grid; grid-template-columns:1fr 33px 24px 33px; text-align:center; align-items:center; color:#b2c1d0; font-size:13px }
.balance b { font-weight:500; font-size:15px }
.balance span:first-child { text-align:left }
.balance .accented { color:#8ee5cf }
.primary { background:var(--chart-accent); color:#092823; font-weight:600; border:1px solid #83d7be; gap:5px }
.empty { display:flex; justify-content:center; align-items:center; min-height:140px; gap:10px; flex-wrap:wrap }
@media(max-width:760px) {
  .overview { padding:12px 14px 24px }
  .guide { display:none }
  .seg { order:3; width:100% }
  .seg button { flex:1 }
  .roster { margin-left:auto }
  .bar { gap:8px }
  .options { margin-top:8px; gap:5px }
  .topics { gap:1px; margin-left:0 }
  .topics button { padding-inline:6px; font-size:12px }
  .range { margin:0; width:100%; justify-content:space-between }
  .key { gap:9px; font-size:11px }
  .preview { padding:12px }
  .stamp { gap:3px 8px; flex:1 }


  .topics button,.seg button,.range button,.roster,.actions button { min-height:44px }
  .explanation { display:block; margin:9px 0 }
  .balance { border:0; border-top:1px solid #304454; padding:8px 0 0; margin-top:8px; grid-template-columns:repeat(3,1fr) }
  .balance div { grid-template-columns:auto auto auto; font-size:12px }
  .balance span:first-child { grid-column:1/-1; text-align:center }
  .balance b { font-size:13px }
  .actions { gap:5px }
  .actions button { font-size:12px; padding:6px 8px }
}
@media(max-width:360px) {
  h3 { font-size:17px }
  .roster { font-size:12px; padding-inline:6px }
}
</style>
