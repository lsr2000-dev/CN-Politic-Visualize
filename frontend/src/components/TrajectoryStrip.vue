<script setup lang="ts">
import { computed } from "vue";
import AppIcon from "./ui/AppIcon.vue";
import { formatDate } from "@/utils/format";
import { buildTrajectory } from "@/utils/trajectory";
import type { CareerResponse } from "@/types";

const props = defineProps<{ career: CareerResponse }>();
const path = computed(() => buildTrajectory(props.career));
</script>

<template>
  <section class="trajectory" aria-label="地理迁移轨迹">
    <div class="head">
      <div>
        <div class="label-eyebrow">地理轨迹</div>
        <h4>地理迁移轨迹</h4>
      </div>
      <div class="stats">
        <span>跨省 {{ path.cross_province }} 次</span>
        <span v-if="path.central_entries">回省 {{ path.central_entries }} 次</span>
        <span>节点 {{ path.stops.length }}</span>
      </div>
    </div>
    <p v-if="!path.stops.length" class="empty">暂无跨地区任职记录。</p>
    <ol v-else class="stops">
      <li v-for="(stop, index) in path.stops" :key="stop.key" class="stop">
        <span v-if="index" class="arrow" aria-hidden="true"><AppIcon name="chevron-right" :size="11" /></span>
        <div class="chip" :class="{ central: !stop.region_code }">
          <strong>{{ stop.region_name }}</strong>
          <span class="when">
            {{ formatDate(stop.start_date, "YYYY.MM") }} — {{ stop.end_date ? formatDate(stop.end_date, "YYYY.MM") : "至今" }}
          </span>
          <span v-if="stop.titles.length" class="titles" :title="stop.titles.join('；')">
            {{ stop.titles[0] }}<template v-if="stop.titles.length > 1"> +{{ stop.titles.length - 1 }}</template>
          </span>
        </div>
      </li>
    </ol>
    <p class="note">按起任日期串联地区；中央机构单独成节点，同地多岗位合并显示。仅反映已收录任职，不代表完整履历。</p>
  </section>
</template>

<style scoped>
.trajectory { border: 1px solid rgba(255,255,255,.08); border-radius: 10px; background: rgba(255,255,255,.015); padding: 12px; }
.head { display: flex; flex-wrap: wrap; align-items: end; justify-content: space-between; gap: 8px; }
h4 { margin: 4px 0 0; font-family: Georgia, serif; font-size: 15px; color: var(--chart-text); }
.stats { display: flex; flex-wrap: wrap; gap: 8px; color: var(--chart-muted); font-size: 11px; }
.stops { display: flex; flex-wrap: wrap; align-items: stretch; gap: 6px; margin: 10px 0 0; padding: 0; list-style: none; }
.stop { display: flex; align-items: center; gap: 6px; }
.arrow { color: var(--chart-gold); }
.chip { display: grid; gap: 2px; min-width: 104px; padding: 7px 9px; border: 1px solid rgba(255,255,255,.1); border-radius: 8px; background: rgba(255,255,255,.03); }
.chip.central { border-style: dashed; opacity: .82; }
.chip strong { color: var(--chart-text); font-size: 12px; font-weight: 500; }
.when { color: var(--chart-muted); font-size: 10px; font-variant-numeric: tabular-nums; }
.titles { color: var(--chart-muted); font-size: 10px; max-width: 190px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.empty, .note { margin: 10px 0 0; color: var(--chart-muted); font-size: 10px; line-height: 1.6; }
@media (max-width: 640px) {
  .stops { display: grid; gap: 4px; }
  .stop { align-items: flex-start; }
  .arrow { transform: rotate(90deg); margin-top: 10px; }
  .chip { flex: 1; min-width: 0; }
  .chip, .stops button { min-height: 44px; }
  .titles { max-width: none; white-space: normal; }
}
</style>
