<script setup lang="ts">
import { useAppStore } from "@/stores/app";
import type { Evidence, Source } from "@/utils/dossier";

const props = defineProps<{ row: Evidence; sources: Map<number, Source>; flat?: boolean }>();
const app = useAppStore();
const fields: Record<string, string> = {
  officer_id: "人员关联", start_date: "起任日期", end_date: "离任日期", end_reason: "离任原因", destination: "后续去向",
};
function link(id?: number, fallback?: string) {
  const url = (id && props.sources.get(id)?.url) || fallback;
  return url?.startsWith("https://") ? url : undefined;
}
</script>

<template>
  <div class="space-y-1.5 break-words text-xs leading-5 text-paper-dim">
    <p v-if="row.note">{{ row.note }}</p>
    <p v-if="row.candidate_ids?.length" class="text-gold">候选档案 #{{ row.candidate_ids.join(" · #") }}，暂不据此认定身份。</p>
    <div v-for="(field, key) in row.fields" :key="key" class="rounded border border-gold/20 p-2">
      <strong class="text-gold">{{ fields[key] || key }} · {{ app.vocabulary?.evidence_status[field.status] }}</strong>
      <div v-for="claim in field.history" :key="claim.id" class="mt-1 border-t border-white/5 pt-1">
        <span :class="{ 'line-through': claim.superseded }">{{ app.vocabulary?.evidence_stance[claim.stance] }} {{ claim.value }}</span>
        <span v-if="claim.superseded"> · 已被替代</span>
        <span v-if="claim.supersedes"> · 订正 {{ claim.supersedes }}</span>
        <span> · {{ app.vocabulary?.evidence_status[claim.verified ? 'verified' : 'provisional'] }}</span>
        <div v-if="claim.source_id" class="source-note-meta">
          <a v-if="link(claim.source_id)" :href="link(claim.source_id)" target="_blank" rel="noopener noreferrer"
            class="source-note-link">{{ sources.get(claim.source_id)?.title }} ↗</a>
          <span v-else>{{ sources.get(claim.source_id)?.title || '#' + claim.source_id }}</span>
          {{ claim.locator }} {{ claim.reason }}
        </div>
        <small class="break-all text-paper-faint">{{ claim.id }}</small>
      </div>
    </div>
    <p v-if="!row.refs.length" class="source-note-meta">暂无来源注释</p>
    <details v-else class="source-note" :open="flat">
      <summary><span class="source-note-mark">注</span> 来源注释 · {{ row.refs.length }} 条</summary>
      <div class="source-note-body">
        <div v-for="(ref, i) in row.refs" :key="i" class="source-note-row">
          <span class="source-note-meta mr-1">{{ ref.label }}</span>
          <a v-if="link(ref.source_id, ref.url)" :href="link(ref.source_id, ref.url)" target="_blank" rel="noopener noreferrer"
            class="source-note-link">{{ sources.get(ref.source_id ?? -1)?.title || ref.title || "查看原文" }} ↗</a>
          <span v-else>{{ sources.get(ref.source_id ?? -1)?.title || "缺少原文链接" }}</span>
          <div class="source-note-meta">
            <template v-if="ref.source_id">
              #{{ ref.source_id }} · {{ sources.get(ref.source_id)?.publisher }} · {{ sources.get(ref.source_id)?.published_at || "公开日待核" }}
            </template>
            <span v-if="ref.ordinal"> · 名单第 {{ ref.ordinal }} 位</span>
            <span v-if="ref.locator"> · {{ ref.locator }}</span>
            <span v-if="ref.verified != null" :class="ref.verified ? '' : 'source-note-warn'">
              · {{ app.vocabulary?.evidence_status[ref.verified ? 'verified' : 'provisional'] }}
            </span>
          </div>
        </div>
      </div>
    </details>
  </div>
</template>
