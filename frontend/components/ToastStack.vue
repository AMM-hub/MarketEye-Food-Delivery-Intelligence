<template>
  <div
    v-if="toasts.length"
    aria-live="polite"
    class="fixed bottom-4 end-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0"
  >
    <div
      v-for="item in toasts"
      :key="item.id"
      class="pointer-events-auto flex items-start justify-between gap-2.5 rounded-lg border px-3.5 py-2.5 text-xs shadow-xl backdrop-blur"
      :class="toastClasses(item.type)"
    >
      <div class="flex items-start gap-2 min-w-0">
        <CheckCircle2 v-if="item.type === 'success'" class="h-4 w-4 shrink-0 text-emerald-400 mt-0.5" />
        <AlertCircle v-else-if="item.type === 'error'" class="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
        <Info v-else class="h-4 w-4 shrink-0 text-sky-400 mt-0.5" />
        <span class="leading-relaxed break-words">{{ item.message }}</span>
      </div>
      <button
        type="button"
        class="rounded p-0.5 opacity-70 hover:opacity-100 shrink-0"
        @click="dismiss(item.id)"
      >
        <X class="h-3.5 w-3.5" />
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { AlertCircle, CheckCircle2, Info, X } from "lucide-vue-next";
import type { ToastType } from "~/composables/useToast";

const { toasts, dismiss } = useToast();

function toastClasses(type: ToastType): string {
  switch (type) {
    case "success":
      return "border-emerald-700/80 bg-graphite-900/95 text-emerald-200";
    case "error":
      return "border-rose-700/80 bg-graphite-900/95 text-rose-200";
    default:
      return "border-sky-700/80 bg-graphite-900/95 text-slateink-100";
  }
}
</script>
