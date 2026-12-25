<script setup lang="ts">
import { computed, ref } from "vue";
import AppIcon from "./ui/AppIcon.vue";
import { useAppStore, useOfficerStore } from "@/stores/app";
import { useTimelineStore } from "@/stores/timeline";
import { useFocusTrap } from "@/composables/useFocusTrap";

const app = useAppStore();
const feedbackDialog = ref<HTMLElement | null>(null);
useFocusTrap(computed(() => app.feedbackOpen), feedbackDialog);
const officer = useOfficerStore();
const timeline = useTimelineStore();
const note = ref("");
const copied = ref(false);

const context = computed<string[]>(() => {
  const lines = [
    `数据版本：${app.meta?.dataset.id ?? "—"}（截至 ${app.meta?.dataset.coverage_end ?? "—"}）`,
    `观察日期：${timeline.currentDate}`,
    `页面链接：${window.location.href}`,
  ];
  const kind = officer.overlay;
  if (kind) lines.push(`当前对象：${kind}`);
  return lines;
});

function buildReport(): string {
  return [
    "纠错报告",
    "---",
    ...context.value,
    "---",
    "问题描述：",
    note.value.trim() || "（未填写）",
  ].join("\n");
}

async function copyReport(): Promise<void> {
  const text = buildReport();
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      copied.value = true;
      setTimeout(() => (copied.value = false), 2400);
      return;
    } catch {
      /* fall through to manual copy */
    }
  }
  const fallback = document.createElement("textarea");
  fallback.value = text;
  fallback.style.position = "fixed";
  fallback.style.opacity = "0";
  document.body.appendChild(fallback);
  fallback.select();
  document.execCommand("copy");
  document.body.removeChild(fallback);
  copied.value = true;
  setTimeout(() => (copied.value = false), 2400);
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div
        v-if="app.feedbackOpen"
        class="fixed inset-0 z-[85] flex items-center justify-center bg-ink-950/70 px-4 backdrop-blur-sm"
        @click.self="app.closeFeedback()"
      >
        <div ref="feedbackDialog" role="dialog" aria-modal="true" aria-labelledby="feedback-title" tabindex="-1" class="w-full max-w-[520px] overflow-hidden rounded-xl border border-white/10 bg-ink-900/95 shadow-panel outline-none">
          <div class="flex items-center justify-between border-b border-white/[0.08] px-5 py-3.5">
            <div class="flex items-center gap-2">
              <span class="h-3 w-[2px] bg-vermilion" />
              <h2 id="feedback-title" class="font-display text-[15px] tracking-wide text-paper">报告问题 / 纠错</h2>
            </div>
            <button class="btn-icon h-7 w-7" aria-label="关闭" @click="app.closeFeedback()">
              <AppIcon name="close" :size="14" />
            </button>
          </div>

          <div class="max-h-[70vh] overflow-y-auto px-5 py-4">
            <p class="text-[11px] leading-relaxed text-paper-dim">
              发现任职、日期、来源或档案关联有误？填写问题后复制报告；上下文会一并附上，便于定位记录。
            </p>

            <div class="mt-3 rounded-lg border border-white/[0.07] bg-white/[0.02] p-3">
              <div
                v-for="line in context"
                :key="line"
                class="truncate text-[10px] leading-relaxed text-paper-faint"
                :title="line"
              >
                {{ line }}
              </div>
            </div>

            <label class="mt-3 block">
              <span class="label-eyebrow">问题描述</span>
              <textarea
                v-model="note"
                data-autofocus
                class="mt-1.5 h-24 w-full resize-y rounded-md border border-white/10 bg-ink-950/60 px-3 py-2 text-[12px] text-paper outline-none placeholder:text-paper-faint/60 focus:border-vermilion/50"
                placeholder="例如：某省书记到任日期与官方报道不符；或某委员递补日期有误。"
                maxlength="2000"
              />
            </label>

            <button class="btn-ghost mt-3 w-full justify-center" @click="copyReport">
              <AppIcon name="check" :size="13" />
              {{ copied ? "已复制报告" : "复制纠错报告" }}
            </button>
            <p class="mt-2 text-[9px] leading-relaxed text-paper-faint/70">
              请粘贴到项目 issue 或发给维护者；修正以官方来源为准。
            </p>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
