<template>
  <div ref="chartEl" class="w-full" :style="{ height: height || '280px' }" />
</template>

<script setup lang="ts">
import * as echarts from "echarts";

const props = defineProps<{
  option: Record<string, any>;
  height?: string;
}>();

const emit = defineEmits<{
  (e: "chart-click", params: any): void;
}>();

const chartEl = ref<HTMLElement | null>(null);
let instance: echarts.ECharts | null = null;
let resizeObserver: ResizeObserver | null = null;

function handleResize() {
  instance?.resize();
}

function renderChart() {
  if (!chartEl.value) return;
  if (!instance) {
    instance = echarts.init(chartEl.value);
    instance.on("click", (params: any) => {
      emit("chart-click", params);
    });
  }
  instance.setOption(props.option, true);
}

onMounted(() => {
  renderChart();
  window.addEventListener("resize", handleResize);
  if (chartEl.value && typeof ResizeObserver !== "undefined") {
    resizeObserver = new ResizeObserver(() => instance?.resize());
    resizeObserver.observe(chartEl.value);
  }
});

watch(
  () => props.option,
  () => renderChart(),
  { deep: true }
);

onBeforeUnmount(() => {
  window.removeEventListener("resize", handleResize);
  resizeObserver?.disconnect();
  resizeObserver = null;
  instance?.dispose();
  instance = null;
});

defineExpose({
  getInstance: () => instance,
});
</script>
