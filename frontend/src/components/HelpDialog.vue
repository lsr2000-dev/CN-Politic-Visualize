<script setup lang="ts">
import { computed, ref } from "vue";
import AppIcon from "./ui/AppIcon.vue";
import { useAppStore } from "@/stores/app";
import { useFocusTrap } from "@/composables/useFocusTrap";

const app = useAppStore();
const helpDialog = ref<HTMLElement | null>(null);
useFocusTrap(computed(() => app.helpOpen), helpDialog);
const shortcuts = [
  ["← / →", "前后 1 天"],
  ["Shift + ← / →", "前后 1 个月"],
  ["Space", "播放 / 暂停"],
  ["/", "检索人物或机构"],
  ["Esc", "逐层返回，保留原页面"],
  ["Home / End", "跳到时间轴两端"],
];

function reportIssue(): void {
  app.helpOpen = false;
  app.openFeedback();
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div
        v-if="app.helpOpen"
        class="fixed inset-0 z-[80] flex items-center justify-center bg-ink-950/70 px-4 backdrop-blur-sm"
        @click.self="app.helpOpen = false"
      >
        <div ref="helpDialog" role="dialog" aria-modal="true" aria-labelledby="help-title" tabindex="-1" class="w-full max-w-[520px] overflow-hidden rounded-xl border border-white/10 bg-ink-900/95 shadow-panel outline-none">
          <div class="flex items-center justify-between border-b border-white/[0.08] px-5 py-3.5">
            <div class="flex items-center gap-2">
              <span class="h-3 w-[2px] bg-vermilion" />
              <h2 id="help-title" class="font-display text-[15px] tracking-wide text-paper">使用说明</h2>
            </div>
            <button class="btn-icon h-7 w-7" aria-label="关闭" @click="app.helpOpen = false">
              <AppIcon name="close" :size="14" />
            </button>
          </div>

          <div class="max-h-[65vh] overflow-y-auto px-5 py-4">
            <div class="label-eyebrow">页面怎么用</div>
            <ul class="mt-2 space-y-1.5 text-[11px] leading-relaxed text-paper-dim">
              <li><span class="text-paper">全国地图</span>：点击省份查看四套班子；点击图例行「人事变动 · 两期对比」查看变化。</li>
              <li><span class="text-paper">委员演变</span>：查看中央委员换届、递补与离任；点击记录看变动依据。</li>
              <li><span class="text-paper">机构图谱</span>：点击机构看详情，点击连线看关系依据；可切换双向追踪或双树对照。</li>
              <li><span class="text-paper">全国名册</span>：按姓名、地区、级别或状态筛选，可导出当前结果。</li>
              <li><span class="text-paper">时间轴</span>：拖动选择日期，点击事件节点跳转，或用 ±1天/月/年按钮微调。</li>
            </ul>

            <div class="mt-4">
              <div class="label-eyebrow">数据范围</div>
              <div class="mt-2 space-y-1.5 text-[11px] leading-relaxed text-paper-dim">
                <div class="flex justify-between gap-2">
                  <span>省级地图 / 全国名册</span>
                  <span class="tabular-nums text-paper-faint">{{ app.meta?.dataset.coverage_start }} 起</span>
                </div>
                <div class="flex justify-between gap-2">
                  <span>委员演变 / 机构图谱</span>
                  <span class="tabular-nums text-paper-faint">
                    {{ app.vocabulary?.temporal_scope?.coverage_start ?? "—" }} ~
                    {{ app.vocabulary?.temporal_scope?.coverage_end ?? "—" }}（二十届）
                  </span>
                </div>
                <p class="pt-1 text-[10px] text-paper-faint/80">
                  会议节点按闭幕日定位；「待核」为有记录缺依据，「未收录」为暂无数据，「空缺」为岗位当前无人担任。
                </p>
              </div>
            </div>

            <div class="mt-4">
              <div class="label-eyebrow">快捷键</div>
              <div class="mt-2 overflow-hidden rounded-lg border border-white/[0.07]">
                <div
                  v-for="(item, index) in shortcuts"
                  :key="item[0]"
                  class="flex items-center justify-between px-3 py-2 text-[11px]"
                  :class="index % 2 ? 'bg-white/[0.015]' : ''"
                >
                  <span class="text-paper-dim">{{ item[1] }}</span>
                  <kbd class="rounded border border-white/10 bg-ink-800 px-1.5 py-0.5 font-mono text-[9px] text-paper-faint">
                    {{ item[0] }}
                  </kbd>
                </div>
              </div>
            </div>

            <div class="mt-4 rounded-lg border border-gold/20 bg-gold/[0.05] p-3">
              <div class="flex items-center gap-1.5 text-[10px] text-gold">
                <AppIcon name="info" :size="12" />
                数据说明
              </div>
              <p class="mt-1.5 text-[10px] leading-relaxed text-paper-faint">
                当前版本 {{ app.meta?.dataset.id }}，覆盖至 {{ app.meta?.dataset.coverage_end }}；演示数据使用前请核对原始来源。
              </p>
            </div>

            <button class="btn-ghost mt-3 w-full justify-center" @click="reportIssue">
              <AppIcon name="flag" :size="13" />
              报告问题 / 纠错
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
