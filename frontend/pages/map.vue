<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-xl font-semibold text-slateink-100">{{ t.navMap }} (KIQ-08 · M15)</h1>
        <p class="mt-1 text-xs text-slateink-400">
          {{ geo?.disclaimer || t.pageSubMap }}
        </p>
      </div>
      <div class="flex items-center gap-2 text-xs">
        <span class="text-slateink-400 whitespace-nowrap">{{ lang === "ar" ? "نطاق المسح:" : "Probe Radius:" }}</span>
        <div class="w-32">
          <ModernSelect
            v-model="radiusKm"
            :options="radiusOptions"
            :icon="Compass"
            size="sm"
            :min-menu-width="160"
          />
        </div>
      </div>
    </div>

    <!-- Multi-Facet Map Filter Bar -->
    <div class="surface-card p-4 flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-2 flex-1">
        <input
          v-model="searchQ"
          type="text"
          :placeholder="lang === 'ar' ? 'ابحث عن نقطة أو مطعم...' : 'Search probe or outlet...'"
          class="input-control !w-48"
        />
        <div class="w-44">
          <ModernSelect
            v-model="govFilter"
            :options="govSelectOptions"
            :icon="MapPin"
            size="sm"
            :min-menu-width="200"
          />
        </div>
        <div class="w-44">
          <ModernSelect
            v-model="catFilter"
            :options="catSelectOptions"
            :icon="Tag"
            searchable
            size="sm"
            :min-menu-width="230"
          />
        </div>
        <div class="flex items-center gap-1">
          <button
            v-for="sf in ['ALL', 'DENSE', 'THIN']"
            :key="sf"
            type="button"
            :class="supplyFilter === sf ? 'chip-active' : 'chip'"
            @click="supplyFilter = sf"
          >
            {{ sf === "ALL" ? t.all : sf === "DENSE" ? (lang === "ar" ? "عرض كثيف" : "Dense") : (lang === "ar" ? "عرض منخفض" : "Thin Supply") }}
          </button>
        </div>
      </div>
      <span class="font-mono text-[11px] text-slateink-400">
        Probes: {{ filteredProbes.length }} · Outlets: {{ filteredMarkers.length }}
      </span>
    </div>

    <!-- Leaflet Dark Map -->
    <div class="surface-card p-3 sm:p-4">
      <ClientOnly>
        <MarketMapBox
          :probes="filteredProbes"
          :markers="filteredMarkers"
          :radius-km="radiusKm"
          :selected-probe-id="selectedProbeId"
          @select-probe="selectedProbeId = $event"
        />
        <template #fallback>
          <div class="h-[450px] flex items-center justify-center text-xs text-slateink-400">
            Initializing Bahrain Leaflet Map...
          </div>
        </template>
      </ClientOnly>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <section class="surface-card p-5 space-y-3">
        <div>
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? `كثافة العرض حول النقاط (${radiusKm} كم)` : `Probe Catchment Density (${radiusKm} km Radius)` }}
          </h2>
          <p class="text-[11px] text-slateink-400 mt-0.5">
            {{ lang === "ar" ? "انقر أي صف للانتقال إليه على الخريطة" : "Click a row to center the map on that probe" }}
          </p>
        </div>
        <div class="overflow-x-auto">
          <table class="data-table">
            <thead>
              <tr>
                <th>{{ t.colProbeId }}</th>
                <th>{{ t.colGovernorate }}</th>
                <th>{{ lang === "ar" ? "المنافذ" : "Outlets" }}</th>
                <th>{{ lang === "ar" ? "حالة العرض" : "Supply Status" }}</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="p in filteredProbes"
                :key="p.probe_id"
                class="cursor-pointer"
                :class="selectedProbeId === p.probe_id ? 'bg-sky-950/35' : ''"
                @click="selectedProbeId = p.probe_id"
              >
                <td class="text-sky-300 font-medium whitespace-nowrap">
                  <span class="font-mono">{{ p.probe_id }}</span> · {{ lang === "ar" ? p.area_name_ar : p.area_name_en }}
                </td>
                <td class="whitespace-nowrap">{{ formatGovernorate(p.governorate, lang) }}</td>
                <td class="font-mono tabular-nums">{{ p.outlets_within_radius }}</td>
                <td class="whitespace-nowrap">
                  <span
                    class="rounded px-2 py-0.5 text-[10px] font-medium border"
                    :class="p.is_thin_supply ? 'bg-amber-950/70 border-amber-700/60 text-amber-300' : 'bg-emerald-950/70 border-emerald-700/60 text-emerald-300'"
                  >
                    {{ p.is_thin_supply ? (lang === "ar" ? "عرض منخفض" : "THIN SUPPLY") : (lang === "ar" ? "كثيف" : "DENSE") }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="surface-card p-5 space-y-3">
        <h2 class="text-sm font-semibold">
          {{ lang === "ar" ? "مناطق العرض المنخفض (الطلب غير مثبت)" : "Thin Coverage Candidates (Demand Unproven)" }}
        </h2>
        <div v-if="!filteredThinCandidates.length" class="text-xs text-slateink-400">
          {{ lang === "ar" ? "لا توجد فجوات عرض مطابقة للفلاتر الحالية." : "No thin-coverage gaps matching active filters." }}
        </div>
        <div v-for="gap in filteredThinCandidates" :key="gap.probe_id" class="surface-sub p-3 text-xs space-y-1.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="font-medium text-amber-200">{{ gap.probe_id }} · {{ lang === "ar" ? gap.area_name_ar || gap.area_name_en : gap.area_name_en }}</span>
            <EpistemicBadge info-class="Hypothesis" :admiralty="lang === 'ar' ? 'الطلب غير مثبت' : 'Demand Unproven'" />
          </div>
          <p class="text-slateink-300">{{ gap.note }}</p>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Compass, MapPin, Tag } from "lucide-vue-next";
import { formatGovernorate } from "~/composables/useFormatters";

const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();

const radiusKm = ref(2.5);
const geo = ref<any>(null);
const selectedProbeId = ref<string | null>(null);

const searchQ = ref("");
const govFilter = ref("");
const catFilter = ref("");
const supplyFilter = ref("ALL");

const govOptions = computed(() => {
  const set = new Set<string>();
  for (const p of geo.value?.probes || []) if (p.governorate) set.add(p.governorate);
  return Array.from(set);
});

const catOptions = computed(() => {
  const set = new Set<string>();
  for (const m of geo.value?.outlet_markers || []) if (m.category) set.add(m.category);
  return Array.from(set).sort();
});

const radiusOptions = [
  { value: 1.5, label: "1.5 km", description: "Tight walk / micro-zone" },
  { value: 2.5, label: "2.5 km", description: "Default probe catchment" },
  { value: 4.0, label: "4.0 km", description: "Wide fleet radius" },
];

const govSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colGovernorate})` },
  ...govOptions.value.map((gov) => ({ value: gov, label: formatGovernorate(gov, lang.value) })),
]);

const catSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colCategory})` },
  ...catOptions.value.map((c) => ({ value: c, label: c })),
]);

const filteredProbes = computed(() => {
  const q = searchQ.value.trim().toLowerCase();
  return (geo.value?.probes || []).filter((p: any) => {
    if (govFilter.value && p.governorate !== govFilter.value) return false;
    if (supplyFilter.value === "DENSE" && p.is_thin_supply) return false;
    if (supplyFilter.value === "THIN" && !p.is_thin_supply) return false;
    if (q && !`${p.probe_id} ${p.area_name_en} ${p.area_name_ar} ${p.block_no}`.toLowerCase().includes(q)) return false;
    return true;
  });
});

const filteredMarkers = computed(() => {
  const q = searchQ.value.trim().toLowerCase();
  return (geo.value?.outlet_markers || []).filter((m: any) => {
    if (govFilter.value && m.governorate !== govFilter.value) return false;
    if (catFilter.value && m.category !== catFilter.value) return false;
    if (q && !`${m.name_en} ${m.name_ar || ""} ${m.category} ${m.block_no || ""}`.toLowerCase().includes(q)) return false;
    return true;
  });
});

const filteredThinCandidates = computed(() => {
  const activeIds = new Set(filteredProbes.value.map((p: any) => p.probe_id));
  return (geo.value?.thin_coverage_candidates || []).filter((g: any) => activeIds.has(g.probe_id));
});

async function loadGeo() {
  geo.value = await apiFetch(`/geo/map?radius_km=${radiusKm.value}`);
}

watch(radiusKm, loadGeo);
onMounted(loadGeo);
</script>
