<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useAppStore } from "@/stores/app";
import { count, transfers, waterfall, type Metric, type Movement, type TimelinePoint } from "@/utils/committeeEvolution";

const props = defineProps<{point: TimelinePoint; metric: Metric}>();
const emit = defineEmits<{inspect:[movement: Movement]}>();
const app = useAppStore();
const vocab = computed(()=>app.vocabulary!);
const panel = ref<HTMLElement>();
const tabs = {flow:"人员流向", delta:"人数增减", dots:"席位点阵"};
const tab = ref<keyof typeof tabs>("flow");
const moves = computed(()=>transfers(props.point));
const caption = (k:string)=>vocab.value.committee_actions[k] ?? vocab.value.identity_status[k];
const chart = computed(()=>{
  const widths = moves.value.map(m=>m.count);
  const scale = 120/Math.max(1,widths.reduce((a,b)=>a+b,0));
  function column(side: "before"|"after") {
    const offsets = new Map<string,number>();
    const nodes = [];
    let y=0;
    for (const role of ["member","alternate",null] as const) {
      const items = moves.value.filter(m=>m[side]===role);
      const n = items.reduce((s,m)=>s+m.count,0);
      if (!n) continue;
      const label = role ? vocab.value.committee_roles[role] : side==="before"?"新进入":"离开名册";
      nodes.push({label,n,y,h:n*scale});
      for (const m of items) {
        offsets.set([m.before,m.after,m.kind].join(":"),y);
        y+=m.count*scale;
      }
      y+=28;
    }
    return {nodes,offsets};
  }
  const left = column("before"),right=column("after");
  const lines = moves.value.map(m=>{
    const key=[m.before,m.after,m.kind].join(":");
    const a=left.offsets.get(key)!, b=right.offsets.get(key)!, h=m.count*scale;
    const path="M0 "+a+" C110 "+a+" 150 "+b+" 260 "+b+" v"+h+" C150 "+(b+h)+" 110 "+(a+h)+" 0 "+(a+h)+"Z";
    return {key,path,m,color:m.after===null?"var(--chart-loss)":m.before?"var(--chart-gold)":"var(--chart-accent)"};
  });
  return {left,right,lines};
});
const steps = computed(()=>{
  const before=count(props.point.before,props.metric), after=count(props.point.after,props.metric);
  const deltas=waterfall(props.point,props.metric);
  const values=[before, ...deltas.map(d=>d.end),after];
  const min=Math.min(...values),max=Math.max(...values);
  const floor=Math.max(0,min-Math.max(2,(max-min)*.35));
  const map=(n:number)=>100*(n-floor)/Math.max(1,max-floor);
  return [
    {name:"变动前",bottom:0,height:map(before),value:before,sign:0},
    ...deltas.map(d=>({name:caption(d.kind),bottom:map(Math.min(d.start,d.end)),
      height:Math.abs(map(d.end)-map(d.start)), value:(d.delta>0?"+":"")+d.delta, sign:Math.sign(d.delta)})),
    {name:"变动后",bottom:0,height:map(after),value:after,sign:0},
  ];
});
onMounted(()=>panel.value?.scrollIntoView({block:"nearest"}));
</script>

<template>
  <section ref="panel" class="diagram" aria-label="变动图解">
    <nav>
      <button v-for="(text,key) in tabs" :key="key" :data-chart="key" :aria-pressed="tab===key" @click="tab=key">{{ text }}</button>
    </nav>
    <template v-if="tab==='dots'">
      <div class="dot-legend">
        <span>{{ vocab.committee_roles.member }} {{ point.after.member }}</span>
        <span>{{ vocab.committee_roles.alternate }} {{ point.after.alternate }}</span>
      </div>
      <div class="dots" aria-hidden="true">
        <i v-for="i in count(point.after,'total')" :key="i" :class="{alternate:i>point.after.member}"/>
      </div>
      <p>每个点代表当日一份在册资格。递补后只在新身份中计一次。</p>
    </template>
    <p v-else-if="!moves.length">当天仅有履职状态记录，在册资格没有变化。</p>
    <template v-else-if="tab==='flow'">
      <div class="flow">
        <div class="column">
          <div v-for="n in chart.left.nodes" :key="n.label" :style="{top:n.y+'px',height:n.h+'px'}">{{ n.label }} {{ n.n }}</div>
        </div>
        <svg width="100%" height="176" viewBox="0 0 260 176" preserveAspectRatio="none" aria-hidden="true">
          <path v-for="line in chart.lines" :key="line.key" :d="line.path" :fill="line.color" opacity=".8"/>
        </svg>
        <div class="column">
          <div v-for="n in chart.right.nodes" :key="n.label" :style="{top:n.y+'px',height:n.h+'px'}">{{ n.label }} {{ n.n }}</div>
        </div>
      </div>
      <div class="links">
        <button v-for="line in chart.lines" :key="line.key" :style="{color:line.color}"
          @click="emit('inspect',line.m)">
          {{ line.m.before ? vocab.committee_roles[line.m.before] : '' }}{{ caption(line.m.kind) }}{{ !line.m.before && line.m.after ? vocab.committee_roles[line.m.after] : '' }} {{ line.m.count }} ↗
        </button>
      </div>
      <p>只画本次发生身份变化的资格，带宽对应数量。左右两端表示变动前后。</p>
    </template>
    <template v-else>
      <div class="waterfall">
        <div v-for="step in steps" :key="step.name" class="bar">
          <i :class="{gain:step.sign>0,loss:step.sign<0}" :style="{bottom:step.bottom+'%',height:step.height+'%'}"><b>{{ step.value }}</b></i>
          <span>{{ step.name }}</span>
        </div>
      </div>
      <p>{{ metric==='total'?'在册总人数':vocab.committee_roles[metric]+'人数' }}的变化。首尾为人数，中间为各项增减，纵轴按变化范围放大。</p>
    </template>
  </section>
</template>

<style scoped>
.diagram { margin-top:18px; padding-top:14px; border-top:1px solid #364856; font-size:13px }
nav,.links,.dot-legend { display:flex; gap:6px; flex-wrap:wrap; justify-content:center }
button { border-radius:6px; padding:8px 10px; border:1px solid #374958 }
button:hover,button[aria-pressed=true] { color:#8de2cb; border-color:#4a8274; background:#163832 }
.flow { display:grid; grid-template-columns:90px 1fr 90px; max-width:680px; margin:22px auto 8px; gap:6px }
.column { position:relative }
.column div { position:absolute; display:flex; align-items:center; width:100%; padding:0 6px; border-left:4px solid #a7bcca; white-space:nowrap }
.column:first-child div { border:0; border-right:4px solid #a7bcca; justify-content:flex-end }
p { text-align:center; margin:12px auto 0; font-size:12px; color:var(--chart-muted) }
.dot-legend { margin:14px 0; gap:16px; color:var(--chart-accent) }
.dot-legend span+span { color:var(--chart-gold) }
.dots { display:grid; grid-template-columns:repeat(auto-fill,9px); justify-content:center; gap:4px; max-width:720px; margin:auto }
.dots i { width:9px; height:9px; border-radius:50%; background:var(--chart-accent) }
.dots .alternate { background:transparent; border:2px solid var(--chart-gold) }
.waterfall { margin:42px auto 36px; height:120px; display:flex; justify-content:space-around; max-width:660px; border-bottom:1px solid #607586 }
.bar { flex:1; position:relative; text-align:center }
.bar i { position:absolute; left:17%; width:66%; background:#7faace; min-height:2px; font-style:normal; border-radius:2px }
.bar .gain { background:#6dcdb5 }
.bar .loss { background:var(--chart-loss) }
.bar span,.bar b { width:100%; position:absolute; left:0; bottom:calc(100% + 4px) }
.bar span { top:calc(100% + 5px); bottom:auto }
@media(max-width:540px) {
  .diagram { font-size:12px }
  .flow { grid-template-columns:76px 1fr 76px; gap:0 }
  .column div { padding:0 2px }
  button { padding:8px 6px }
}
</style>
