<script setup lang="ts">
import { ref } from "vue";
import AppIcon from "../ui/AppIcon.vue";
import LeaderRow from "./LeaderRow.vue";
import { categoryColor } from "@/utils/format";
import type { Member, Team } from "@/types";

const props = withDefaults(
  defineProps<{ team: Team; defaultOpen?: boolean; capacity?: number }>(),
  { defaultOpen: true, capacity: 1 },
);
defineEmits<{
  (event: "select", member: Member): void;
  (event: "history", member: Member): void;
  (event: "historyTeam", team: Team): void;
}>();

const open = ref(props.defaultOpen);
const color = categoryColor(props.team.key);

const english: Record<string, string> = {
  party: "PARTY",
  congress: "CONGRESS",
  government: "GOVERNMENT",
  cppcc: "CPPCC",
  other: "OTHER",
};
</script>

<template>
  <section class="overflow-hidden rounded-xl border border-white/[0.07] bg-white/[0.015]">
    <button
      class="flex w-full items-center gap-2.5 px-3 py-2.5 text-left transition hover:bg-white/[0.03]"
      :aria-expanded="open"
      @click="open = !open"
    >
      <span class="h-3.5 w-[2px] rounded-full" :style="{ backgroundColor: color }" />
      <span class="text-[12px] tracking-[0.12em] text-paper">{{ team.label }}</span>
      <span class="text-[9px] tracking-[0.18em] text-paper-faint">{{ english[team.key] }}</span>
      <span
        class="ml-1 rounded-full px-1.5 py-px text-[9px] tabular-nums"
        :style="{ backgroundColor: `${color}1a`, color }"
      >
        {{ team.members.length }}
      </span>
      <span
        v-if="team.members.length === 0"
        class="ml-auto text-[9px]"
        :class="team.vacant ? 'text-gold' : 'text-paper-faint'"
      >{{ team.vacant ? "空缺" : "待收录" }}</span>
      <AppIcon
        v-else
        name="chevron-down"
        :size="13"
        class="ml-auto text-paper-faint transition-transform duration-300"
        :class="open ? 'rotate-0' : '-rotate-90'"
      />
    </button>

    <div v-show="open" class="border-t border-white/[0.05] px-1.5 py-1.5">
      <template v-if="team.members.length">
        <LeaderRow
          v-for="(member, index) in team.members"
          :key="member.tenure_id"
          :member="member"
          :lead="index === 0"
          @select="$emit('select', $event)"
          @history="$emit('history', $event)"
        />
      </template>
      <div
        v-else-if="team.vacant"
        class="mx-1 mb-1 flex items-center justify-between gap-2 rounded-lg border border-gold/25 bg-gold/[0.04] px-3 py-3"
      >
        <span class="min-w-0 text-[10px] text-gold">
          空缺（当前无在任{{ team.label }}主官）
          <span class="mt-0.5 block text-[9px] text-gold/60">可查看历任记录</span>
        </span>
        <button
          type="button"
          class="flex shrink-0 items-center gap-0.5 rounded border border-white/10 px-2 py-1 text-[10px] text-paper-dim transition hover:border-gold/40 hover:text-paper"
          title="查看该席位历任"
          @click="$emit('historyTeam', team)"
        >
          历任
          <AppIcon name="chevron-right" :size="10" />
        </button>
      </div>
      <div
        v-else
        class="mx-1 mb-1 flex items-center justify-between rounded-lg border border-dashed border-white/10 px-3 py-3"
      >
        <span class="text-[10px] text-paper-faint">该日期暂未收录{{ team.label }}主官记录</span>
        <span class="text-[9px] text-paper-faint/60">未收录</span>
      </div>
    </div>
  </section>
</template>
