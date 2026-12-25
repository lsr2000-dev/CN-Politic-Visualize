<script setup lang="ts">
import { computed, onMounted, ref, shallowRef } from "vue";
import { API_BASE } from "@/api/client";
import { changes, restore, sameBase, type Draft, type Catalog, type Fact, type Review, type ReviewInfo } from "@/utils/maintenance";
import MaintenanceForm from "./MaintenanceForm.vue";

const sections: Record<string, string> = {
  resume_entries: "人物履历", organization_changes: "机构变更", position_changes: "岗位变更",
  field_evidence: "任职与证据", committee_terms: "委员会届次", committee_actions: "委员变动",
  source_entries: "信源登记",
  organization_relations: "机构关系", successions: "机构承继",
};
const states = { pending: "待核", approved: "审核通过", published: "已发布", reverted: "已回滚" };
const storage = "polvis:maintenance:term20:v1";
const catalog = shallowRef<Catalog>();
const draft = ref<Draft>();
const section = ref("resume_entries");
const edit = ref<Fact>();
const review = shallowRef<Review>();
const history = ref<ReviewInfo[]>([]);
const tab = ref<"edit" | "diff" | "history">("edit");
const token = ref("");
const note = ref("");
const busy = ref(false);
const message = ref("");
const error = ref("");
const file = ref<HTMLInputElement>();
const stale = computed(() => !!catalog.value && !!draft.value && !sameBase(catalog.value, draft.value));
const localChanges = computed(() => catalog.value && draft.value ? changes(catalog.value, draft.value) : []);
const diff = computed(() => review.value?.changes ?? localChanges.value);
const permitted = computed(() => !!catalog.value?.enabled && !!token.value && !busy.value);

async function request<T>(route = "", body?: unknown): Promise<T> {
  const res = await fetch(API_BASE + "/maintenance/term20" + route, {
    method: route ? "POST" : "GET", redirect: "error", cache: "no-store",
    headers: route ? { Authorization: "Bearer " + token.value, "Content-Type": "application/json" } : {},
    body: route ? JSON.stringify(body ?? {}) : undefined,
  });
  const result = await res.json();
  if (!res.ok) throw Error(result.detail || result.error?.message || "维护请求失败");
  return result;
}
async function run(work: () => Promise<void>) {
  if (busy.value) return;
  busy.value = true;
  error.value = message.value = "";
  try { await work(); }
  catch (e) { error.value = (e as Error).message; }
  finally { busy.value = false; }
}
function fresh(c: Catalog): Draft {
  return { base: c.base, facts: structuredClone(c.facts) };
}
async function load() {
  const c = catalog.value = await request<Catalog>();
  draft.value = fresh(c);
  const saved = localStorage.getItem(storage);
  if (saved) draft.value = restore(saved, c);
}
function persist() {
  edit.value = undefined;
  review.value = undefined;
  error.value = "";
  try {
    localStorage.setItem(storage, JSON.stringify(draft.value));
    message.value = "草稿已保存在当前浏览器";
  } catch { error.value = "浏览器无法保存，请导出草稿"; }
}
function update(row?: Fact, remove?: string) {
  if (!draft.value || stale.value) return;
  const rows = draft.value.facts[section.value];
  const index = rows.findIndex(r => r.id === (remove ?? row?.id));
  if (remove && index >= 0) rows.splice(index, 1);
  else if (row) rows.splice(index < 0 ? rows.length : index, index < 0 ? 0 : 1, row);
  persist();
}
function immutable(id: string) {
  return ["field_evidence", "source_entries"].includes(section.value) && catalog.value?.facts[section.value].some(r => r.id === id);
}
const citations = computed(() => {
  const links = new Map<number, { title: string; url?: string }>();
  for (const source of catalog.value?.sources ?? []) links.set(source.id, source);
  for (const source of (review.value?.draft ?? draft.value)?.facts.source_entries ?? []) {
    links.set(source.source_id, { title: String(source.title), url: String(source.url) });
  }
  return links;
});
function download() {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(draft.value, null, 2)], { type: "application/json" }));
  a.download = "term20-draft.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
async function upload() {
  const input = file.value?.files?.[0];
  if (!input || !catalog.value) return;
  file.value!.value = "";
  const data = restore(await input.text(), catalog.value);
  if (localChanges.value.length && !confirm("用文件替换当前浏览器中的草稿？")) return;
  draft.value = data;
  persist();
  tab.value = "diff";
}
async function reset() {
  if (!confirm("丢弃本地草稿并重新读取当前版本？")) return;
  const current = await request<Catalog>();
  catalog.value = current;
  draft.value = fresh(current);
  edit.value = review.value = undefined;
  localStorage.removeItem(storage);
  tab.value = "edit";
}
async function openHistory() {
  history.value = (await request<ReviewInfo[]>("/history")).sort((a,b) => b.created.localeCompare(a.created));
  tab.value = "history";
  review.value = undefined;
}
async function act(action: "preview" | "approve" | "publish" | "rollback" | "view", id = review.value?.id) {
  if (action === "publish" && !confirm("按当前审核差异重新校验并发布到主数据？")) return;
  if (action === "rollback" && !confirm("恢复这次发布前的版本？")) return;
  const item = await request<Review>(action === "preview" ? "/preview" : "/" + id + "/" + action,
    action === "preview" ? draft.value : action === "approve" ? { note: note.value } : {});
  review.value = item;
  note.value = "";
  tab.value = "diff";
  if (action === "publish" || action === "rollback") {
    message.value = states[item.status] + "，刷新页面可更新其他视图。";
    const current = await request<Catalog>();
    const clean = !localChanges.value.length || (action === "publish" && !changes(item.draft, draft.value!).length);
    catalog.value = current;
    if (clean) {
      draft.value = fresh(current);
      localStorage.removeItem(storage);
      edit.value = undefined;
    }
  }
}
onMounted(() => run(load));
</script>

<template>
  <div class="maint min-h-0 flex-1 overflow-y-auto pr-1 text-xs">
    <div class="mb-3 flex flex-wrap items-center gap-2">
      <strong class="text-sm text-gold">二十届补充事实</strong>
      <template v-if="catalog && draft">
        <button :aria-pressed="tab === 'edit'" @click="tab = 'edit'; review = undefined">编辑草稿</button>
        <button :aria-pressed="tab === 'diff' && !review" @click="tab = 'diff'; review = undefined">本地差异 · {{ localChanges.length }}</button>
        <button @click="download">导出</button>
        <input ref="file" hidden type="file" accept=".json" @change="run(upload)" />
        <button @click="file?.click()">导入</button>
        <button @click="run(reset)">重新取稿</button>
        <template v-if="catalog.enabled">
          <input v-model="token" type="password" aria-label="维护密钥" autocomplete="off" placeholder="本机维护密钥" class="sm:ml-auto" />
          <button :disabled="!permitted" @click="run(openHistory)">审核记录</button>
        </template>
        <span v-else class="text-paper-dim sm:ml-auto">仅本地草稿 · 服务器写入关闭</span>
      </template>
    </div>
    <p v-if="busy" role="status">正在处理，请稍候…</p>
    <p v-if="error" role="alert" class="my-2 break-words text-red-300">{{ error }} <button v-if="!catalog" @click="run(load)">重试</button></p>
    <p v-if="message" role="status" class="mb-2 text-jade">{{ message }}</p>
    <p v-if="stale" class="mb-2 text-gold">本地底稿已过期。请先导出备份，再重新取稿，逐项核对差异。</p>
    <fieldset v-if="catalog && draft" class="min-w-0" :disabled="busy">
      <div v-show="tab === 'edit'" class="grid gap-4 lg:grid-cols-[11rem_minmax(0,1fr)_16rem]">
        <nav class="flex flex-wrap content-start gap-1 lg:flex-col">
          <button v-for="(label,key) in sections" :key="key" :aria-pressed="section === key"
            @click="section = String(key); edit = undefined">{{ label }} · {{ draft.facts[key].length }}</button>
        </nav>
        <fieldset :disabled="stale" class="min-w-0 rounded-lg border border-white/10 bg-ink-900/40 p-4">
          <h3 class="mb-2 text-sm text-jade">{{ edit ? "修改" : "新增" }} · {{ sections[section] }}</h3>
          <p v-if="section === 'source_entries'" class="mb-4 leading-5 text-paper-dim">请核对发布机构、网站和原文。官方或官方媒体材料经人工核实后才可标记已核验。加入草稿后即可引用新编号。</p>
          <p v-else class="mb-4 leading-5 text-paper-dim">仅维护补充记录。请核对稳定 ID 和原文，按需填写字段。标记已核验须有官方或官方媒体依据。</p>
          <MaintenanceForm :catalog="catalog" :draft="draft" :section="section" :edit="edit" @save="update" @cancel="edit = undefined" />
        </fieldset>
        <aside class="min-w-0 space-y-3">
          <h3 class="text-sm">当前集合 · {{ draft.facts[section].length }} 条</h3>
          <p v-if="!draft.facts[section].length" class="leading-5 text-paper-dim">暂无补充记录。填写后点击“加入草稿”保存，再到“本地差异”核对。</p>
          <article v-for="row in draft.facts[section]" :key="row.id" class="break-all border-t border-white/10 pt-2">
            <details><summary class="cursor-pointer text-gold">{{ row.id }}</summary><pre>{{ JSON.stringify(row,null,2) }}</pre></details>
            <p class="my-2">信源 #{{ row.source_id }} · {{ row.title || row.locator || '待定位' }}</p>
            <p v-if="immutable(row.id)">已发布记录仅可追加，证据订正或撤回请另建记录。</p>
            <template v-else-if="!stale">
              <button @click="edit = row">编辑</button>
              <button class="ml-2" @click="update(undefined, row.id)">移除</button>
            </template>
          </article>
        </aside>
      </div>
      <div v-if="tab === 'history'">
        <p v-if="!history.length">暂无审核记录</p>
        <button v-for="item in history" :key="item.id" class="mb-2 block w-full break-all text-left" :disabled="!permitted"
          @click="run(() => act('view', item.id))">{{ states[item.status] }} · {{ new Date(item.created).toLocaleString() }} · {{ item.id }}</button>
      </div>
      <div v-if="tab === 'diff'" class="space-y-3">
        <div v-if="review" class="space-y-2 break-all">
          <h3 class="text-jade">服务器校验通过 · {{ states[review.status] }} · {{ review.id }}</h3>
          <p v-if="review.note">审核意见 · {{ review.note }}</p>
          <p v-if="review.receipt">发布凭据 · {{ review.receipt }}</p>
          <template v-if="review.status === 'pending'">
            <input v-model="note" class="mr-2 w-full max-w-md" placeholder="审核意见，请说明核验依据" maxlength="2000" />
            <button :disabled="!permitted || !note.trim()" @click="run(() => act('approve'))">审核通过</button>
          </template>
          <button v-if="review.status === 'approved'" :disabled="!permitted" @click="run(() => act('publish'))">重新校验并发布</button>
          <button v-if="review.status === 'published'" :disabled="!permitted" @click="run(() => act('rollback'))">回滚本次发布</button>
        </div>
        <p v-else-if="!diff.length">草稿与当前版本一致。</p>
        <div v-else>
          <button :disabled="!permitted || stale" @click="run(() => act('preview'))">隔离校验并提交待核</button>
          <span class="ml-2 text-paper-dim">本地预览尚未通过服务器校验</span>
        </div>
        <article v-for="item in diff" :key="item.id" class="rounded border border-white/10 p-3">
          <h3 class="break-all text-gold">{{ !item.before ? '新增' : !item.after ? '移除' : '变更' }} · {{ sections[(item.after || item.before)![0]] }} · {{ item.id }}</h3>
          <div class="mt-2 grid gap-2 sm:grid-cols-2">
            <div v-for="side in (['before','after'] as const)" :key="side" class="min-w-0 rounded bg-ink-900 p-3">
              <span class="text-paper-dim">{{ side === 'before' ? '变更前' : '变更后' }}</span>
              <a v-if="item[side] && citations.get(item[side][1].source_id)?.url?.startsWith('https://')"
                :href="citations.get(item[side][1].source_id)?.url" target="_blank" rel="noopener noreferrer"
                class="source-note-link ml-2 break-words">{{ citations.get(item[side][1].source_id)?.title }} ↗</a>
              <pre>{{ item[side] ? JSON.stringify(item[side][1],null,2) : '无记录' }}</pre>
            </div>
          </div>
        </article>
      </div>
    </fieldset>
  </div>
</template>

<style scoped>
button, .maint :deep(input), .maint :deep(select), .maint :deep(textarea) {
  @apply rounded border border-white/10 bg-ink-900 px-2 py-2 text-xs;
}
.maint :deep(form :is(input,select,textarea)) { @apply w-full; }
.maint :deep(button) { @apply rounded border border-white/10 px-2 py-2; }
.maint :deep(button:hover:not(:disabled)), button[aria-pressed=true] { @apply border-jade/50 bg-jade/10 text-jade; }
.maint :deep(button:disabled) { @apply opacity-40; }
pre { @apply mt-2 whitespace-pre-wrap break-all leading-5; }
</style>
