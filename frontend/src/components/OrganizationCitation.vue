<script setup lang="ts">
interface CitationSource {
  id: number;
  title: string;
  publisher?: string | null;
  url?: string | null;
  published_at?: string | null;
  confidence?: string | null;
}
defineProps<{ source: CitationSource; day: string; label?: string; locator?: string | null; inline?: boolean }>();
</script>
<template>
  <span v-if="inline" class="source-note-inline">
    <span class="source-note-mark">注</span>
    <span v-if="label">{{ label }}</span>
    <a v-if="/^https?:\/\//.test(source.url ?? '')" :href="source.url ?? undefined" target="_blank" rel="noopener noreferrer"
      class="source-note-link">{{ source.title }} ↗</a>
    <span v-else>{{ source.title }} · 暂无原文链接</span>
    <span class="source-note-meta">
      #{{ source.id }} · {{ source.publisher || "发布机构待核" }} · {{ source.published_at || "公开日待核" }}
      <span v-if="locator"> · {{ locator }}</span>
      <span v-if="source.published_at && source.published_at > day" class="source-note-warn"> · 观察日后公开</span>
    </span>
  </span>
  <details v-else class="source-note">
    <summary><span class="source-note-mark">注</span> {{ label || "来源" }}</summary>
    <div class="source-note-body">
      <a v-if="/^https?:\/\//.test(source.url ?? '')" :href="source.url ?? undefined" target="_blank" rel="noopener noreferrer"
        class="source-note-link">{{ source.title }} ↗</a>
      <span v-else>{{ source.title }} · 暂无原文链接</span>
      <div class="source-note-meta">
        #{{ source.id }} · {{ source.publisher || "发布机构待核" }} · {{ source.published_at || "公开日待核" }}
        <span v-if="locator"> · {{ locator }}</span>
        <span v-if="source.published_at && source.published_at > day" class="source-note-warn"> · 观察日后公开</span>
      </div>
    </div>
  </details>
</template>
