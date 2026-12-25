<script setup lang="ts">
import { computed } from "vue";
import { useChangesStore } from "@/stores/changes";
import { useAppStore } from "@/stores/app";
import { useMapStore } from "@/stores/map";
import { useTimelineStore } from "@/stores/timeline";
import { changeStyles } from "@/utils/changes";

const app = useAppStore();
const changes = useChangesStore();
const timeline = useTimelineStore();
const map = useMapStore();
const counts = computed(() => {
  const total = { changed: 0, same: 0, unknown: 0 };
  changes.rows?.forEach(row => total[row.status]++);
  return total;
});
</script>

<template>
  <section class="glass hairline w-[228px] rounded-xl p-3 text-[11px] text-paper-dim shadow-panel">
    <div class="flex items-center justify-between">
      <strong class="text-xs text-paper">人事变动</strong>
      <button class="text-gold hover:underline" @click="changes.toggle()">返回指标</button>
    </div>
    <div class="my-2 flex gap-1">
      <button v-for="(team, key) in map.regions[0]?.teams" :key="key"
        class="flex-1 rounded py-1" :aria-pressed="changes.team === key"
        :class="changes.team === key ? 'bg-gold/20 text-gold' : 'bg-white/5 hover:bg-white/10'"
        @click="changes.team = key">{{ team.label }}</button>
    </div>
    <label class="flex items-center justify-between">基准日
      <input v-model.lazy="changes.start" type="date" :min="timeline.rangeStart" :max="changes.maxStart"
        class="rounded border border-white/15 bg-ink-900 px-1 py-0.5 text-paper [color-scheme:dark]" />
    </label>
    <div class="mt-1 flex justify-between">时间轴 <span>{{ timeline.currentDate }}</span></div>
    <div class="mt-2 border-t border-white/10 pt-2" aria-live="polite">
      <span v-if="changes.issue" class="text-gold">{{ changes.issue }}</span>
      <button v-else-if="changes.failed" class="text-gold" @click="changes.retry++">基准日加载失败 · 重试</button>
      <span v-else-if="!changes.rows">正在对齐两期数据…</span>
      <template v-else>
        <div v-for="(style, key) in changeStyles" :key="key" class="flex items-center gap-2 leading-5">
          <span class="h-2.5 w-2.5 rounded-sm" :style="{ background: style.color }" />
          {{ style.label }}<span class="ml-auto tabular-nums text-paper">{{ counts[key] }}</span>
        </div>
        <p class="mt-1 text-[10px] text-paper-faint">仅比较同岗两期名单，点击省份查看详情</p>
        <button class="mt-1.5 text-[10px] text-jade hover:underline" @click="app.openEvolution()">查看中央委员演变 ↗</button>
      </template>
    </div>
  </section>
</template>
