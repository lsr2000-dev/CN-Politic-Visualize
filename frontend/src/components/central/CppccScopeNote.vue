<script setup lang="ts">
import { computed } from "vue";
import type { CentralTeamScope } from "@/types";

const props = defineProps<{
  scope: CentralTeamScope;
  compact?: boolean;
}>();

const countItems = computed(() => {
  const counts = props.scope.counts ?? {};
  const items = [
    {
      key: "standing_total",
      label: "常设机构",
      value: counts.standing_total,
      title: props.scope.count_notes?.standing_total,
    },
    { key: "committees", label: "专门委员会", value: counts.committees },
    {
      key: "affiliates",
      label: "事业单位/企业",
      value: (counts.public_institutions ?? 0) + (counts.enterprises ?? 0),
      title: `事业单位${counts.public_institutions ?? 0} + 文化企业${counts.enterprises ?? 0}`,
    },
    {
      key: "budget_other_groups",
      label: "预算关联团体",
      value: counts.budget_other_groups,
      title: props.scope.count_notes?.budget_other,
    },
    {
      key: "nodes_total",
      label: "页面节点",
      value: counts.nodes_total,
      title: "已展示的实体节点数，不含分组容器；预算关联团体和常委会组成人员节点按独立口径单列",
    },
  ];
  return items.filter((item) => typeof item.value === "number");
});
</script>

<template>
  <section class="cppcc-scope rounded-xl border border-jade/25 bg-jade/[0.045] px-3 py-2.5">
    <div class="flex flex-wrap items-center gap-1.5">
      <span class="label-eyebrow text-jade">{{ scope.title }}</span>
      <span v-if="scope.term" class="text-[9px] text-paper-faint">{{ scope.term }}</span>
      <span class="ml-auto rounded border border-amber-400/30 px-1 py-px text-[8px] text-amber-300/90">
        资料年份待核
      </span>
    </div>
    <p v-if="scope.nature" class="mt-1.5 text-[10px] leading-relaxed text-paper-dim">
      {{ scope.nature }}
    </p>
    <p v-if="scope.functions" class="mt-0.5 text-[9px] text-paper-faint">
      主要职能：{{ scope.functions }}
    </p>
    <div class="mt-1.5 flex flex-wrap gap-1">
      <span
        v-for="item in countItems"
        :key="item.key"
        class="rounded border border-white/10 bg-black/15 px-1.5 py-0.5 text-[8px] tabular-nums text-paper-faint"
        :title="item.title"
      >
        {{ item.label }} <span class="text-paper-dim">{{ item.value }}</span>
      </span>
    </div>
    <p v-if="scope.scope_note" class="mt-1.5 text-[9px] leading-relaxed text-paper-faint">
      {{ scope.scope_note }}
    </p>
    <template v-if="!compact">
      <details v-if="scope.classification_note || scope.budget_note || scope.group_notes" class="mt-1.5">
        <summary class="cursor-pointer text-[9px] text-paper-dim">分类与统计口径</summary>
        <p v-if="scope.classification_note" class="mt-1 text-[9px] leading-relaxed text-paper-faint">
          {{ scope.classification_note }}
        </p>
        <p v-if="scope.budget_note" class="mt-1 text-[9px] leading-relaxed text-paper-faint">
          {{ scope.budget_note }}
        </p>
        <p v-for="note in scope.count_notes ? Object.values(scope.count_notes) : []" :key="note" class="mt-1 text-[9px] leading-relaxed text-paper-faint">
          {{ note }}
        </p>
      </details>
      <details v-if="scope.sources?.length" class="mt-1">
        <summary class="cursor-pointer text-[9px] text-paper-dim">信源（{{ scope.sources.length }}）</summary>
        <ul class="mt-1 space-y-1">
          <li v-for="source in scope.sources" :key="source.id" class="text-[9px] leading-relaxed">
            <a
              :href="source.url"
              target="_blank"
              rel="noopener noreferrer"
              class="source-note-link"
            >{{ source.title }} ↗</a>
            <span class="source-note-meta"> · {{ source.publisher }} · {{ source.published_at }}</span>
          </li>
        </ul>
      </details>
      <details v-if="scope.excluded?.length" class="mt-1">
        <summary class="cursor-pointer text-[9px] text-paper-dim">未列入本树的非下属关系</summary>
        <ul class="mt-1 space-y-1">
          <li v-for="item in scope.excluded" :key="item.name" class="text-[9px] leading-relaxed text-paper-faint">
            <span class="text-paper-dim">{{ item.name }}</span>：{{ item.reason }}
          </li>
        </ul>
      </details>
      <details v-if="scope.gaps?.length" class="mt-1">
        <summary class="cursor-pointer text-[9px] text-paper-dim">已知缺口</summary>
        <ul class="mt-1 space-y-1">
          <li v-for="gap in scope.gaps" :key="gap" class="text-[9px] leading-relaxed text-paper-faint">
            {{ gap }}
          </li>
        </ul>
      </details>
    </template>
  </section>
</template>
