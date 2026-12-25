<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useAppStore, useOfficerStore } from "@/stores/app";
import { useCentralStore } from "@/stores/central";
import { detailKey } from "@/utils/navigation";
import OfficerDrawer from "./OfficerDrawer.vue";
import SeatDrawer from "./SeatDrawer.vue";
import AppIcon from "./ui/AppIcon.vue";

const app=useAppStore();
const central=useCentralStore();
const officer=useOfficerStore();
const dialog=ref<HTMLDialogElement>();
const backButton=ref<HTMLButtonElement>();
const origins:HTMLElement[]=[];
const labels={officer:"官员档案",seat:"席位沿革"};
const current=computed(()=>officer.trail.at(-1)!);
const origin=computed(()=>{
  const parent=officer.trail.at(-2);
  if (parent) return labels[parent.kind];
  if (app.graphRequest) return "机构图谱";
  if (app.evolutionOpen) return "委员演变";
  if (app.qualityOpen) return "数据质量";
  if (app.searchOpen) return "检索结果";
  if (app.directoryOpen) return "全国名册";
  if (central.selectedInstitution) return "机构详情";
  if (central.selectedTeam) return "中央机构";
  return "地图";
});
onMounted(()=>dialog.value?.showModal());
onBeforeUnmount(()=>dialog.value?.close());
watch(()=>officer.trail.length,async (depth,previous)=>{
  if (depth>previous && document.activeElement instanceof HTMLElement)
    origins[previous]=document.activeElement;
  const target=depth<previous ? origins[depth] : null;
  await nextTick();
  (target?.isConnected ? target : backButton.value)?.focus({preventScroll:true});
},{flush:"sync"});
</script>

<template>
  <Teleport to="body">
    <dialog ref="dialog" class="detail-shell chart-surface" :aria-label="labels[current.kind]"
      @cancel.prevent="officer.back()" @keydown.esc.prevent.stop="officer.back()" @keydown.stop @click.self="officer.back()">
      <aside :class="current.kind">
        <header>
          <button ref="backButton" class="return" @click="officer.back()"><AppIcon name="arrow-left" />返回{{ origin }}</button>
          <span>{{ labels[current.kind] }}</span>
          <time>{{ current.date }}</time>
          <button class="close" :aria-label="'关闭'+labels[current.kind]" @click="officer.back()"><AppIcon name="close"/></button>
        </header>
        <section v-for="(item,i) in officer.trail" :key="detailKey(item)" v-show="i===officer.trail.length-1">
          <OfficerDrawer v-if="item.kind==='officer'" :id="item.id" :date="item.date" />
          <SeatDrawer v-else :context="item.context" :date="item.date" />
        </section>
      </aside>
    </dialog>
  </Teleport>
</template>

<style scoped>
.detail-shell { position:fixed; inset:0; margin:0; max-width:none; width:100%; height:100dvh; max-height:none; background:transparent; color:var(--chart-text); overflow:clip }
.detail-shell::backdrop { background:#060b11a8; backdrop-filter:blur(2px) }
aside,section { display:flex; flex-direction:column; min-height:0 }
aside { height:100%; width:min(800px,100vw); margin-left:auto; background:#0d131b; border-left:1px solid #ffffff1f; box-shadow:-8px 0 40px #0006 }
.seat { width:min(580px,100vw) }
section { flex:1 }
header,button { display:flex; align-items:center; gap:8px }
header { flex:none; padding:10px 18px; background:#111c27; border-bottom:1px solid var(--chart-line); font-size:14px }
button { height:38px; padding:0 8px; color:var(--chart-accent); border-radius:6px; font-size:13px }
button:hover { background:var(--chart-highlight) }
header span { padding-left:16px; border-left:1px solid var(--chart-line) }
time { margin-left:auto; font-size:12px; color:var(--chart-muted) }
.close { width:38px; justify-content:center; color:var(--chart-text) }
@media(max-width:520px) { header { padding:6px; gap:4px; font-size:12px } header span { padding-left:6px } button { height:44px; padding:0 5px; font-size:12px; gap:4px } }
@media(max-width:355px) { header span { display:none } }
</style>
