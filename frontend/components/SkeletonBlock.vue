<template>
  <div class="animate-pulse space-y-2.5">
    <div
      v-for="idx in rows || 3"
      :key="idx"
      class="rounded bg-graphite-800/80"
      :style="{ height: rowHeight || '16px', width: idx === rows ? '72%' : '100%' }"
    />
  </div>
</template>

<script setup lang="ts">
defineProps<{
  rows?: number;
  rowHeight?: string;
}>();
</script>
