<script setup lang="ts">
import { usePanelDialog } from "@/composables/usePanelDialog";
import { computed, defineAsyncComponent, ref, shallowRef, watch } from "vue";
import { getOrganizationGraph } from "@/api/client";
import { useAppStore, useOfficerStore } from "@/stores/app";
import { useCentralStore } from "@/stores/central";
import { useTimelineStore } from "@/stores/timeline";
import { authorities, defaultLayers, neighborhood, searchNodes, styles,
  type GraphSnapshot, type Kind, type Link, type Wire } from "@/utils/organizationGraph";
import GraphCanvas, { type Camera } from "./GraphCanvas.vue";
import OrganizationCitation from "./OrganizationCitation.vue";
import AppIcon from "./ui/AppIcon.vue";

const OrganizationHistory = defineAsyncComponent(() => import("./OrganizationHistory.vue"));
const props = defineProps<{ root?: string; team?: string }>();
const app = useAppStore();
const timeline = useTimelineStore();
const officer = useOfficerStore();
const central = useCentralStore();
const dialog = usePanelDialog();
const snapshot = shallowRef<GraphSnapshot>();
const vocab = computed(() => app.vocabulary);
const day = computed(() => timeline.currentDate);
const trail = ref<string[]>([]);
const root = computed(() => trail.value.at(-1) ?? "");
const current = computed(() => snapshot.value && neighborhood(snapshot.value, root.value));
const counts = computed(() => {
  const c:Record<string,number> = {};
  for (const link of current.value?.links ?? []) c[link.edge.kind] = (c[link.edge.kind] ?? 0)+1;
  return c;
});
const systems = computed(() => Object.entries(snapshot.value?.entry_points ?? {}));
const modes = { overview:"纵向总览", focus:"双向追踪", compare:"双树对照" };
type Mode = keyof typeof modes;
const mode = ref<Mode>(props.root ? "focus" : "overview");
const depth = ref(1);
const reset = ref(0);
const full = ref(false);
const query = ref("");
const error = ref("");
const retry = ref(0);
const results = computed(() => searchNodes(snapshot.value?.nodes ?? [],query.value));
const events = computed(() => timeline.events.filter(e => snapshot.value &&
  e.date >= snapshot.value.scope.coverage_start && e.date <= snapshot.value.scope.coverage_end));
const kinds = Object.keys(styles) as Kind[];
const layers = ref<Kind[]>([]);
const autoLayers = ref(true);
const all = computed(() => layers.value.length === authorities.length);
const directory = computed(() => layers.value.includes("navigation"));
const pair = ref<Kind[]>([]);
const synced = ref(true);
const camera = shallowRef<Camera>();
const panels = computed(() => mode.value === "compare" ? pair.value.map(k => [k]) : [layers.value]);
const detail = ref<"node"|"edge"|"history"|"overlap"|null>(null);
const overlaps = shallowRef<Wire[]>([]);
const selected = ref("");
const chosen = ref("");
const info = computed(() => snapshot.value && selected.value ? neighborhood(snapshot.value,selected.value) : undefined);
const node = computed(() => info.value?.focus);
const edge = computed(() => info.value?.links.find(l => l.key === chosen.value)?.edge);
const source = computed(() => {
  const e = edge.value;
  if (e && e.kind !== "navigation") return snapshot.value?.sources.find(s => s.id === e.source_id);
});
const endpoints = computed(() => {
  const e = edge.value;
  return e ? [e.from_org,e.to_org].map(id => snapshot.value!.nodes.find(n => n.id === id)!) : [];
});
function setDepth(value: number) {
  depth.value = value;
  reset.value++;
  camera.value = undefined;
}
function closeDetail() {
  chosen.value = "";
  selected.value = "";
  detail.value = null;
}
function configure() {
  closeDetail();
  autoLayers.value = true;
  layers.value = defaultLayers(snapshot.value!,root.value);
  const available = kinds.filter(k => counts.value[k]);
  pair.value = [...available,...kinds.filter(k => !counts.value[k])].slice(0,2);
  setDepth(1);
}
function visit(id: string, next: Mode = "focus") {
  if (id !== root.value) trail.value.push(id);
  mode.value = next;
  query.value = "";
  configure();
}
function back() {
  trail.value.pop();
  mode.value = systems.value.some(([,id]) => id === root.value) ? "overview" : "focus";
  configure();
}
function changeMode(next: Mode) {
  if (mode.value === next) return;
  if (next === "focus" && selected.value && selected.value !== root.value) return visit(selected.value);
  mode.value = next;
  setDepth(depth.value);
}
function filter(k: Kind | "all") {
  autoLayers.value = false;
  if (k === "all") layers.value = [...authorities];
  else if (k === "navigation" || directory.value || all.value) layers.value = [k];
  else if (!layers.value.includes(k)) layers.value.push(k);
  else layers.value = layers.value.length === 1 ? [...authorities] : layers.value.filter(v => v !== k);
  closeDetail();
  camera.value = undefined;
}
function select(id: string) {
  selected.value = id;
  chosen.value = "";
  detail.value = "node";
}
function pickNode(id: string) {
  if (mode.value === "focus" && id !== root.value) visit(id);
  select(id);
}
function inspect(link: Wire | Link) {
  if ("from" in link) selected.value = link.from.id;
  chosen.value = link.key;
  detail.value = "edge";
}
function chooseRelation(wires: Wire[]) {
  overlaps.value = wires;
  selected.value = wires[0].from.id;
  chosen.value = "";
  detail.value = "overlap";
}
function nodeNature(item: { id: string; team?: string | null; directory_only?: boolean }): string {
  if (item.directory_only) return "目录分组";
  if (item.id === "other:military" || item.team === "military") return "军事机关";
  if (item.id.startsWith("province:") && item.id.endsWith(":party")) return "地方党委";
  if (item.id.startsWith("province:")) return "地方机构";
  return "";
}
function profile(id: number) {
  void officer.openOfficer(id,day.value);
}
async function openCentralNode() {
  const current = node.value;
  if (!current?.team) return;
  await central.openTeam(current.team, day.value);
  const inst = central.org?.institutions.find(item => item.id === current.id);
  if (inst) await central.selectInstitution(inst, day.value);
  dialog.value?.close();
}
function changeDay(event: Event) {
  const input = event.target as HTMLInputElement;
  if (input.value && input.checkValidity()) timeline.setDate(input.value);
  else input.value = day.value;
}
watch([day, retry], ([date], _, cleanup) => {
  const controller = new AbortController();
  error.value = "";
  snapshot.value = undefined;
  const timer = setTimeout(async () => {
    try {
      const next = await getOrganizationGraph(date,controller.signal);
      if (controller.signal.aborted) return;
      snapshot.value = next;
      camera.value = undefined;
      if (!root.value) {
        const requested = props.root && next.nodes.some(n=>n.id===props.root) ? props.root : undefined;
        const team = props.team && Object.hasOwn(next.entry_points,props.team) ? props.team : "party";
        trail.value = [requested || next.entry_points[team]];
        if (props.root && !requested) mode.value="overview";
        configure();
      } else {
        if (autoLayers.value) layers.value = defaultLayers(next,root.value);
        if (!node.value || detail.value === "overlap" || (detail.value === "edge" && !edge.value)) closeDetail();
      }
    } catch (e) {
      if (!controller.signal.aborted) error.value = (e as Error).message;
    }
  },100);
  cleanup(() => { clearTimeout(timer); controller.abort(); });
}, { immediate:true });
</script>

<template>
  <Teleport to="body">
    <dialog ref="dialog" class="graph" :class="{full}" aria-labelledby="graph-title" @keydown.stop @close="app.graphRequest=null"
      @keydown.esc.prevent="detail ? closeDetail() : dialog?.close()"
      @cancel="detail && ($event.preventDefault(),closeDetail())">
      <header>
        <h2 id="graph-title" class="font-display text-lg text-paper">机构关系图谱</h2>
        <div class="lookup relative min-w-0 flex-1" @focusout="!($event.currentTarget as HTMLElement).contains($event.relatedTarget as Node) && (query='')">
          <input v-model="query" class="control w-full" type="search" placeholder="搜索机构名称、别名或 ID" aria-label="查找机构"
            @keydown.enter.prevent="results[0] && visit(results[0].id)" />
          <div v-if="query.trim()" class="results absolute z-30 mt-1 max-h-60 w-full overflow-y-auto rounded-lg border border-white/10 bg-ink-900 shadow-xl">
            <button v-for="n in results" :key="n.id" class="block w-full break-words px-3 py-2 text-left hover:bg-jade/10" @click="visit(n.id)">
              {{ n.name }}<span class="block break-all text-[10px] text-paper-faint">{{ n.id }}</span>
            </button>
            <p v-if="!results.length" class="p-3">未找到机构</p>
          </div>
        </div>
        <input type="date" class="control date" aria-label="观察日" :min="vocab?.temporal_scope.organization_coverage_start ?? vocab?.temporal_scope.coverage_start"
          :max="vocab?.temporal_scope.coverage_end" :value="day" @change="changeDay" />
        <select v-if="events.length" class="control events" aria-label="会议闭幕日" :value="events.some(e=>e.date===day)?day:''" @change="changeDay">
          <option disabled value="">会议节点</option>
          <option v-for="e in events" :key="e.date" :value="e.date">{{ e.label }} · {{ e.date }}</option>
        </select>
        <button class="control expand" :aria-label="full?'退出全屏':'全屏'" :title="full?'退出全屏':'全屏'" @click="full=!full">
          <AppIcon :name="full?'float':'maximize'" :size="14"/>
        </button>
        <button class="control close" aria-label="关闭机构关系图谱" @click="dialog?.close()"><AppIcon name="close"/></button>
      </header>
      <p v-if="error" role="alert" class="m-auto">{{ error }} <button class="control" @click="retry++">重试</button></p>
      <p v-else-if="!snapshot" role="status" class="m-auto">正在读取观察日关系…</p>
      <template v-else>
        <nav class="toolbar">
          <div class="systems" aria-label="中央系统">
            <button v-for="[team,id] in systems" :key="id" :data-team="team" :aria-pressed="id===root"
              @click="visit(id,'overview')">{{ vocab?.group_labels[team] }}</button>
          </div>
          <div class="modes" aria-label="布局">
            <button v-for="(label,key) in modes" :key="key" :data-mode="key" :aria-pressed="mode===key" @click="changeMode(key)">{{ label }}</button>
          </div>
          <div class="row depth">
            <button class="control" aria-label="展开一级" @click="setDepth(Math.min(depth+1,snapshot.nodes.length))">＋一级</button>
            <select class="control" aria-label="展开深度" :value="depth" @change="setDepth(Number(($event.target as HTMLSelectElement).value))">
              <option value="0">收起全部</option>
              <option v-for="n in Math.max(4,depth===snapshot.nodes.length?0:depth)" :key="n" :value="n">展开 {{ n }} 级</option>
              <option :value="snapshot.nodes.length">展开全部</option>
            </select>
            <button class="control" title="收起全部" aria-label="收起全部" @click="setDepth(0)"><AppIcon name="minus" :size="13"/></button>
          </div>
        </nav>
        <div v-if="mode!=='compare'" class="toolbar filters" aria-label="关系筛选">
          <button class="control" data-filter="all" :aria-pressed="all" @click="filter('all')">全部权责</button>
          <button v-for="k in kinds" :key="k" class="control" :data-filter="k" :aria-pressed="!all && layers.includes(k)" @click="filter(k)">
            <svg width="17" height="6" aria-hidden="true"><path d="M0 3H17" :stroke="styles[k].color" :stroke-dasharray="styles[k].dash" stroke-width="2"/></svg>
            {{ vocab?.relation_types[k] }} <span class="tabular-nums opacity-70">{{ counts[k] ?? 0 }}</span>
          </button>
          <span class="hint">可多选 · 数字为起点直接关系</span>
        </div>
        <div v-else class="toolbar">
          <label class="row"><input v-model="synced" type="checkbox" /> 同步缩放和平移</label>
          <span class="hint">两棵树分别展开，选中同一机构时联动高亮</span>
        </div>
        <div class="context">
          <button v-if="trail.length>1" class="text-jade" @click="back">← 返回</button>
          <button v-if="trail.length>2" class="text-jade" @click="trail.splice(1,trail.length-2);back()">回到起点</button>
          <button v-if="current?.focus" class="truncate font-medium text-paper" @click="select(root)">{{ current.focus.name }} ↗</button>
          <span v-if="mode!=='compare' && directory" class="text-gold">
            {{ current?.links.some(l=>l.edge.kind!=='navigation') ? '' : '当日暂无直接权责记录。' }}目录仅表示归类
          </span>
          <span v-else-if="mode!=='compare' && !layers.some(k=>counts[k])" class="text-gold">当日未收录所选关系</span>
          <button v-else-if="mode==='overview' && counts.navigation" class="text-jade" @click="filter('navigation')">查看机构目录 →</button>
          <span class="hint">{{ mode==='focus' ? '点击机构切换中心' : '点击机构看详情' }} · 指向连线预览，点击查依据 · 滚轮缩放 · 拖动画布</span>
        </div>
        <div v-if="current?.focus" class="workspace chart-surface">
          <div class="panes">
            <section v-for="(ks,i) in panels" :key="i" class="lane">
              <div v-if="mode==='compare'" class="lane-head">
                <select v-model="pair[i]" class="control" :aria-label="'第'+(i+1)+'棵树关系类型'" @change="camera=undefined;closeDetail()">
                  <option v-for="k in kinds" :key="k" :value="k" :disabled="k===pair[1-i]">{{ vocab?.relation_types[k] }}</option>
                </select>
                <span v-if="!counts[ks[0]]">当日暂无该关系</span>
                <span v-else-if="ks[0]==='navigation'" class="text-gold">仅表示目录归类</span>
                <span v-else :style="{color:styles[ks[0]].color}">{{ counts[ks[0]] }} 条直接关系</span>
              </div>
              <GraphCanvas :snapshot="snapshot" :root="root" :kinds="ks" :horizontal="mode==='focus'"
                :depth="depth" :reset="reset" :selected="selected" :chosen="chosen" :camera="mode==='compare' && synced ? camera : undefined"
                @select="pickNode" @inspect="inspect" @overlap="chooseRelation" @focus="visit($event)" @camera="mode==='compare' && synced && (camera=$event)"/>
            </section>
          </div>
          <aside v-if="detail && node" class="details" aria-label="图谱详情">
            <div class="row detail-head">
              <button v-if="detail!=='node'" class="text-jade" @click="select(selected)">← 机构详情</button>
              <span v-else>机构详情</span>
              <button class="control ml-auto" aria-label="关闭图谱详情" @click="closeDetail"><AppIcon name="close" :size="13"/></button>
            </div>
            <div :key="selected+detail+chosen" class="detail-body">
              <template v-if="detail==='overlap'">
                <h3 class="text-sm text-paper">这段连线包含 {{ overlaps.length }} 条关系</h3>
                <button v-for="w in overlaps" :key="w.key" class="item" @click="inspect(w)">
                  <span :style="{color:styles[w.edge.kind].color}">{{ vocab?.relation_types[w.edge.kind] }}</span>
                  {{ w.from.name }} → {{ w.to.name }}
                  <small v-if="w.edge.kind!=='navigation'" class="block">{{ w.edge.scope }}</small>
                </button>
              </template>
              <template v-else-if="detail==='edge' && edge">
                <div class="row mb-2">
                  <strong :style="{color:styles[edge.kind].color}">{{ vocab?.relation_types[edge.kind] }}</strong>
                  <span v-if="edge.kind!=='navigation'">{{ vocab?.evidence_status[edge.verified?'verified':'provisional'] }}</span>
                </div>
                <div class="mb-3 text-sm text-paper">
                  <template v-for="(n,i) in endpoints" :key="n.id">
                    <span v-if="i"> → </span><button class="text-left hover:text-jade" @click="select(n.id)">{{ n.name }} ↗</button>
                  </template>
                </div>
                <p v-if="edge.kind==='navigation'">目录观察区间 {{ edge.start_date }} — {{ edge.end_date ?? snapshot.scope.coverage_end }}，不据此推定行政隶属。</p>
                <template v-else>
                  <p>{{ edge.scope }}</p>
                  <p class="my-2 tabular-nums">{{ edge.start_date }} — {{ edge.end_date ?? '至今' }}</p>
                  <p v-if="edge.start_basis" class="mb-3">起点依据 · {{ vocab?.relation_start_basis[edge.start_basis] ?? edge.start_basis }}</p>
                  <OrganizationCitation v-if="source" :source="source" :day="day" :locator="edge.locator"/>
                  <p v-else class="text-gold">缺少可查阅的依据</p>
                </template>
              </template>
              <OrganizationHistory v-else-if="detail==='history'" :organization-id="selected" :graph-version="snapshot.dataset_version" @profile="profile"/>
              <template v-else>
                <h3 class="font-display text-base text-paper">{{ node.name }}</h3>
                <div class="break-all text-[11px]">{{ node.id }}</div>
                <p v-if="node.directory_only">目录分组</p>
                <p v-else>{{ node.status && vocab?.organization_status[node.status] }} {{ node.verification_status && vocab?.verification_status[node.verification_status] }}</p>
                <p v-if="nodeNature(node)" class="text-gold">{{ nodeNature(node) }}</p>
                <div class="row my-3 flex-wrap">
                  <button class="control" @click="visit(node.id)">双向追踪</button>
                  <button v-if="!node.directory_only" class="control" @click="detail='history'">岗位与沿革</button>
                  <button v-if="node.team" class="control" @click="openCentralNode">打开中央机构页面 ↗</button>
                </div>
                <template v-if="!node.directory_only">
                  <h4>当日在任 · {{ node.assignments.length }}</h4>
                  <button v-for="a in node.assignments" :key="a.tenure_id" class="item profile" @click="profile(a.officer_id)">
                    <span class="text-jade">{{ a.officer_name }} ↗</span> {{ a.title }}
                    <span v-if="a.is_acting"> · 代理</span><span v-if="a.is_concurrent"> · 兼任</span>
                    <span v-if="!a.verified" class="text-gold"> · {{ vocab?.evidence_status.provisional }}</span>
                  </button>
                  <p v-if="!node.assignments.length" :class="node.status==='active' ? 'text-gold' : ''">
                    {{ node.status === 'active' ? '空缺（当前无人担任）' : '该时点暂无在任记录。' }}
                  </p>
                </template>
                <h4>全部直接关系与目录 · {{ info?.links.length }}</h4>
                <button v-for="l in info?.links" :key="l.key" class="item" @click="inspect(l)">
                  <span :style="{color:styles[l.edge.kind].color}">{{ vocab?.relation_types[l.edge.kind] }} {{ l.direction==='incoming'?'←':'→' }}</span>
                  {{ l.neighbor.name }}
                  <small v-if="nodeNature(l.neighbor)" class="ml-1 text-[10px] text-paper-faint">· {{ nodeNature(l.neighbor) }}</small>
                </button>
              </template>
            </div>
          </aside>
        </div>
        <p v-else class="m-auto">该版本未收录此机构，请切换系统或搜索其他机构。</p>
      </template>
    </dialog>
  </Teleport>
</template>

<style scoped>
.graph { @apply m-auto max-h-none max-w-none overflow-hidden rounded-xl border border-white/10 bg-ink-950 text-xs text-paper-dim shadow-2xl backdrop:bg-black/70;
  width:min(1520px,96vw); height:94dvh; color-scheme:dark; }
.graph[open] { display:flex; flex-direction:column }
.graph.full { width:100vw; height:100dvh; border-radius:0 }
header,.row,.modes,.systems,.toolbar,.context,.control,.lane-head { display:flex; align-items:center; gap:7px }
header,.toolbar,.context,.lane-head { flex-wrap:wrap; flex-shrink:0; padding:10px 15px; border-bottom:1px solid #ffffff10 }
header { gap:12px; padding-block:13px }
.lookup { max-width:470px; margin-right:auto }
.control,.systems button,.modes button { @apply rounded-md border border-white/10 bg-ink-900 px-2.5 py-2 text-xs text-paper-dim }
.systems button { color:#e5d9bc; font-size:13px; padding:8px 14px }
.modes { gap:2px; padding:3px; background:#131a22; border-radius:8px }
.modes button { border:0; background:transparent; padding:6px 12px }
button.control:hover,button[aria-pressed=true],.systems button:hover,.modes button:hover { @apply border-jade/60 bg-jade/20 text-[#89d6c4] }
.systems button[aria-pressed=true] { @apply border-gold/50 bg-gold/20 text-[#eac687] }
.toolbar { gap:8px }
.depth { margin-left:auto; gap:4px }
.filters .control { padding:6px 8px; gap:6px; font-size:var(--chart-note) }
.hint { color:var(--chart-muted); font-size:var(--chart-note); margin-left:auto }
.context { padding-block:8px; gap:12px; background:#0e1720 }
.workspace,.panes,.lane,.details { display:flex; min-width:0; min-height:0; flex:1 }
.lane,.details { flex-direction:column }
.lane+.lane { border-left:1px solid #ffffff24 }
.lane-head { padding:6px 10px; background:#111b24; font-size:var(--chart-note) }
.lane-head select { padding:5px }
.details { flex:none; width:min(36%,390px); border-left:1px solid #ffffff18; background:#0d131a }
.detail-head { padding:7px 12px; border-bottom:1px solid #ffffff10 }
.detail-body { flex:1; min-height:0; overflow:auto; overscroll-behavior:contain; padding:14px; line-height:1.75 }
.detail-body h4 { margin:14px 0 6px; color:#e8e0cd }
.item { display:block; width:100%; padding:7px 0; text-align:left; border-bottom:1px solid #ffffff10 }
.item:hover { color:#f3e7ce }
.events { max-width:220px }
@media(max-width:1050px) {
  .hint { display:none }
  .systems button,.modes button,.depth .control { font-size:12px; padding:7px }
  .toolbar { gap:6px }
  .events { max-width:95px }
}
@media(max-width:800px) {
  .graph { width:100vw; height:100dvh; border-radius:0; overflow-y:auto }
  header,.toolbar,.context { padding:7px 9px; gap:6px }
  header h2 { font-size:15px; margin-right:auto }
  .lookup { order:5; flex-basis:60%; max-width:none }
  .events { order:6; max-width:32% }
  .expand { display:none }
  .control,.modes button,.systems button,.depth .control { padding:6px; font-size:11px }
  .systems { width:100%; gap:4px }
  .systems button { flex:1; font-size:12px }
  .depth { gap:3px }
  .depth button:last-child { display:none }
  .modes button,.depth .control { padding:5px 4px; font-size:10px }
  .filters { gap:4px }
  .filters .control { padding:5px; gap:3px }
  .context { font-size:11px; gap:5px }
  .workspace { position:relative; min-height:340px }
  .panes { flex-direction:column }
  .lane+.lane { border-top:1px solid #ffffff24; border-left:none }
  .details { position:absolute; bottom:0; width:100%; height:75%; border-top:1px solid #ffffff26; box-shadow:0 -10px 32px #0007 }
}
</style>
