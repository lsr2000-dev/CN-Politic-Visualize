<script setup lang="ts">
import type { CentralCommitteeMember } from "@/types";

defineProps<{ items: CentralCommitteeMember["evidence"]; status: string }>();
</script>

<template>
  <span v-if="status === 'review_pending'" class="col-span-full text-[10px] text-gold">截至所选日期，缺少审查调查通报</span>
  <span v-if="status === 'deceased' && !items.some(item => item.scope === 'deceased')" class="col-span-full text-[10px] text-gold">逝世日期待核验</span>
  <details v-if="items?.length" class="col-span-full text-[10px] leading-relaxed">
    <summary class="w-fit cursor-pointer text-paper-dim hover:underline" :class="items.some(item => item.review) ? 'text-gold' : 'text-paper-dim'">
      {{ items.some(item => item.review) ? "原文对照 · 关联待核验" : "官方出处" }} · {{ items.length }} 篇
    </summary>
    <div class="mt-1 space-y-2 rounded border border-white/10 bg-ink-900 p-2 text-paper-dim">
      <div v-for="item in items" :key="item.source_id">
        <p class="text-paper-faint">
          <template v-if="item.scope === 'probation'">留党察看处分确认段第 {{ item.ordinal }} 位 · 全会确认日</template>
          <template v-else-if="item.scope === 'deceased'">
            {{ item.event_date ? '逝世日期 ' + item.event_date : '原文未载明具体逝世日' }} · 发布日期
          </template>
          <template v-else-if="item.scope === 'review'">
            {{ item.event_date !== item.published_at ? '立案日期 ' + item.event_date + ' · 后续通报' : '审查调查通报' }}
          </template>
          <template v-else-if="item.scope === 'suspension'">停职检查通报</template>
          <template v-else-if="item.scope === 'judicial'">军事检察机关立案侦查 · 报道日</template>
          <template v-else-if="item.scope === 'profile'">个人简历与档案关联依据</template>
          <template v-else-if="item.scope === 'discipline_notice'">处分通报 · 发布日</template>
          <template v-else-if="item.scope === 'expelled'">开除党籍处分确认段第 {{ item.ordinal }} 位 · 全会确认日</template>
          <template v-else-if="item.scope === 'removed'">撤销党内职务处分 · 全会确认日</template>
          <template v-else-if="item.scope === 'resigned'">接受辞职并免去委员职务 · 全会决定日</template>
          <template v-else>{{ item.scope === "promotion" ? "递补" : "初始入选" }}名单第 {{ item.ordinal }} 位</template>
          · {{ item.publisher }} · {{ item.published_at }}
        </p>
        <a :href="item.url" target="_blank" rel="noopener noreferrer" class="text-paper underline decoration-gold/60 underline-offset-2">
          {{ item.title }} ↗
        </a>
        <p v-if="item.review" class="mt-1 text-gold">{{ item.review }}</p>
      </div>
    </div>
  </details>
</template>
