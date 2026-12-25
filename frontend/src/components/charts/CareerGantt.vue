<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { useElementSize } from "@vueuse/core";
import { useAppStore } from "@/stores/app";
import { categoryColor, formatDate, formatTenureDuration } from "@/utils/format";
import { careerAxis } from "@/utils/careerChart";
import { chartIndex } from "@/utils/chartNavigation";
import type { CareerResponse, CareerSpan } from "@/types";
import ChartStepper from "./ChartStepper.vue";

const props = defineProps<{ career: CareerResponse }>();
const app = useAppStore();
const viewport = ref<HTMLElement>();
const rail = ref<HTMLElement>();
const {width:railWidth} = useElementSize(rail);
const expanded = ref(false);
const selected = ref<number>();
const preview = ref<number>();
const axis = computed(()=>careerAxis(props.career.range.from,props.career.range.to));
const ticks = computed(()=>{
  const every = Math.max(1,Math.ceil(axis.value.ticks.length*44 / Math.max(1,railWidth.value)));
  return axis.value.ticks.filter((t,i)=>i%every===0 && (100-t.left)*railWidth.value>=3200);
});
const cutoff = computed(()=>axis.value.cutoff(props.career.range.coverage_end));
const lanes = computed(()=>props.career.lanes.map(l=>({...l,...axis.value.place(l.spans)})).filter(l=>l.rows));
const items = computed(()=>lanes.value.flatMap(l=>l.positioned.map(p=>p.span))
  .sort((a,b)=>a.start_date.localeCompare(b.start_date) || a.tenure_id-b.tenure_id));
const index = computed(()=>items.value.findIndex(s=>s.tenure_id===(preview.value ?? selected.value)));
const active = computed(()=>items.value[index.value]);
watch(()=>props.career,()=>{
  preview.value=selected.value=undefined;
  expanded.value=false;
  viewport.value?.scrollTo(0,0);
});

function period(span: CareerSpan): string {
  const pattern = (precision: string | null) =>
    precision === "year" ? "YYYY" : precision === "day" ? "YYYY.MM.DD" : "YYYY.MM";
  const start = span.start_precision === "snapshot"
    ? "起始待考" : formatDate(span.start_date, pattern(span.start_precision));
  const end = span.end_date ? formatDate(span.end_date, pattern(span.end_precision)) : "至今";
  return `${start} — ${end}`;
}

function duration(span: CareerSpan): string {
  if (span.start_precision === "snapshot" && span.duration_days <= 0) return "起始待考";
  const approximate = span.start_precision !== "day" || (span.end_date && span.end_precision !== "day");
  return (approximate ? "约 " : "") + formatTenureDuration(span.duration_days);
}


function choose(i:number, focus=false) {
  const span=items.value[i];
  if (!span) return;
  selected.value=span.tenure_id;
  preview.value=undefined;
  nextTick(()=>{
    const btn=viewport.value?.querySelector<HTMLButtonElement>('[data-tenure="'+span.tenure_id+'"]');
    if (focus) btn?.focus({preventScroll:true});
    btn?.scrollIntoView({block:"nearest",inline:"nearest"});
  });
}
function step(e:KeyboardEvent,span:CareerSpan) {
  const next=chartIndex(e,items.value.indexOf(span),items.value.length,true);
  if (next===undefined) return;
  e.preventDefault();
  e.stopPropagation();
  choose(next,true);
}
function toggle(id:number) {
  preview.value=undefined;
  selected.value=selected.value===id ? undefined : id;
}
</script>

<template>
  <section class="chart-surface career" aria-label="任职时间图">
    <div v-if="!items.length" class="chart-hint">此时段暂无任职记录。</div>
    <template v-else>
      <div class="head">
        <span class="chart-hint">{{ career.range.from }} — {{ career.range.to }}</span>
        <button class="zoom" :aria-pressed="expanded" @click="expanded=!expanded; if(index>=0) choose(index)">
          {{ expanded?'恢复全程':'放大时间轴' }}
        </button>
        <ChartStepper unit="段任职" :index="index" :total="items.length" @move="choose(index+$event)" />
      </div>
      <div ref="viewport" class="viewport">
        <div class="canvas" :style="{width:expanded?'max(150%, '+Math.max(540,axis.ticks.length*60+108)+'px)':'100%'}">
          <div class="lane">
            <div class="label">任职地区</div>
            <div ref="rail" class="rail">
              <span v-for="tick in ticks" :key="tick.year" class="tick" :style="{left:tick.left+'%'}">{{ tick.year }}</span>
            </div>
          </div>
          <div v-for="lane in lanes" :key="lane.key" class="lane">
            <div class="label" :title="lane.full_label">{{ lane.label }}</div>
            <div class="rail" :style="{height:lane.rows*38+10+'px'}">
              <span v-for="tick in ticks" :key="tick.year" class="tick" :style="{left:tick.left+'%'}" />
              <span v-if="cutoff<100" class="cutoff" :style="{left:cutoff+'%'}" />
              <button v-for="{span,row,left,width} in lane.positioned" :key="span.tenure_id"
                :data-tenure="span.tenure_id" :aria-label="span.title+' · '+period(span)"
                :aria-pressed="selected===span.tenure_id"
                :class="{acting:span.is_acting,concurrent:span.is_concurrent,active:active?.tenure_id===span.tenure_id}"
                :style="{left:left+'%',width:width+'%',top:(row*38+8)+'px','--bar':categoryColor(span.category)}"
                @pointerenter="$event.pointerType==='mouse' && (preview=span.tenure_id)"
                @pointerleave="preview=undefined"
                @focus="($event.target as HTMLElement).matches(':focus-visible') && (preview=span.tenure_id)"
                @blur="preview=undefined" @click="toggle(span.tenure_id)" @keydown="step($event,span)">
                <span v-if="width*railWidth>=6000">{{ span.title }}</span>
              </button>
            </div>
          </div>
        </div>
      </div>
      <p v-if="cutoff<100" class="chart-hint">金色虚线标记数据截止日 {{ career.range.coverage_end }}。</p>
      <div class="chart-preview summary" aria-live="polite">
        <template v-if="active">
          <strong>{{ active.title }}</strong>
          <span v-if="active.is_acting"> · 代理</span><span v-if="active.is_concurrent"> · 兼任</span>
          <p>{{ period(active) }} · {{ duration(active) }}<template v-if="active.org_name"> · {{ active.org_name }}</template></p>
          <template v-if="selected===active.tenure_id">
            <details class="source-note">
              <summary>
                <span class="source-note-mark">注</span>
                任职依据与来源 · {{ app.vocabulary?.evidence_status[active.verified?'verified':'provisional'] }}
              </summary>
              <div class="source-note-body">
                <div class="source-note-row">
                  <template v-if="active.source?.url?.match(/^https?:\/\//i)">
                    <a :href="active.source.url" target="_blank" rel="noopener noreferrer" class="source-note-link">
                      {{ active.source.title ?? '任职依据' }} ↗
                    </a>
                  </template>
                  <span v-else>{{ active.source?.title ?? '来源未收录' }}</span>
                  <span v-if="active.source?.locator" class="source-note-meta"> · {{ active.source.locator }}</span>
                </div>
                <div v-if="active.end_source?.url?.startsWith('https://')" class="source-note-row">
                  <a :href="active.end_source.url" target="_blank" rel="noopener noreferrer" class="source-note-link">
                    任期结束依据 · {{ active.end_source.title }} {{ active.end_source.event_date }} ↗
                  </a>
                </div>
              </div>
            </details>
            <button class="clear" @click="toggle(active.tenure_id)">收起详情</button>
          </template>
          <span v-else class="chart-hint">点击或按回车查阅依据</span>
        </template>
        <template v-else>
          <strong>共 {{ items.length }} 段任职</strong>
          <p>指向横条预览，点击查看依据。可用方向键按起任日期逐段浏览。</p>
        </template>
      </div>
    </template>
  </section>
</template>

<style scoped>
.head,.lane { display:flex; align-items:center; gap:8px }
.head { margin-bottom:8px; flex-wrap:wrap }
.viewport { overflow-x:auto; border:1px solid var(--chart-line); border-radius:10px; background:#0b121b; scroll-padding-inline:88px 14px; scrollbar-gutter:auto }
.zoom { padding:6px 10px; font-size:var(--chart-note); border:1px solid var(--chart-line); border-radius:6px; color:var(--chart-muted) }
.zoom:hover,.zoom[aria-pressed=true] { background:var(--chart-highlight); color:var(--chart-accent) }
.lane { border-bottom:1px solid #ffffff14; font-size:var(--chart-note); color:var(--chart-muted); align-items:stretch }
.label { display:flex; align-items:center; position:sticky; left:0; z-index:2; width:84px; padding:8px; background:#111c28; color:var(--chart-text) }
.rail { position:relative; flex:1; margin-right:14px }
.tick,.cutoff { position:absolute; inset-block:0; border-left:1px solid #ffffff14; padding:7px 3px }
.cutoff { border-left:1px dashed var(--chart-gold) }
.rail button { position:absolute; height:32px; min-width:3px; overflow:hidden; text-align:left; background:color-mix(in srgb,var(--bar) 45%,#091017); border-radius:4px; border-left:3px solid var(--bar); color:#fff }
.rail .acting { background:repeating-linear-gradient(135deg,color-mix(in srgb,var(--bar) 60%,#091017) 0 5px,#182331 5px 10px) }
.rail .concurrent { border-bottom:2px dotted #fff }
.rail .active { z-index:1; box-shadow:0 0 0 2px var(--chart-accent) }
.rail button:focus-visible { outline:2px dashed var(--chart-text); outline-offset:1px }
.rail button span { display:block; padding:0 6px; overflow:hidden; white-space:nowrap; text-overflow:ellipsis }
.summary { padding:12px 16px; margin-top:12px; overflow-wrap:anywhere }
.summary strong { color:var(--chart-text) }
.summary p { font-size:13px }
.source-note { border-top:1px solid var(--chart-line); margin-top:8px; padding-top:6px; font-size:var(--chart-note) }
.clear { color:var(--chart-accent); text-decoration:underline; text-underline-offset:3px }
.clear { margin-top:8px; font-size:var(--chart-note) }
@media(max-width:560px) {
  .head .chart-hint { width:100% }
  .zoom { min-height:44px }
  .label { width:68px; padding:6px }
  .viewport { scroll-padding-inline-start:70px }
}
</style>
