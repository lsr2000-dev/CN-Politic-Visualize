<script setup lang="ts">
import { computed, nextTick, ref, shallowRef, watch } from "vue";
import AppIcon from "./ui/AppIcon.vue";
import { useAppStore, useOfficerStore } from "@/stores/app";
import { useTimelineStore } from "@/stores/timeline";
import { useDirectoryStore } from "@/stores/directory";
import { getOfficer, getOrganizationGraph, searchOfficers } from "@/api/client";
import { searchNodes, type GraphSnapshot } from "@/utils/organizationGraph";
import type { Officer } from "@/types";

const app=useAppStore();
const officer=useOfficerStore();
const timeline=useTimelineStore();
const directory=useDirectoryStore();
const dialog=ref<HTMLDialogElement>();
const input=ref<HTMLInputElement>();
const query=ref("");
const institutions=ref(false);
const people=shallowRef<Officer[]>([]);
const peopleTotal=ref(0);
const graph=shallowRef<GraphSnapshot>();
let graphDay="";
let graphPromise: Promise<GraphSnapshot>|null=null;
function loadGraph(day:string):Promise<GraphSnapshot>{
  if (graph.value?.as_of===day) return Promise.resolve(graph.value);
  if (graphDay!==day || !graphPromise) {
    graphDay=day;
    graphPromise=getOrganizationGraph(day,new AbortController().signal)
      .then(result=>{if(graphDay===day) graph.value=result;return result;})
      .catch(error=>{if(graphDay===day){graphDay="";graphPromise=null;}throw error;});
  }
  return graphPromise!;
}
const loading=ref(false);
const error=ref("");
const index=ref(0);
const scope=computed(()=>app.vocabulary?.temporal_scope);
const supported=computed(()=>scope.value && timeline.currentDate>=scope.value.coverage_start &&
  timeline.currentDate<=scope.value.coverage_end);
const results=computed(()=>institutions.value
  ? searchNodes(graph.value?.as_of===timeline.currentDate ? graph.value.nodes : [],query.value)
    .slice(0,30).map(n=>({name:n.name,id:n.id,note:n.id}))
  : people.value.map(p=>({name:p.name,id:p.id,
      note:[p.birth_year,p.native_place,p.education,
        p.aliases?.some(alias=>alias.toLowerCase().includes(query.value.trim().toLowerCase())) ? "别名匹配" : null,
        "#"+p.id].filter(Boolean).join(" · ")})));

watch([()=>app.searchOpen,()=>app.graphRequest,()=>officer.overlay],async ([open,graphOpen,detail])=>{
  if (!open) { dialog.value?.close(); return; }
  if (graphOpen || detail || dialog.value?.open) return;
  await nextTick();
  if (!app.searchOpen || app.graphRequest || officer.overlay) return;
  dialog.value?.showModal();
  input.value?.focus();
});

watch([query,institutions,()=>timeline.currentDate,()=>app.searchOpen],([text,org,day,open],_,cleanup)=>{
  index.value=0;
  error.value="";
  people.value=[];
  peopleTotal.value=0;
  loading.value=false;
  const value=text.trim();
  if (!open || !value || (org && (!supported.value || graph.value?.as_of===day))) return;
  const controller=new AbortController();
  const signal=controller.signal;
  loading.value=true;
  const timer=setTimeout(async ()=>{
    try {
      if (org) {
        await loadGraph(day);
      } else {
        const serial=/^#?(\d+)$/.exec(value);
        if (serial) {
          const items=[(await getOfficer(Number(serial[1]),day,signal)).officer];
          if (!signal.aborted) { people.value=items; peopleTotal.value=items.length; }
        } else {
          const result=await searchOfficers(value,signal);
          if (!signal.aborted) { people.value=result.items; peopleTotal.value=result.total; }
        }
      }
    } catch (e) {
      if (!signal.aborted) error.value=e instanceof Error ? e.message : "检索失败";
    } finally {
      if (!signal.aborted || org) loading.value=false;
    }
  },200);
  cleanup(()=>{clearTimeout(timer);controller.abort();});
});
function switchTo(org:boolean) {
  institutions.value=org;
  input.value?.focus();
}
const boundaryDay=computed(()=>{
  if (!scope.value) return "";
  return timeline.currentDate < scope.value.coverage_start ? scope.value.coverage_start : scope.value.coverage_end;
});
function jumpToBoundary() {
  if (boundaryDay.value) timeline.setDate(boundaryDay.value);
}
function showAllPeople() {
  directory.query=query.value.trim();
  directory.page=1;
  app.closeSearch();
  app.openDirectory();
}
function choose(i:number) {
  const item=results.value[i];
  if (!item || loading.value || !query.value.trim()) return;
  if (typeof item.id==="number") officer.openOfficer(item.id,timeline.currentDate);
  else if (supported.value) app.openGraph(item.id);
}
function navigate(e:KeyboardEvent) {
  if (e.isComposing) return;
  if (e.key==="Enter") { e.preventDefault(); choose(index.value); return; }
  const n=results.value.length;
  if (!n || !["ArrowDown","ArrowUp"].includes(e.key)) return;
  e.preventDefault();
  index.value=(index.value+(e.key==="ArrowDown"?1:-1)+n)%n;
  nextTick(()=>dialog.value?.querySelector(".active")?.scrollIntoView({block:"nearest"}));
}
</script>

<template>
  <dialog ref="dialog" class="palette chart-surface" aria-label="检索人物或机构"
    @keydown.stop @keydown.esc.prevent="app.closeSearch()" @cancel.prevent="app.closeSearch()" @click.self="app.closeSearch()">
    <section>
      <header>
        <button :aria-pressed="!institutions" @click="switchTo(false)">人物</button>
        <button :aria-pressed="institutions" @click="switchTo(true)">机构</button>
        <time>{{ timeline.currentDate }}</time>
        <button aria-label="关闭检索" @click="app.closeSearch()"><AppIcon name="close"/></button>
      </header>
      <label>
        <AppIcon name="search" :size="18" />
        <input ref="input" autofocus v-model="query" type="search" :aria-label="institutions?'搜索机构':'搜索官员'"
          :placeholder="institutions?'输入机构名称、别名或机构 ID':'输入姓名、籍贯或人员 ID'" @keydown="navigate"/>
      </label>
      <div class="results">
        <p v-if="institutions && !supported">
          机构检索可查 {{ scope?.coverage_start }} 至 {{ scope?.coverage_end }}。
          <button v-if="boundaryDay" class="boundary-day" @click="jumpToBoundary">切到 {{ boundaryDay }}</button>
        </p>
        <div v-else-if="!query.trim()" class="suggestions">
          <p>试试检索</p>
          <button v-for="name in (institutions?['国务院','外交部','全国人大','全国政协']:['李强','陈吉宁','应勇','马兴瑞','蔡奇','陈敏尔'])"
            :key="name" @click="query=name;input?.focus()">{{ name }}</button>
        </div>
        <p v-else-if="loading" role="status">检索中…</p>
        <p v-else-if="error" role="alert">{{ error }}</p>
        <p v-else-if="!results.length">未找到「{{ query }}」</p>
        <template v-else>
          <p v-if="!institutions" class="text-xs text-paper-faint">
            共匹配 {{ peopleTotal }} 位<template v-if="peopleTotal > results.length">，当前显示前 {{ results.length }} 位</template>
          </p>
          <button v-for="(item,i) in results" :key="item.id" :class="{active:index===i}" class="result"
            :data-officer="institutions?undefined:item.id" :data-organization="institutions?item.id:undefined"
            @pointermove="index=i" @click="choose(i)">
            <span>{{ item.name }}<small>{{ item.note }}</small></span>
            <AppIcon name="arrow-up-right"/>
          </button>
          <button v-if="!institutions && peopleTotal > results.length" class="show-all" @click="showAllPeople">
            在全国名册查看全部 {{ peopleTotal }} 位
          </button>
        </template>
      </div>
      <footer>↑ ↓ 选择　回车打开{{ institutions?'图谱':'档案' }}　Esc 关闭</footer>
    </section>
  </dialog>
</template>

<style scoped>
.palette { margin:0; padding:10dvh 12px 0; width:100%; height:100dvh; max-width:none; max-height:none; background:transparent; color:var(--chart-text) }
.palette::backdrop { background:#050a11bd; backdrop-filter:blur(4px) }
section { width:min(580px,100%); margin:auto; border:1px solid var(--chart-line); background:#101a25; border-radius:14px; box-shadow:0 12px 38px #0007; font-size:14px }
header,label,.result { display:flex; align-items:center; gap:10px; padding:10px 16px }
header,footer { font-size:12px; color:var(--chart-muted) }
time { margin-left:auto }
button { padding:8px 12px; border-radius:7px; min-height:38px }
button:hover,button[aria-pressed=true],.active { background:var(--chart-highlight); color:var(--chart-accent) }
label { border-block:1px solid var(--chart-line); background:#0a131c }
input { flex:1; min-width:0; font-size:16px; background:transparent; padding:4px; outline:none }
label:focus-within { border-color:var(--chart-accent) }
.results { max-height:52dvh; overflow:auto; overscroll-behavior:contain; padding:8px }
.result { width:100%; justify-content:space-between; text-align:left; overflow-wrap:anywhere }
.show-all { width:100%; margin-top:4px; color:var(--chart-accent); font-size:13px }
.boundary-day { margin-left:6px; padding:4px 8px; min-height:0; color:var(--chart-accent); font-size:13px }
small { display:block; color:var(--chart-muted); font-size:12px; margin-top:4px }
p { padding:12px; color:var(--chart-muted) }
footer { border-top:1px solid var(--chart-line); padding:12px 18px }
@media(max-width:560px){ button {min-height:44px} }
</style>
