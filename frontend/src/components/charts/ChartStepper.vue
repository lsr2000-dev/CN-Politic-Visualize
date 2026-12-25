<script setup lang="ts">
import AppIcon from "../ui/AppIcon.vue";
defineProps<{ index:number; total:number; unit:string }>();
const emit=defineEmits<{ move:[step:number] }>();
</script>

<template>
  <div class="stepper" role="group" :aria-label="'逐项浏览'+unit">
    <button :aria-label="'上一'+unit" :disabled="index<=0" @click="emit('move',-1)"><AppIcon name="arrow-left" /></button>
    <span v-if="index<0">共 {{ total }} {{ unit }}</span>
    <span v-else>{{ index+1 }} / {{ total }}</span>
    <button :aria-label="'下一'+unit" :disabled="index>=total-1" @click="emit('move',1)"><AppIcon name="arrow-left" class="rotate-180" /></button>
  </div>
</template>

<style scoped>
.stepper { display:flex; flex:none; align-items:center; margin-left:auto; gap:9px; font-size:var(--chart-note); color:var(--chart-muted); font-variant-numeric:tabular-nums }
button { display:grid; place-items:center; width:34px; height:34px; border:1px solid var(--chart-line); border-radius:6px; color:var(--chart-text) }
button:not(:disabled):hover { background:var(--chart-highlight); color:var(--chart-accent) }
button:disabled { opacity:.4 }
@media(max-width:760px),(pointer:coarse) { .stepper { gap:6px } button { width:44px; height:44px } }
</style>
