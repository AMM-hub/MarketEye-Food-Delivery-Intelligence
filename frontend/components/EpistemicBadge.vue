<template>
  <component
    :is="evidenceId ? 'button' : 'span'"
    :type="evidenceId ? 'button' : undefined"
    :role="evidenceId ? undefined : 'status'"
    :title="evidenceId ? `Inspect ${evidenceId}` : displayClass"
    class="inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-[11px] font-medium tracking-wide border whitespace-nowrap transition-all"
    :class="[badgeStyle, evidenceId ? 'cursor-pointer hover:brightness-125' : 'cursor-default']"
    @click="evidenceId && openEvidence(evidenceId)"
  >
    <span class="h-1.5 w-1.5 rounded-full shrink-0" :class="dotStyle" />
    <span>{{ displayClass }}</span>
    <span v-if="admiralty" class="font-mono text-[10px] opacity-85">· {{ admiralty }}</span>
    <span v-if="evidenceId" class="inline-flex items-center gap-0.5 font-mono text-[10px] opacity-80 underline">
      {{ evidenceId }}
      <FileSearch class="h-2.5 w-2.5 shrink-0" />
    </span>
  </component>
</template>

<script setup lang="ts">
import { FileSearch } from "lucide-vue-next";
import { formatInfoClass } from "~/composables/useFormatters";

const props = defineProps<{
  infoClass: string;
  admiralty?: string;
  evidenceId?: string | null;
}>();

const { openEvidence, lang } = useWorkspace();
const displayClass = computed(() => formatInfoClass(props.infoClass, lang.value));

const badgeStyle = computed(() => {
  switch (props.infoClass) {
    case "Verified":
      return "bg-emerald-950/60 text-emerald-300 border-emerald-700/60";
    case "Observed":
      return "bg-sky-950/60 text-sky-300 border-sky-700/60";
    case "Panel-reported":
      return "bg-indigo-950/60 text-indigo-300 border-indigo-700/60";
    case "Estimated":
      return "bg-amber-950/60 text-amber-300 border-amber-700/60";
    case "Hypothesis":
    case "Prediction":
      return "bg-violet-950/60 text-violet-300 border-violet-700/60";
    default:
      return "bg-graphite-800/90 text-slateink-300 border-graphite-700";
  }
});

const dotStyle = computed(() => {
  switch (props.infoClass) {
    case "Verified":
      return "bg-emerald-400";
    case "Observed":
      return "bg-sky-400";
    case "Panel-reported":
      return "bg-indigo-400";
    case "Estimated":
      return "bg-amber-400";
    case "Hypothesis":
    case "Prediction":
      return "bg-violet-400";
    default:
      return "bg-slateink-400";
  }
});
</script>
