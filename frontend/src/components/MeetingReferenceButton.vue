<script setup lang="ts">
import { defineAsyncComponent, ref } from "vue";
import AppIcon from "./ui/AppIcon.vue";

const open = ref(false);
const MeetingReferenceDialog = defineAsyncComponent(() => import("./MeetingReferenceDialog.vue"));
</script>

<template>
  <button
    type="button"
    class="meeting-reference-trigger"
    aria-haspopup="dialog"
    @click="open = true"
  >
    <AppIcon name="calendar" :size="14" />
    <span>会议资料</span>
    <span class="meeting-reference-hint">八大以来</span>
  </button>
  <MeetingReferenceDialog v-if="open" @close="open = false" />
</template>

<style scoped>
.meeting-reference-trigger {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 32px;
  padding: 0 11px;
  pointer-events: auto;
  border: 1px solid #ffffff24;
  border-radius: 8px;
  background: #0f1b27e8;
  color: #efbf77;
  font-size: 11px;
  box-shadow: 0 4px 16px #0006;
  transition: border-color .15s, background .15s, color .15s;
}
.meeting-reference-trigger:hover {
  border-color: #efbf7766;
  background: #182532f5;
  color: #f5d7a4;
}
.meeting-reference-hint {
  color: #91a3b2;
  font-size: 10px;
}
@media (max-width: 640px) {
  .meeting-reference-hint {
    display: none;
  }
}
</style>
