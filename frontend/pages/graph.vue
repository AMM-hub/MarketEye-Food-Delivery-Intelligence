<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-xl font-semibold text-slateink-100">{{ t.navGraph }} (KIQ-07 · M13)</h1>
        <p class="mt-1 text-xs text-slateink-400">{{ t.pageSubGraph }}</p>
      </div>
      <div class="flex flex-wrap gap-2 text-xs font-mono">
        <span class="rounded bg-emerald-950/70 border border-emerald-700/60 px-2.5 py-1 text-emerald-300">
          Verified Edges: {{ graph?.summary?.verified_ownership_edges ?? 0 }}
        </span>
        <span class="rounded bg-amber-950/70 border border-amber-700/60 px-2.5 py-1 text-amber-300">
          Inferred / Probable: {{ graph?.summary?.probable_or_inferred_edges ?? 0 }}
        </span>
      </div>
    </div>

    <!-- Graph Controls & Edge Filters -->
    <div class="surface-card p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap items-center gap-2">
          <input
            v-model="nodeSearch"
            type="text"
            :placeholder="lang === 'ar' ? 'ابحث عن عقدة / علامة...' : 'Highlight node / brand...'"
            class="input-control !w-48"
          />
          <div class="flex items-center gap-1">
            <button
              v-for="ef in ['ALL', 'VERIFIED', 'PROBABLE']"
              :key="ef"
              type="button"
              :class="edgeFilter === ef ? 'chip-active' : 'chip'"
              @click="edgeFilter = ef"
            >
              {{ ef === "ALL" ? t.all : ef === "VERIFIED" ? (lang === "ar" ? "موثقة فقط" : "Verified Only") : (lang === "ar" ? "محتملة / مستنتجة" : "Probable / Inferred") }}
            </button>
          </div>
          <div class="flex items-center gap-1">
            <button
              type="button"
              :class="graphLayout === 'force' ? 'chip-active' : 'chip'"
              @click="graphLayout = 'force'"
            >
              {{ lang === "ar" ? "تلقائي" : "Force" }}
            </button>
            <button
              type="button"
              :class="graphLayout === 'circular' ? 'chip-active' : 'chip'"
              @click="graphLayout = 'circular'"
            >
              {{ lang === "ar" ? "دائري" : "Circular" }}
            </button>
          </div>
        </div>

        <div class="flex items-center gap-1.5">
          <button type="button" class="btn-secondary !h-8 !px-2.5 !text-[11px]" @click="adjustZoom(0.2)">
            {{ t.zoomIn }} (+)
          </button>
          <button type="button" class="btn-secondary !h-8 !px-2.5 !text-[11px]" @click="adjustZoom(-0.2)">
            {{ t.zoomOut }} (−)
          </button>
          <button type="button" class="btn-sky !h-8 !px-2.5 !text-[11px]" @click="resetZoom">
            {{ t.resetView }}
          </button>
        </div>
      </div>

      <!-- Edge Meaning Legend -->
      <div class="flex flex-wrap items-center gap-4 text-[11px] text-slateink-400">
        <span class="inline-flex items-center gap-2">
          <span class="w-5 border-t-2 border-emerald-400 inline-block" />
          <span>{{ lang === "ar" ? "خط متصل: ملكية موثقة رسمياً" : "Solid Green: Authoritatively Verified Ownership" }}</span>
        </span>
        <span class="inline-flex items-center gap-2">
          <span class="w-5 border-t-2 border-dashed border-amber-400 inline-block" />
          <span>{{ lang === "ar" ? "خط متقطع: رابط محتمل أو مستنتج" : "Dashed Amber: Probable / Inferred Link (Capped)" }}</span>
        </span>
      </div>

      <EChartBox :key="graphKey" :option="graphChartOption" height="520px" />
    </div>

    <!-- Verified Portfolio Rankings with Search -->
    <section class="surface-card p-5 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="text-sm font-semibold">
          {{ lang === "ar" ? "تصنيف محافظ مجموعات المطاعم الموثقة" : "Verified Bahrain Restaurant Group Portfolio Rankings" }}
        </h2>
        <input v-model="groupSearch" type="text" :placeholder="t.searchPlaceholder" class="input-control !w-48" />
      </div>
      <div class="overflow-x-auto">
        <table class="data-table">
          <thead>
            <tr>
              <th>{{ lang === "ar" ? "المجموعة" : "Group" }}</th>
              <th>{{ lang === "ar" ? "الشركات" : "Companies" }}</th>
              <th>{{ lang === "ar" ? "العلامات" : "Brands" }}</th>
              <th>{{ lang === "ar" ? "محفظة العلامات" : "Brand Portfolio" }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="g in filteredGroups" :key="g.group_id">
              <td class="font-medium text-slateink-100 whitespace-nowrap">{{ lang === "ar" ? g.name_ar : g.name_en }}</td>
              <td class="font-mono tabular-nums">{{ g.companies_count }}</td>
              <td class="font-mono text-emerald-300 tabular-nums">{{ g.brands_count }}</td>
              <td class="text-slateink-300">{{ g.brand_names.join(" · ") }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();

const graph = ref<any>(null);
const nodeSearch = ref("");
const edgeFilter = ref("ALL");
const graphLayout = ref<"force" | "circular">("force");
const groupSearch = ref("");
const graphZoom = ref(0.75);
const graphKey = ref(0);

function adjustZoom(delta: number) {
  graphZoom.value = Math.min(2.2, Math.max(0.45, +(graphZoom.value + delta).toFixed(2)));
}

function resetZoom() {
  graphZoom.value = 0.75;
  graphKey.value += 1;
}

const filteredGroups = computed(() => {
  const q = groupSearch.value.trim().toLowerCase();
  return (graph.value?.group_rankings || []).filter((g: any) => {
    if (!q) return true;
    return `${g.name_en} ${g.name_ar} ${g.brand_names.join(" ")}`.toLowerCase().includes(q);
  });
});

const graphChartOption = computed(() => {
  const rawCats = graph.value?.categories || [];
  const cats = rawCats.map((c: string) => ({ name: c }));
  const q = nodeSearch.value.trim().toLowerCase();

  const rawLinks = (graph.value?.links || []).filter((l: any) => {
    if (edgeFilter.value === "VERIFIED") return l.verification_status === "Verified";
    if (edgeFilter.value === "PROBABLE") return l.verification_status !== "Verified";
    return true;
  });

  const nodes = (graph.value?.nodes || []).map((n: any) => {
    const matched = q && `${n.name || ""} ${n.id || ""}`.toLowerCase().includes(q);
    return {
      ...n,
      category: rawCats.indexOf(n.category),
      symbolSize: matched ? (n.symbolSize || 16) + 8 : Math.min(24, n.symbolSize || 16),
      itemStyle: q && !matched ? { opacity: 0.25 } : undefined,
      label: { show: !q || matched },
    };
  });

  const links = rawLinks.map((l: any) => ({
    source: l.source,
    target: l.target,
    lineStyle: {
      color: l.verification_status === "Verified" ? "#34D399" : "#F59E0B",
      type: l.verification_status === "Verified" ? "solid" : "dashed",
      width: 1.5,
      curveness: graphLayout.value === "circular" ? 0.18 : 0.08,
    },
  }));

  return {
    backgroundColor: "transparent",
    tooltip: {
      trigger: "item",
      backgroundColor: "#11141B",
      borderColor: "#2B3444",
      textStyle: { color: "#ECEFF4", fontSize: 12 },
    },
    legend: [
      {
        top: 6,
        data: rawCats,
        itemGap: 16,
        textStyle: { color: "#B8C1D1", fontSize: 11 },
      },
    ],
    series: [
      {
        type: "graph",
        layout: graphLayout.value,
        roam: true,
        draggable: true,
        zoom: graphLayout.value === "circular" ? Math.min(graphZoom.value, 0.72) : graphZoom.value,
        center: ["50%", "54%"],
        top: 72,
        bottom: 48,
        left: 90,
        right: 90,
        emphasis: { focus: "adjacency", lineStyle: { width: 3 } },
        circular: { rotateLabel: true },
        label: {
          show: true,
          position: "right",
          color: "#ECEFF4",
          fontSize: 10,
          width: 105,
          overflow: "truncate",
        },
        labelLayout: { hideOverlap: true, moveOverlap: "shiftY" },
        force: {
          repulsion: 135,
          gravity: 0.5,
          edgeLength: [38, 72],
          layoutAnimation: false,
        },
        categories: cats,
        data: nodes,
        links,
      },
    ],
  };
});

onMounted(async () => {
  graph.value = await apiFetch("/graph/network");
});
</script>
