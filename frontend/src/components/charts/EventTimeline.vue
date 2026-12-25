<script setup lang="ts">
import { computed, nextTick, ref, useId } from "vue";
import { useElementSize } from "@vueuse/core";
import { chartIndex } from "@/utils/chartNavigation";
import { clusterMarks, dateScale, type Mark } from "@/utils/eventTimeline";

const props = defineProps<{
  start: string; end: string; marks: Mark[]; series: { day: string; value: number }[];
  selected: string; active: string; label: string;
  context?: { date: string; name: string; label: string; npc: boolean }[];
}>();
const emit = defineEmits<{
  preview: [date: string]; select: [date: string]; zoom: [start: string, end: string];
}>();
const chart = ref<HTMLDivElement>();
const { width } = useElementSize(chart);
const uid = useId();
const compact = computed(() => width.value<620);
const scale = computed(() => dateScale(props.start,props.end,width.value));
const duty = computed(() => props.marks.some(m=>m.secondary));
const top = computed(()=>compact.value ? 68 : 83);
const bottom = computed(()=>compact.value ? 128 : 189);
const height = computed(() => bottom.value + (duty.value ? 101 : 48));
const graph = computed(() => {
  const values = props.series.map(p=>p.value);
  const low = Math.min(...values), high = Math.max(...values);
  const y = (value: number) => low===high ? (top.value+bottom.value)/2 :
    top.value+(high-value)*(bottom.value-top.value)/(high-low);
  const { x } = scale.value;
  const steps = props.series.map(({day,value},i) => (i ? "H"+x(day)+"V" : "M"+x(day)+" ")+y(value)).join(" ");
  const first = props.series.at(0), last = props.series.at(-1);
  const area = first && last ? steps+"V"+(bottom.value+9)+"H"+x(first.day)+"Z" : "";
  const pins = (secondary: boolean) => {
    const groups = clusterMarks(props.marks.filter(m=>m.secondary===secondary),x,secondary ? 46 : (compact.value?44:75));
    return groups.map(group=>{
      const targets = group.filter(m=>m.enabled);
      const mark = group.find(m=>m.date===props.active) ?? targets.find(m=>m.date===props.selected) ?? targets[0] ?? group[0];
      const px = x(mark.date);
      return { mark, targets, id:group[0].date, px, py:secondary ? bottom.value+72 : y(mark.value),
        pending:mark.pending, hiddenPending:group.some(m=>m!==mark && m.pending), length:group.length };
    });
  };
  const primary = pins(false);
  const ticks = [props.start,...primary.map(p=>p.mark.date),props.end].filter((d,i,a)=>a.indexOf(d)===i);
  const dates: string[] = [];
  for (const day of ticks) {
    if (day!==props.end && x(props.end)-x(day)<60) continue;
    if (!dates.length || x(day)-x(dates.at(-1)!)>=60) dates.push(day);
  }
  const context = (props.context ?? []).filter((c,i,items)=>
    primary.every(p=>Math.abs(p.px-x(c.date))>=75) && (i===0 || x(c.date)-x(items[i-1].date)>=75));
  return { steps, area, primary, sub:pins(true), dates, context };
});

function advance(targets: Mark[], date: string) {
  if (!targets.length) return;
  const i = targets.findIndex(m=>m.date===props.selected);
  if (targets.length>1 && i>=0) emit("select",targets[(i+1)%targets.length].date);
  else emit("select",date);
}
function step(e: KeyboardEvent, date: string) {
  const enabled = props.marks.filter(m=>m.enabled);
  const index = chartIndex(e,enabled.findIndex(m=>m.date===date),enabled.length);
  if (index===undefined) return;
  e.preventDefault();
  const next = enabled[index];
  emit("select",next.date);
  nextTick(()=>chart.value?.querySelector<HTMLButtonElement>('[data-date="'+next.date+'"]')?.focus({preventScroll:true}));
}
function preview(e: PointerEvent, date: string) {
  if (e.pointerType==="mouse" && !brush.value) emit("preview",date);
}
const brush = ref<{ origin: number; end: number }>();
function offset(e: PointerEvent) {
  return Math.min(width.value,Math.max(0,e.clientX-chart.value!.getBoundingClientRect().left));
}
function begin(e: PointerEvent) {
  if (e.button!==0 || props.start===props.end || (e.target as Element).closest("button")) return;
  chart.value!.setPointerCapture(e.pointerId);
  brush.value = { origin:offset(e),end:offset(e) };
}
function finish(e: PointerEvent) {
  if (!brush.value) return;
  const [a,b] = [brush.value.origin,offset(e)].sort((a,b)=>a-b);
  brush.value=undefined;
  const {day}=scale.value;
  if (b-a>=14 && day(a)<day(b)) emit("zoom",day(a),day(b));
}
</script>

<template>
  <div ref="chart" class="plot" :style="{ height:height+'px' }" :aria-label="label" role="group"
    @pointerdown="begin" @pointermove="brush && (brush.end=offset($event))" @pointerup="finish" @pointercancel="brush=undefined">
    <svg v-if="width" width="100%" :height="height" aria-hidden="true">
      <defs>
        <linearGradient :id="uid" x1="0" y1="0" x2="0" y2="1">
          <stop stop-color="#5fd0b7" stop-opacity=".21"/><stop offset="1" stop-color="#5fd0b7" stop-opacity=".015"/>
        </linearGradient>
      </defs>
      <path v-for="y in [top,(top+bottom)/2,bottom]" :key="y" :d="'M0 '+y+' H'+width" stroke="#253442" stroke-dasharray="3 5"/>
      <path :d="graph.area" :fill="'url(#'+uid+')'"/>
      <path :d="graph.steps" fill="none" stroke="var(--chart-accent)" stroke-width="2.6" stroke-linejoin="round"/>
      <line v-if="duty" x1="0" :x2="width" :y1="bottom+72" :y2="bottom+72" stroke="#59708f" stroke-dasharray="4 4"/>
      <g v-for="c in graph.context" :key="c.date" :transform="'translate('+scale.x(c.date)+',0)'"
        :fill="c.npc?'#a7b9e1':'#9aafc2'" :data-context="c.npc?'npc':'plenum'" class="calendar">
        <title>{{ c.name }} · {{ c.date }} 闭幕，未收录当日名册变动</title>
        <text text-anchor="middle" y="27" font-size="12">{{ c.label }}</text>
        <text text-anchor="middle" y="46" font-size="11">{{ c.date.slice(0,7).replace('-','.') }}</text>
        <line y1="54" :y2="bottom" :stroke="c.npc?'#566494':'#455567'" :stroke-dasharray="c.npc?'6 5':'2 5'"/>
      </g>
      <g v-for="p in graph.primary" :key="p.id" :opacity="p.targets.length?1:.5">
        <line :x1="p.px" :x2="p.px" y1="61" :y2="p.py-7" :stroke="p.mark.date===active?'#dfb56e':'#47606e'" stroke-dasharray="3 4" />
      </g>
      <text v-for="date in graph.dates" :key="date" :x="scale.x(date)" :y="bottom+33" text-anchor="middle" font-size="12" fill="#a6b7c7">
        {{ date.slice(0,7).replace('-','.') }}
      </text>
    </svg>
    <button v-for="p in [...graph.primary,...graph.sub]" :key="p.id" class="pin" :data-date="p.mark.date"
      :class="{ secondary:p.mark.secondary, pending:p.pending, highlighted:p.mark.date===active }"
      :style="{ left:p.px+'px',top:p.py+'px' }" :aria-pressed="selected===p.mark.date" :disabled="!p.targets.length"
      :aria-label="p.mark.date+' '+p.mark.label+' '+label+' '+p.mark.value+(p.pending?'，依据待核':'')+(p.length>1?'，共 '+p.length+' 个节点':'')"
      @pointerenter="preview($event,p.mark.date)" @pointerleave="emit('preview','')"
      @focus="($event.target as HTMLElement).matches(':focus-visible') && emit('preview',p.mark.date)"
      @blur="emit('preview','')" @click="advance(p.targets,p.mark.date)" @keydown="step($event,p.mark.date)">
      <span v-if="!p.mark.secondary" :style="{top:(31-p.py)+'px'}" class="caption">
        <span>{{ p.length>1 && p.mark.date!==active ? p.length+' 个节点' : p.mark.label }}</span>
        <b>{{ p.mark.value }}</b>
      </span>
      <span class="dot"><span v-if="p.mark.secondary && p.length>1">{{ p.length }}</span></span>
      <span v-if="p.hiddenPending && !p.pending" class="cluster-warning" aria-hidden="true">◇</span>
    </button>
    <div v-if="brush" class="brush" :style="{left:Math.min(brush.origin,brush.end)+'px',width:Math.abs(brush.end-brush.origin)+'px'}"/>
  </div>
</template>

<style scoped>
.plot { position:relative; touch-action:pan-y; user-select:none; cursor:crosshair; container-type:inline-size }
.plot svg { pointer-events:none; position:absolute; inset:0; overflow:visible }
.calendar { pointer-events:visiblePainted }
.pin { position:absolute; margin:-22px; width:44px; height:44px; display:grid; place-items:center; color:#c0d0dc; cursor:pointer }
.pin:disabled { opacity:.42; cursor:default }
.caption { position:absolute; display:grid; gap:4px; width:96px; text-align:center; font-size:14px; white-space:nowrap; justify-content:center }
.caption b { color:#e8e0cd; font:600 23px/1 Georgia,serif }
.dot { background:#71d3bd; border:2px solid #0c151f; width:14px; height:14px; border-radius:50%; box-shadow:0 0 0 1px #71d3bd; transition:box-shadow .16s }
.secondary .dot { display:grid; place-items:center; border:1px solid #8bb3e0; color:#b1d1ee; background:#15293e; width:23px; height:23px; box-shadow:none; font-size:12px }
.pending .dot { border:2px solid #edbc77; border-radius:2px; transform:rotate(45deg); background:#0c151f; box-shadow:none }
.pending .dot span { transform:rotate(-45deg) }
.cluster-warning { position:absolute; left:32px; top:1px; color:#edbc77; font-size:12px }
.highlighted .dot { background:var(--chart-gold); color:#14202a; box-shadow:0 0 0 6px #eabb6c30 }
.highlighted.pending .dot { background:#0c151f }
.highlighted.pending .dot span { color:var(--chart-gold) }
.highlighted .caption,.highlighted .caption b { color:#f3c983 }
.brush { position:absolute; inset-block:0; background:#67d4be20; border-inline:1px solid #67d4be; pointer-events:none }
@container (max-width:650px) {
  .caption { font-size:11px; width:50px }
  .caption b { font-size:19px }
}
@media(prefers-reduced-motion:reduce){.dot { transition:none }}
</style>
