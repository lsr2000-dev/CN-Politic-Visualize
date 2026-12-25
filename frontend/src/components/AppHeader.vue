<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { onClickOutside } from "@vueuse/core";
import AppIcon from "./ui/AppIcon.vue";
import { useAppStore } from "@/stores/app";
import { useCentralStore } from "@/stores/central";
import { useMapStore } from "@/stores/map";
import { useTimelineStore } from "@/stores/timeline";
import type { ViewMode } from "@/types";

const app = useAppStore();
const central = useCentralStore();
const map = useMapStore();
const timeline = useTimelineStore();
const scope = computed(()=>app.vocabulary?.temporal_scope);
const menu = ref<"tools"|"graph"|"evolution">();
const header = ref<HTMLElement>();
const trigger = ref<HTMLElement>();
const popover = ref<HTMLElement>();
const modes: Array<{ value: ViewMode; icon: "panel" | "float" | "maximize"; label: string }> = [
  { value: "sidebar", icon: "panel", label: "侧边栏" },
  { value: "floating", icon: "float", label: "浮动窗" },
  { value: "fullscreen", icon: "maximize", label: "全屏" },
];


function dismiss(restore=false) {
  if (!menu.value) return;
  menu.value=undefined;
  if (restore) trigger.value?.focus({preventScroll:true});
}
onClickOutside(header,()=>dismiss());
function toggle(key:NonNullable<typeof menu.value>,event:Event) {
  if (menu.value===key) return dismiss(true);
  trigger.value=event.currentTarget as HTMLElement;
  menu.value=key;
  nextTick(()=>popover.value?.querySelector("button")?.focus({preventScroll:true}));
}
function explore(key:"graph"|"evolution",event:Event,confirm=false) {
  if (!scope.value) return;
  const {coverage_start:start,coverage_end:end}=scope.value;
  if (timeline.currentDate<start || timeline.currentDate>end) {
    if (!confirm) return toggle(key,event);
    timeline.setDate(timeline.currentDate<start ? start : end);
  }
  dismiss(true);
  if (key==="evolution") app.openEvolution();
  else app.openGraph(undefined,central.selectedTeam ?? undefined);
}
function leave(event:FocusEvent) {
  if (event.relatedTarget && !header.value?.contains(event.relatedTarget as Node)) dismiss();
}
function home() {
  dismiss();
  if (app.directoryOpen) return app.closeDirectory();
  central.close();
  map.selectRegion(null);
}
</script>

<template>
  <header class="mast chart-surface" ref="header" @focusout="leave"
    @keydown.esc="menu && ($event.stopPropagation(),dismiss(true))">
    <div class="brand">
      <span class="seal">政</span>
      <h1>中国政治人事 <span>· 时空图谱</span></h1>
    </div>
    <nav v-if="app.ready" aria-label="主导航">
      <button :aria-current="!app.directoryOpen?'page':undefined" @click="home">
        <span class="wide">全国</span>地图
      </button>
      <button aria-label="委员会成员演变" @click="explore('evolution',$event)">委员<span class="wide">演变</span></button>
      <button aria-label="机构关系图谱" @click="explore('graph',$event)">机构<span class="wide">图谱</span></button>
      <button aria-label="全国官员名册" title="全国官员名册" :aria-current="app.directoryOpen?'page':undefined"
        @click="dismiss();app.openDirectory()"><span class="wide">全国</span>名册</button>
    </nav>
    <div class="actions">
      <button class="search" aria-label="检索人物或机构" @click="dismiss();app.openSearch()">
        <AppIcon name="search" :size="17"/><span>检索人物或机构</span><kbd>/</kbd>
      </button>
      <button class="tools" aria-label="工具与设置" :aria-expanded="menu==='tools'" @click="toggle('tools',$event)">
        <AppIcon name="layers" :size="17"/><span>工具</span><AppIcon class="caret" name="chevron-down" :size="13"/>
      </button>
    </div>
    <section v-if="menu" ref="popover" class="popover" :class="{scope:menu!=='tools'}">
      <template v-if="menu==='tools'">
        <h2>地图详情布局</h2>
        <div class="layouts">
          <button v-for="mode in modes" :key="mode.value" :aria-pressed="map.viewMode===mode.value"
            @click="map.setViewMode(mode.value);dismiss(true)">
            <AppIcon :name="mode.icon"/>{{ mode.label }}
          </button>
        </div>
        <button aria-label="历史时点对比" @click="dismiss(true);app.diffOpen=true"><AppIcon name="compare"/>历史时点对比</button>
        <button aria-label="数据质量" @click="dismiss(true);app.qualityOpen=true"><AppIcon name="check"/>数据质量与维护</button>
        <button aria-label="报告问题" @click="dismiss(true);app.openFeedback()"><AppIcon name="flag"/>报告问题 / 纠错</button>
        <button aria-label="系统说明" @click="dismiss(true);app.helpOpen=true"><AppIcon name="info"/>系统说明与快捷键</button>
        <p>数据截至 {{ app.meta?.dataset.coverage_end }}</p>
      </template>
      <template v-else-if="scope">
        <h2>{{ menu==='graph'?'机构图谱':'委员演变' }}的可查时段</h2>
        <p>{{ scope.coverage_start }} 至 {{ scope.coverage_end }}</p>
        <p>当前观察日 {{ timeline.currentDate }} 超出收录范围。</p>
        <button class="jump" @click="explore(menu,$event,true)">切换到 {{ timeline.currentDate<scope.coverage_start?scope.coverage_start:scope.coverage_end }} 查看</button>
        <button @click="dismiss(true)">保留当前日期</button>
      </template>
    </section>
  </header>
</template>

<style scoped>
.mast,.brand,nav,.actions,.actions button,.popover button,.layouts { display:flex; align-items:center }
.mast { position:relative; z-index:40; flex:none; height:4rem; padding:0 clamp(12px,2vw,32px); gap:clamp(16px,3.5vw,64px); border-bottom:1px solid #25313e; background:#0c1119f5; color:var(--chart-muted); font-size:14px }
.brand { gap:12px }
.seal { width:34px; height:34px; border-radius:5px; font-size:17px }
h1 { @apply font-display; color:var(--chart-text); font-size:17px; letter-spacing:.06em; white-space:nowrap }
nav { align-self:stretch; gap:4px }
button { white-space:nowrap; border-radius:7px; min-height:38px }
nav button { padding:0 clamp(10px,1.2vw,22px); position:relative }
nav button[aria-current] { color:var(--chart-accent); background:#15332f }
button:hover,.tools[aria-expanded=true] { background:#1b2936; color:var(--chart-text) }
.actions { margin-left:auto; gap:10px }
.actions button { gap:8px; padding:0 12px; font-size:13px; justify-content:center }
.search { background:#141e2a; border:1px solid #2a3949; min-width:170px }
kbd { margin-left:auto; border:1px solid var(--chart-line); padding:0 6px; border-radius:4px; font-size:12px }
.popover { position:absolute; top:calc(100% - 4px); right:16px; width:min(314px,calc(100vw - 20px)); padding:14px; background:#111b26; border:1px solid var(--chart-line); border-radius:12px; box-shadow:0 18px 48px #0009 }
.scope { left:50%; transform:translateX(-50%) }
h2,.popover p { font-size:12px; padding:4px 8px }
.popover>button { gap:12px; width:100%; padding:8px; color:var(--chart-text); font-size:14px }
.layouts { margin:6px 0 8px; gap:4px; padding-bottom:12px; border-bottom:1px solid var(--chart-line) }
.layouts button { gap:6px; flex:1; font-size:12px; justify-content:center }
.popover [aria-pressed=true],.popover .jump { color:var(--chart-accent); background:var(--chart-highlight) }
.popover .jump { margin-top:12px }
@media(max-width:1050px) { h1 span {display:none} .mast {gap:20px} .search {min-width:130px} }
@media(max-width:870px) {
  .search span,kbd,.tools span,.caret {display:none}
  .actions button { min-width:44px; padding:0 }
  .actions {gap:4px}
  .search {background:transparent;border:0}
  .mast {gap:10px}
  button {min-height:44px}
}
@media(max-width:690px) { h1 { display:none } nav button { padding:0 8px } }
@media(max-width:510px) {
  .wide {display:none}
  .mast {gap:4px; padding:0 8px}
  nav {flex:1;gap:1px}
  nav button { flex:1;min-width:44px;padding:0 4px }
  .popover {right:10px}
  .scope {right:auto}
}
@media(max-width:345px) { .brand {display:none} }
</style>
