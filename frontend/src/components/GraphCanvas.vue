<script setup lang="ts">
import { computed, ref, useId, watch } from "vue";
import { useElementSize } from "@vueuse/core";
import { useAppStore } from "@/stores/app";
import { buildTree, cardHeight, cardWidth, styles, type GraphSnapshot, type Kind, type Wire, type Branch } from "@/utils/organizationGraph";
import AppIcon from "./ui/AppIcon.vue";
import { focusChartItem } from "@/utils/chartNavigation";

export interface Camera { scale: number; x: number; y: number }
const props = defineProps<{
  snapshot: GraphSnapshot; root: string; kinds: Kind[]; horizontal: boolean;
  depth: number; reset: number; selected?: string; chosen?: string; camera?: Camera;
}>();
const emit = defineEmits<{
  select: [id: string]; inspect: [wire: Wire]; overlap: [wires: Wire[]]; camera: [camera: Camera]; focus: [id: string];
}>();
const app = useAppStore();
const uid = useId();
const stage = ref<HTMLElement>();
const { width, height } = useElementSize(stage);
const overrides = ref(new Map<string, boolean>());
const tree = computed(() => buildTree(props.snapshot, props.root, props.kinds, props.horizontal, props.depth, overrides.value));
const focusedWire = ref("");
const hovering = ref<Wire[]>([]);
const currentWire = computed(()=>tree.value.wires.find(w=>w.key===focusedWire.value));
const preview = computed(()=>hovering.value[0] ?? currentWire.value);
const highlighted = computed(()=>hovering.value.length>1 ? undefined :
  preview.value ?? tree.value.wires.find(w=>w.key===props.chosen));
watch(tree,()=>{ hovering.value=[]; focusedWire.value=""; });
const z = ref(1), x = ref(0), y = ref(0);
const transform = computed(() => 'translate('+x.value+'px,'+y.value+'px) scale('+z.value+')');
const viewport = computed(() => ({
  x: -x.value/z.value, y: -y.value/z.value, width: width.value/z.value, height: height.value/z.value,
}));
const mapVisible = computed(() => tree.value.width*z.value > width.value+2 || tree.value.height*z.value > height.value+2);
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(v,b));
const minZoom = computed(() => Math.min(.2, width.value/tree.value.width, height.value/tree.value.height));
function center(cx: number, cy: number) {
  x.value = width.value/2 - cx*z.value;
  y.value = height.value/2 - cy*z.value;
}
function fit(readable = false) {
  const t = tree.value;
  if (!width.value || !height.value) return;
  const fitScale = Math.min(width.value/t.width, (height.value-24)/t.height, 1.15);
  const readableScale = Math.min(1, width.value/t.width);
  z.value = readable && fitScale < .7 ? (readableScale >= .69 ? readableScale : .85) : fitScale;
  center(t.width/2, t.height/2);
  if (z.value > fitScale) {
    if (width.value < t.width*z.value) x.value = width.value/2-t.root.x*z.value;
    if (height.value < t.height*z.value && !props.horizontal) {
      y.value = t.root.y < t.height/2 ? 0 : height.value-t.height*z.value;
    }
  } else {
    y.value -= 12;
  }
}
function publish() {
  emit("camera", { scale: z.value, x:(width.value/2-x.value)/z.value/tree.value.width,
    y:(height.value/2-y.value)/z.value/tree.value.height });
}
watch(() => props.camera, c => {
  if (!c) return;
  z.value = c.scale;
  center(c.x*tree.value.width,c.y*tree.value.height);
});
watch([() => props.root, () => props.reset], () => { overrides.value.clear(); }, { flush:"sync" });
watch([() => props.root, () => props.snapshot, () => props.horizontal, () => props.kinds.join(),
  () => props.reset], () => fit(true), { flush:"post" });
watch([width,height], ([w,h],[prevW,prevH]) => {
  if (!prevW || !prevH || (w < 500) !== (prevW < 500)) return fit(true);
  const target = tree.value.nodes.find(n => n.org.id === props.selected);
  if (target && w < prevW) center(target.x,target.y);
  else { x.value += (w-prevW)/2; y.value += (h-prevH)/2; }
}, { flush:"post" });
function toggle(id: string, branch: Branch) {
  const before = tree.value.nodes.find(n => n.org.id === id)!;
  overrides.value.set(branch.key,!branch.open);
  const after = tree.value.nodes.find(n => n.org.id === id)!;
  x.value += (before.x-after.x)*z.value;
  y.value += (before.y-after.y)*z.value;
}
function zoom(factor: number, px = width.value/2, py = height.value/2) {
  const next = clamp(z.value*factor, minZoom.value, 4);
  x.value = px-(px-x.value)*next/z.value;
  y.value = py-(py-y.value)*next/z.value;
  z.value = next;
  publish();
}
function wheel(e: WheelEvent) {
  const rect = stage.value!.getBoundingClientRect();
  zoom(Math.exp(-clamp(e.deltaY*(e.deltaMode ? 16 : 1)*.0017,-.6,.6)),e.clientX-rect.left,e.clientY-rect.top);
}
const pointers = new Map<number, [number,number]>();
let moved = false;
function start(e: PointerEvent) {
  if (e.button !== 0) return;
  if (!pointers.size) moved = false;
  pointers.set(e.pointerId,[e.clientX,e.clientY]);
  if (!(e.target as Element).closest("button,.hit")) stage.value!.setPointerCapture(e.pointerId);
}
function measure() {
  const [a,b=a] = [...pointers.values()];
  return [(a[0]+b[0])/2, (a[1]+b[1])/2, Math.hypot(b[0]-a[0],b[1]-a[1])];
}
function move(e: PointerEvent) {
  const p = pointers.get(e.pointerId);
  if (!p || (!moved && pointers.size === 1 && Math.hypot(e.clientX-p[0],e.clientY-p[1]) < 4)) return;
  moved = true;
  stage.value!.setPointerCapture(e.pointerId);
  const [ox,oy,dist] = measure();
  pointers.set(e.pointerId,[e.clientX,e.clientY]);
  const [nx,ny,next] = measure();
  x.value += nx-ox; y.value += ny-oy;
  if (dist && next) {
    const box = stage.value!.getBoundingClientRect();
    zoom(next/dist,nx-box.left,ny-box.top);
  } else publish();
}
function jump(e: PointerEvent) {
  const svg = e.currentTarget as SVGSVGElement;
  const p = new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM()!.inverse());
  center(clamp(p.x,0,tree.value.width),clamp(p.y,0,tree.value.height));
  publish();
}
function pan(e: KeyboardEvent) {
  if (e.altKey || e.metaKey || e.ctrlKey) return;
  if (["+", "=", "-", "0"].includes(e.key)) {
    e.preventDefault();
    if (e.key==="0") { fit(); publish(); }
    else zoom(e.key==="-" ? 1/1.2 : 1.2);
    return;
  }
  const delta:Record<string,number[]> = { ArrowLeft:[55,0], ArrowRight:[-55,0], ArrowUp:[0,55], ArrowDown:[0,-55] };
  if (delta[e.key]) {
    e.preventDefault();
    x.value += delta[e.key][0]; y.value += delta[e.key][1]; publish();
  }
}
function reveal(e: FocusEvent, cx: number, cy: number) {
  if ((e.target as Element).matches(":focus-visible")) center(cx,cy);
}
function description(w: Wire) {
  return w.from.name+" → "+w.to.name+" · "+app.vocabulary?.relation_types[w.edge.kind]+
    (w.edge.kind === "navigation" ? "" : " · "+w.edge.scope);
}
// Several relations can share a trunk. Offer all matches instead of picking
// whichever stroke the browser happened to paint last.
function hitsAt(event: MouseEvent, wire: Wire) {
  const hits = document.elementsFromPoint(event.clientX,event.clientY)
    .filter(el => el.hasAttribute("data-index") && stage.value?.contains(el))
    .map(el => tree.value.wires[Number(el.getAttribute("data-index"))]);
  return hits.length ? hits : [wire];
}
function pick(event: MouseEvent, wire: Wire) {
  const hits = hitsAt(event,wire);
  hovering.value=[];
  if (hits.length > 1) emit("overlap",hits);
  else emit("inspect",wire);
}
function revealWire(e: FocusEvent, wire: Wire) {
  if (!(e.target as Element).matches(":focus-visible")) return;
  hovering.value=[];
  focusedWire.value=wire.key;
  const nodes=tree.value.nodes.filter(n=>n.org.id===wire.from.id || n.org.id===wire.to.id);
  const a=nodes[0], b=nodes[1] ?? a;
  if (!a) return;
  const {x:left,y:top,width:w,height:h}=viewport.value;
  if (nodes.some(n=>n.x<left+cardWidth/2 || n.x>left+w-cardWidth/2 || n.y<top+cardHeight || n.y>top+h-cardHeight)) {
    const scale = Math.min(z.value,width.value/(Math.abs(a.x-b.x)+cardWidth+36),
      Math.max(1,height.value-120)/(Math.abs(a.y-b.y)+cardHeight+36));
    z.value = Math.max(minZoom.value,scale);
    center((a.x+b.x)/2,(a.y+b.y)/2);
    publish();
  }
}
</script>

<template>
  <div class="frame chart-surface">
    <div ref="stage" class="stage" tabindex="0" role="group" aria-label="机构树，方向键平移，加减键缩放，0 适应画布。Tab 进入连线，方向键切换，回车查看依据"
      @wheel.prevent="wheel" @pointerdown="start" @pointermove="move"
      @pointerup="pointers.delete($event.pointerId)" @pointercancel="pointers.delete($event.pointerId)"
      @click.capture="moved && $event.detail && $event.stopPropagation()" @keydown="pan">
      <div class="world" :style="{ transform, width: tree.width+'px', height: tree.height+'px' }">
        <svg class="wires" :width="tree.width" :height="tree.height">
          <defs>
            <marker v-for="(s,key) in styles" :id="uid+key" :key="key" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
              <path d="M0 0 L6 3 L0 6Z" :fill="s.color"/>
            </marker>
          </defs>
          <g v-for="(w,i) in tree.wires" :key="w.key" class="wire" :class="{ chosen:w.key === highlighted?.key }" :data-edge="w.edge.kind"
            role="button" :tabindex="(currentWire ? currentWire.key===w.key : i===0) ? 0 : -1"
            :aria-label="description(w)" :aria-pressed="w.key===chosen"
            @focus="revealWire($event,w)" @blur="focusedWire=''"
            @keydown="focusChartItem($event,stage!,'.wire')"
            @keydown.enter.stop.prevent="emit('inspect',w)" @keydown.space.stop.prevent="emit('inspect',w)"
            @pointermove="$event.pointerType==='mouse' && !pointers.size && (hovering=hitsAt($event,w))"
            @pointerleave="hovering=[]" @click="pick($event,w)">
            <path class="hit" :d="w.path" :data-index="i" stroke="transparent" stroke-width="12" />
            <path class="line" :d="w.path" :stroke="styles[w.edge.kind].color" :stroke-dasharray="styles[w.edge.kind].dash"
              :marker-end="'url(#'+uid+w.edge.kind+')'" />
          </g>
        </svg>
        <div v-for="node in tree.nodes" :key="node.org.id" class="card" :class="{ horizontal, root:node.level===0 }"
          :style="{ left:node.x+'px',top:node.y+'px',width:cardWidth+'px',height:cardHeight+'px' }">
          <button class="node" :data-id="node.org.id" :aria-pressed="selected === node.org.id"
            :class="{endpoint:highlighted && [highlighted.from.id,highlighted.to.id].includes(node.org.id)}"
            :title="node.org.name+' · '+node.org.id" @click="emit('select', node.org.id)"
            @focus="reveal($event,node.x,node.y)" @dblclick="emit('focus',node.org.id)">
            <span>{{ node.org.short_name || node.org.name }}</span>
            <small v-if="node.org.directory_only">目录分组</small>
            <small v-else-if="node.org.team === 'military'">军事机关</small>
            <small v-else-if="node.org.status && node.org.status !== 'active'">{{ app.vocabulary?.organization_status[node.org.status] }}</small>
          </button>
          <button v-for="b in node.branches" :key="b.key" class="fold" :class="b.direction"
            :aria-expanded="b.open" :aria-label="(b.open?'收起':'展开')+node.org.name+(b.direction==='incoming'?'上游':'下游')"
            :title="(b.open?'收起':'展开')+' · '+b.count+' 条关系'" @click="toggle(node.org.id,b)">
            {{ b.open ? '−' : '+' }}<span v-if="!b.open">{{ b.count }}</span>
          </button>
        </div>
      </div>
    </div>
    <div class="tools">
      <button aria-label="缩小" @click="zoom(1/1.2)"><AppIcon name="minus" :size="13"/></button>
      <output class="tabular-nums">{{ Math.round(z*100) }}%</output>
      <button aria-label="放大" @click="zoom(1.2)"><AppIcon name="plus" :size="13"/></button>
      <button @click="fit(); publish()">适应画布</button>
      <button aria-label="定位起点" title="定位起点" @click="z=1;center(tree.root.x,tree.root.y);publish()"><AppIcon name="map-pin" :size="14"/></button>
    </div>
    <div v-if="preview" class="wire-preview chart-preview">
      <template v-if="hovering.length>1">此处重合 {{ hovering.length }} 条关系，点击选择</template>
      <template v-else>
        <b :style="{color:styles[preview.edge.kind].color}">{{ app.vocabulary?.relation_types[preview.edge.kind] }}</b>
        {{ preview.from.name }} → {{ preview.to.name }}
        <span v-if="currentWire && !hovering.length" class="chart-hint">方向键切换 · 回车查看</span>
      </template>
    </div>
    <span v-else class="stats">{{ tree.nodes.length }} 节点 · {{ tree.wires.length }} 连线</span>
    <svg v-if="mapVisible" class="mini" aria-label="图谱小地图" :viewBox="'0 0 '+tree.width+' '+tree.height" @pointerdown="jump"
      @pointermove="$event.buttons===1 && jump($event)">
      <rect v-for="n in tree.nodes" :key="n.org.id" :x="n.x-cardWidth/2" :y="n.y-cardHeight/2"
        :width="cardWidth" :height="cardHeight" :fill="n.org.id===selected?'#dfb56e':'#657784'" />
      <rect v-bind="viewport" fill="#66c9b630" stroke="#66c9b6" stroke-width="1.5" vector-effect="non-scaling-stroke"/>
    </svg>
  </div>
</template>

<style scoped>
.frame { position:relative; flex:1; min-height:0; min-width:0; overflow:hidden; background:radial-gradient(#8cb9c31a 1px,transparent 1px) 0 0/18px 18px,#091017; }
.stage { position:absolute; inset:0; overflow:clip; touch-action:none; user-select:none; cursor:grab; }
.stage:active { cursor:grabbing }
.world,.wires { position:absolute; inset:0; transform-origin:0 0; overflow:visible }
.wires { fill:none }
.hit { cursor:pointer; pointer-events:stroke }
.line { stroke-width:1.7; pointer-events:none; opacity:.83; }
.wire:hover .line,.chosen .line { stroke-width:3; opacity:1 }
.stage .wire:focus-visible { outline:none }
.wire:focus-visible .line { stroke-width:4; filter:drop-shadow(0 0 4px var(--chart-accent)) }
.wire-preview { position:absolute; top:8px; left:10px; max-width:calc(100% - 20px); padding:6px 12px; pointer-events:none; font-size:13px }
.wire-preview b { margin-right:6px }
.wire-preview .chart-hint { display:block }
.card { position:absolute; transform:translate(-50%,-50%); }
.node { @apply flex h-full w-full flex-col items-center justify-center rounded-lg border border-white/20 bg-ink-800 px-2 text-[13px] leading-[17px] text-paper; }
.node span { display:-webkit-box; overflow:hidden; -webkit-line-clamp:2; -webkit-box-orient:vertical }
.node small { @apply text-[10px] leading-3 text-gold }
.root .node { border-color:#dfb56ea6; background:#232326; color:#f7d8a1; }
.node:hover,.node[aria-pressed=true],.node.endpoint { background:var(--chart-highlight); border-color:var(--chart-accent); color:#a8f3de; box-shadow:0 0 0 4px #66c9b618 }
.fold { position:absolute; display:flex; gap:3px; align-items:center; justify-content:center; left:50%; transform:translate(-50%,-50%); min-width:22px; height:22px; padding:0 4px; font-size:15px; background:#101b26; border:1px solid #768394; border-radius:20px; color:#e8e0cd }
.fold span { font-size:10px }
.fold:hover,.tools button:hover { color:#66c9b6; border-color:#66c9b6 }
.incoming { top:0 }
.outgoing { top:100% }
.horizontal .fold { top:50% }
.horizontal .incoming { left:0 }
.horizontal .outgoing { left:100% }
.tools,.mini,.stats { position:absolute; background:#101923f7; border:1px solid var(--chart-line); border-radius:8px; color:#ced6dc; font-size:var(--chart-note) }
.tools { display:flex; align-items:center; bottom:10px; left:10px }
.tools output { min-width:37px; text-align:center }
.tools button { height:31px; padding:0 9px; }
.tools button:nth-last-child(-n+2) { border-left:1px solid #ffffff18 }
.stats { top:8px; left:10px; padding:4px 7px; pointer-events:none; color:#a4b4c3 }
.mini { width:min(19%,140px); height:min(22%,88px); bottom:10px; right:10px; padding:4px; cursor:crosshair; touch-action:none }
</style>
