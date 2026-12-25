<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { resumeDates, resumeDateText, toFact, type Catalog, type Draft, type Fact } from "@/utils/maintenance";
import { useAppStore } from "@/stores/app";

const props = defineProps<{ catalog: Catalog; draft: Draft; section: string; edit?: Fact }>();
const emit = defineEmits<{ save: [row: Fact]; cancel: [] }>();
const form = ref<Record<string, string>>({});
const error = ref("");
const labels: Record<string, string> = {
  publisher: "发布机构", title: "材料标题", url: "HTTPS 原文链接", source_type: "来源类型",
  published_at: "公开日期", retrieved_at: "查阅日期",
  id: "事实 ID", source_id: "登记信源", locator: "原文位置", verified: "已核验",
  officer_id: "人员 ID", organization_id: "机构 ID", position_id: "岗位 ID", kind: "类型",
  fields: "变更字段（JSON 对象）", ordinal: "届次序号", effective_on: "生效日期",
  start_date: "开始日期", end_date: "结束日期（含当日）", end_source_id: "结束信源",
  from_org: "起点机构", to_org: "终点机构", scope: "职权范围", change_id: "变更批次 ID",
  term_id: "届次 ID", mandate_id: "资格 ID", replaces_id: "被补选的资格 ID",
  reason: "原因", role: "身份代码", reported_text: "履历原文", tenure_ids: "关联任职（JSON 数组）",
  mapping: "对应程度", unmapped_text: "未对应原文", start_precision: "开始精度", end_precision: "结束精度",
  end_state: "结束状态", school: "院校", program: "专业", degree: "学位", education_level: "学历",
  in_service: "在职学习", rank_system: "职级体系", rank_code: "职级代码",
  subject: "证据对象", subject_id: "对象 ID", field: "举证字段", value: "字段值",
  stance: "证据立场", supersedes: "被订正的证据 ID",
};
const kinds: Record<string, string[]> = {
  resume_entries: ["education", "training", "work", "secondment", "temporary_assignment", "personal_rank", "other"],
  organization_changes: ["revision", "establish", "abolish", "restore", "approval", "inauguration", "begin_operations"],
  position_changes: ["revision", "establish", "abolish", "restore"],
  committee_actions: ["elect", "reelect", "appoint", "co_opt", "by_elect", "promote", "change_role", "suspend", "resume", "leave"],
  organization_relations: ["leadership", "guidance", "administrative_parent", "supervision", "hosted_by"],
  successions: ["merge", "split", "transfer", "absorb"],
};
const choices = computed<Record<string, string[]>>(() => ({
  kind: kinds[props.section], verified: ["true", "false"], in_service: ["true", "false"],
  source_type: ["official", "official_media", "unverified"],
  end_state: ["bounded", "open", "unknown"], start_precision: ["day", "month", "year"], end_precision: ["day", "month", "year"],
  subject: ["tenure", "mandate"], stance: ["support", "refute", "withdraw"],
  field: form.value.subject === "mandate" ? ["officer_id"] : ["start_date", "end_date", "end_reason", "destination"],
  mapping: ["full", "partial"], role: ["member", "alternate"],
}));
const registering = computed(() => props.section === "source_entries");
const editingResume = computed(() => props.section === "resume_entries");
const app = useAppStore();
const sources = computed(() => [
  ...props.catalog.sources,
  ...props.draft.facts.source_entries.filter(row => !props.catalog.sources.some(s => s.id === row.source_id))
    .map(row => ({ id: row.source_id, publisher: String(row.publisher), title: String(row.title),
      url: String(row.url), published_at: String(row.published_at), confidence: "草稿" })),
]);
const source = computed(() => sources.value.find(s => s.id === Number(form.value.source_id)));
const columns = computed(() => Object.keys(labels).filter(k => props.catalog.fields[props.section].includes(k)
  && !(editingResume.value && k.endsWith("_precision"))));
const lists = computed<Record<string, (number | string)[][]>>(() => {
  const opts = props.catalog.options;
  const citations = sources.value.map(s => [s.id, s.publisher, s.title]);
  return {
    officer_id: opts.officer_id, organization_id: opts.organization_id, position_id: opts.position_id,
    from_org: opts.organization_id, to_org: opts.organization_id, source_id: registering.value ? [] : citations, end_source_id: citations,
    subject_id: opts[form.value.subject], mandate_id: opts.mandate, replaces_id: opts.mandate,
    term_id: [[props.catalog.term_id], ...props.draft.facts.committee_terms.map(t => [t.id, String(t.organization_id)])],
  };
});
const focus = ref("");
function reset() {
  error.value = "";
  form.value = props.edit ? Object.fromEntries(Object.entries(props.edit).map(([k,v]) =>
    [k, typeof v === "string" ? v : JSON.stringify(v)])) : { id: "fact:" + crypto.randomUUID() };
  if (editingResume.value && props.edit) {
    form.value.start_date = resumeDateText(props.edit, "start");
    form.value.end_date = resumeDateText(props.edit, "end");
  }
  if (registering.value && !props.edit) form.value.source_id = String(Math.max(0, ...sources.value.map(s => s.id)) + 1);
}
watch(() => [props.section, props.edit], reset, { immediate: true });
function save() {
  try {
    const row = editingResume.value ? toFact(resumeDates(form.value, props.edit), props.edit) : toFact(form.value);
    if (registering.value) {
      if (props.catalog.sources.some(s => s.id === row.source_id) || props.draft.facts.source_entries.some(
        s => s.source_id === row.source_id && s.id !== row.id)) throw Error("信源编号已登记");
    } else if (!source.value) throw Error("请从目录选择登记信源");
    if (!props.edit && [...Object.values(props.draft.facts), ...Object.values(props.catalog.facts)]
      .some(rows => rows.some(r => r.id === row.id))) throw Error("事实 ID 已使用");
    emit("save", row);
    reset();
  } catch (e) { error.value = (e as Error).message; }
}
</script>

<template>
  <form @submit.prevent="save">
    <p v-if="editingResume" class="mb-3 text-paper-dim">按简历原文填写日期，例如 1975、1975-09 或 1975-09-01。系统自动保留精度，无需补写月份或日期。</p>
    <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
      <label v-for="key in columns" :key="key" class="min-w-0">
        <span class="mb-1 block text-paper-dim">{{ registering && key === "source_id" ? "新信源编号" : labels[key] }}</span>
        <select v-if="choices[key]" v-model="form[key]" :required="key === 'source_type'" @change="key === 'subject' && (form.subject_id = form.field = form.value = '')">
          <option value="">未填写</option>
          <option v-for="v in choices[key]" :key="v" :value="v">{{ editingResume && key === 'kind' ? app.vocabulary?.resume_kinds[v] ?? v : v }}</option>
        </select>
        <input v-else-if="editingResume && ['start_date','end_date'].includes(key)" v-model.trim="form[key]"
          :name="key" type="text" placeholder="1975 / 1975-09 / 1975-09-01" />
        <textarea v-else-if="['fields','reported_text','unmapped_text'].includes(key)" v-model="form[key]" rows="2"
          :placeholder="key === 'fields' ? (section === 'position_changes' ? '{&quot;title&quot;:&quot;…&quot;}' : '{&quot;name&quot;:&quot;…&quot;}') : ''" />
        <input v-else v-model="form[key]" :name="key" :readonly="!!edit && key === 'id'"
          :required="registering || ['id','source_id'].includes(key)"
          :type="key.endsWith('_date') || key.endsWith('_at') || key === 'effective_on' ? 'date' : key === 'url' ? 'url' : 'text'"
          :list="lists[key] ? 'maint-' + key : undefined" @focus="focus = key"
          :placeholder="lists[key] ? '搜索并选择 ID' : key" autocomplete="off" />
        <datalist v-if="lists[key] && focus === key" :id="'maint-' + key">
          <option v-for="row in lists[key]" :key="row[0]" :value="row[0]" :label="row.slice(1).join(' · ')" />
        </datalist>
        <span v-if="!registering && key === 'source_id' && source" class="mt-1 block break-words text-gold">
          <a v-if="source.url?.startsWith('https://')" :href="source.url" target="_blank" rel="noopener noreferrer" class="underline">{{ source.title }} ↗</a>
          <template v-else>{{ source.title }}</template>
          · {{ source.publisher }} · {{ source.published_at || '日期待核' }} · {{ source.confidence }}
        </span>
      </label>
    </div>
    <p v-if="error" role="alert" class="mt-2 text-red-300">{{ error }}</p>
    <div class="mt-4 flex gap-2">
      <button type="submit" class="text-jade">{{ edit ? "保存修改" : "加入草稿" }}</button>
      <button type="button" @click="emit('cancel'); reset()">清空表单</button>
    </div>
  </form>
</template>
