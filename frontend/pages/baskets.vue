<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-xl font-semibold text-slateink-100">{{ t.navBaskets }} (KIQ-01 · KIQ-02)</h1>
        <p class="mt-1 text-xs text-slateink-400">{{ t.pageSubBaskets }}</p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <div class="inline-flex rounded-lg border border-graphite-700 bg-graphite-900 p-0.5 text-[11px]">
          <button
            type="button"
            class="px-2.5 py-1 rounded-md font-medium transition"
            :class="previewSynthetic ? 'bg-violet-600/30 text-violet-200 border border-violet-500/40' : 'text-slateink-400 hover:text-slateink-200'"
            @click="previewSynthetic = true"
          >
            {{ lang === "ar" ? "معاينة بيانات افتراضية" : "Synthetic Demo Preview" }}
          </button>
          <button
            type="button"
            class="px-2.5 py-1 rounded-md font-medium transition"
            :class="!previewSynthetic ? 'bg-amber-600/25 text-amber-200 border border-amber-500/40' : 'text-slateink-400 hover:text-slateink-200'"
            @click="previewSynthetic = false"
          >
            {{ lang === "ar" ? "عرض بوابة SAR الحقيقية" : "Live SAR Gate View" }}
          </button>
        </div>
        <EpistemicBadge
          :info-class="indexData?.information_class || 'Unavailable'"
          :admiralty="previewSynthetic && indexData?.status === 'Available' ? 'SYNTHETIC DEMO · NOT LIVE' : formatSarStatus(config?.gates?.tier4_manual_sar_status, lang)"
        />
      </div>
    </div>

    <div v-if="previewSynthetic && indexData?.status === 'Available'" class="rounded-lg border border-violet-700/60 bg-violet-950/30 px-4 py-2.5 text-xs text-violet-200 flex flex-wrap items-center justify-between gap-2">
      <span>
        {{
          lang === "ar"
            ? "بيانات تجريبية اصطناعية (is_sandbox=true) — استخدم زر 'عرض بوابة SAR الحقيقية' لرؤية حالة الحجب الفعلي."
            : "SYNTHETIC SHOWCASE DATA · NOT LIVE (is_sandbox=true) — switch to 'Live SAR Gate View' to verify the real Unavailable gate."
        }}
      </span>
      <span class="rounded bg-violet-900/70 border border-violet-600/50 px-2 py-0.5 font-mono text-[10px] text-violet-100">
        FICTIONAL FIXTURE
      </span>
    </div>

    <!-- Uniform Height 4-Column Cell Filters -->
    <div class="surface-card p-4 space-y-3">
      <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3 text-xs items-end">
        <div>
          <label class="block text-[11px] font-medium text-slateink-400 mb-1.5">{{ t.probeAreaLabel }}</label>
          <ModernSelect
            v-model="selectedProbe"
            :options="probeSelectOptions"
            :icon="MapPin"
            searchable
            :min-menu-width="310"
          />
        </div>
        <div>
          <label class="block text-[11px] font-medium text-slateink-400 mb-1.5">{{ t.timeSlotLabel }}</label>
          <ModernSelect
            v-model="selectedSlot"
            :options="slotSelectOptions"
            :icon="Clock"
            :min-menu-width="290"
          />
        </div>
        <div>
          <label class="block text-[11px] font-medium text-slateink-400 mb-1.5">{{ t.basketLabel }}</label>
          <ModernSelect
            v-model="selectedBasket"
            :options="basketSelectOptions"
            :icon="ShoppingBasket"
            searchable
            :min-menu-width="340"
          />
        </div>
        <div>
          <label class="block text-[11px] font-medium text-slateink-400 mb-1.5">{{ t.customerStateLabel }}</label>
          <ModernSelect
            v-model="selectedState"
            :options="stateSelectOptions"
            :icon="UserCheck"
            :min-menu-width="270"
          />
        </div>
      </div>

      <!-- Active Cell Breadcrumb & Basket Specification -->
      <div v-if="activeBasketObj" class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-graphite-800/80 text-[11px] text-slateink-400">
        <div class="flex flex-wrap items-center gap-2">
          <span class="font-mono text-sky-300">{{ selectedProbe }}</span>
          <span>·</span>
          <span>{{ activeProbeObj ? (lang === "ar" ? activeProbeObj.area_name_ar : activeProbeObj.area_name_en) : "" }}</span>
          <span>·</span>
          <span class="text-slateink-300">{{ activeBasketObj.specification }}</span>
        </div>
        <span class="rounded bg-graphite-850 border border-graphite-700 px-2 py-0.5 font-mono text-[10px] text-slateink-300">
          {{ lang === "ar" ? "حالة غير مدمجة:" : "Isolated State:" }} {{ selectedState }}
        </span>
      </div>
    </div>

    <!-- Honest Unavailable Gate State when Tier 4 / Panel is awaiting approval -->
    <div v-if="loadingCell" class="surface-card p-6">
      <SkeletonBlock :rows="3" row-height="16px" />
    </div>
    <div v-else-if="indexData?.status === 'Unavailable'" class="surface-card p-5 border-amber-800/60 space-y-3">
      <div class="flex flex-wrap items-center gap-2.5">
        <EpistemicBadge info-class="Unavailable" :admiralty="formatSarStatus('SAR_GATE_ACTIVE', lang)" />
        <h2 class="text-sm font-semibold text-amber-200">
          {{
            lang === "ar"
              ? "ملاحظات السلة الحية غير متاحة حالياً للنقطة المحددة"
              : "Live Basket Observations Currently Unavailable for Selected Cell"
          }}
        </h2>
      </div>
      <p class="text-xs text-slateink-300 leading-relaxed">
        {{ stripBackticks(indexData.gate_note).replace("PENDING_LEGAL_COUNSEL", formatSarStatus("PENDING_LEGAL_COUNSEL", lang)) }}
      </p>
      <div class="flex flex-wrap items-center gap-2 pt-1 text-[11px]">
        <span class="rounded bg-graphite-850 border border-graphite-700 px-2.5 py-1 font-mono text-slateink-300">
          {{ lang === "ar" ? "سبب الحجب:" : "Reason:" }} {{ indexData.reason }}
        </span>
        <span class="rounded bg-amber-950/50 border border-amber-800/60 px-2.5 py-1 text-amber-200">
          SRC-021 (Tier 4): {{ formatSarStatus(config?.gates?.tier4_manual_sar_status, lang) }}
        </span>
        <span class="rounded bg-amber-950/50 border border-amber-800/60 px-2.5 py-1 text-amber-200">
          SRC-020 (Tier 3 Panel): {{ formatSarStatus(config?.gates?.tier3_panel_sar_status, lang) }}
        </span>
      </div>
    </div>

    <!-- Chart + Breakdown Table when Observed Data Exists -->
    <div v-else-if="indexData?.status === 'Available'" class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <div class="surface-card p-5">
        <h3 class="text-sm font-semibold mb-3">
          {{ lang === "ar" ? `مؤشر السلة النسبي (الوسيط = ${indexData.median_payable_bhd} د.ب)` : `Relative Basket Index (Median = ${indexData.median_payable_bhd} BHD)` }}
        </h3>
        <EChartBox :option="chartOption" height="260px" />
      </div>
      <div class="surface-card p-5 overflow-x-auto">
        <h3 class="text-sm font-semibold mb-3">
          {{ lang === "ar" ? "تفصيل التكلفة والرسوم عند الدفع (د.ب)" : "Checkout Cost & Fee Decomposition (BHD)" }}
        </h3>
        <table class="data-table">
          <thead>
            <tr>
              <th>{{ t.colPlatform }}</th>
              <th>{{ lang === "ar" ? "الفرعي" : "Subtotal" }}</th>
              <th>{{ lang === "ar" ? "التوصيل" : "Delivery" }}</th>
              <th>{{ lang === "ar" ? "الخدمة" : "Service" }}</th>
              <th>{{ lang === "ar" ? "الإجمالي المستحق" : "Total Payable" }}</th>
              <th>{{ lang === "ar" ? "الصافي" : "Net (excl. Cashback)" }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in indexData.breakdown" :key="row.platform_id">
              <td class="font-medium text-slateink-100 whitespace-nowrap">{{ formatPlatformName(row.platform_id, lang) }}</td>
              <td class="font-mono tabular-nums">{{ row.item_subtotal }}</td>
              <td class="font-mono tabular-nums">{{ row.delivery_fee }}</td>
              <td class="font-mono tabular-nums">{{ row.service_fee }}</td>
              <td class="font-mono font-semibold text-emerald-300 tabular-nums">{{ row.total_payable }}</td>
              <td class="font-mono text-slateink-300 tabular-nums">{{ row.effective_net_payable }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Fixed 10-Probe Bahrain Grid Reference with Filters & Click-to-Select -->
    <section class="surface-card p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-sm font-semibold text-slateink-100">
            {{ lang === "ar" ? "شبكة المراقبة الثابتة (١٠ نقاط مرجعية بالبحرين)" : "10-Probe Fixed Commercial Grid (Immutable 12+ Months)" }}
          </h2>
          <p class="text-[11px] text-slateink-400 mt-0.5">
            {{ lang === "ar" ? `عرض ${filteredProbes.length} من ${(config?.probes || []).length} · انقر أي صف لاختيار النقطة` : `Showing ${filteredProbes.length} of ${(config?.probes || []).length} · Click any row to select probe` }}
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <input
            v-model="probeSearch"
            type="text"
            :placeholder="t.searchPlaceholder"
            class="input-control !w-44"
          />
          <div class="w-44">
            <ModernSelect
              v-model="probeGovFilter"
              :options="probeGovSelectOptions"
              :icon="MapPin"
              size="sm"
              :min-menu-width="200"
            />
          </div>
          <div class="flex items-center gap-1">
            <button
              v-for="tr in ['ALL', 'HIGH_DENSITY', 'CONTROL']"
              :key="tr"
              type="button"
              :class="probeTierFilter === tr ? 'chip-active' : 'chip'"
              @click="probeTierFilter = tr"
            >
              {{ tr === "ALL" ? t.all : formatDensityTier(tr, lang) }}
            </button>
          </div>
        </div>
      </div>

      <div v-if="!filteredProbes.length" class="py-4 text-xs text-slateink-400">
        {{ t.noResults }}
      </div>
      <div v-else class="overflow-x-auto">
        <table class="data-table">
          <thead>
            <tr>
              <th>{{ t.colProbeId }}</th>
              <th>{{ t.colArea }}</th>
              <th>{{ t.colGovernorate }}</th>
              <th>{{ t.colBlock }}</th>
              <th>{{ t.colTier }}</th>
              <th>{{ t.colAnchor }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="p in filteredProbes"
              :key="p.probe_id"
              class="cursor-pointer"
              :class="selectedProbe === p.probe_id ? 'bg-emerald-950/35' : ''"
              @click="selectedProbe = p.probe_id"
            >
              <td class="font-mono text-sky-300 whitespace-nowrap">
                <span>{{ p.probe_id }}</span>
                <span
                  v-if="selectedProbe === p.probe_id"
                  class="ms-2 rounded bg-emerald-950 border border-emerald-700/70 px-1.5 py-0.5 text-[9px] text-emerald-300"
                >
                  {{ lang === "ar" ? "نشط" : "ACTIVE" }}
                </span>
              </td>
              <td class="text-slateink-100">{{ lang === "ar" ? p.area_name_ar : p.area_name_en }}</td>
              <td class="text-slateink-200 whitespace-nowrap">{{ formatGovernorate(p.governorate, lang) }}</td>
              <td class="font-mono tabular-nums">{{ p.block_no }}</td>
              <td class="whitespace-nowrap">
                <span
                  class="rounded px-2 py-0.5 text-[10px] font-medium border"
                  :class="p.density_tier === 'HIGH_DENSITY' ? 'bg-sky-950/60 border-sky-800/70 text-sky-300' : 'bg-graphite-850 border-graphite-700 text-slateink-300'"
                >
                  {{ formatDensityTier(p.density_tier, lang) }}
                </span>
              </td>
              <td class="text-slateink-300">{{ p.landmark_anchor }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { Clock, MapPin, ShoppingBasket, UserCheck } from "lucide-vue-next";
import {
  formatDensityTier,
  formatGovernorate,
  formatPlatformName,
  formatSarStatus,
  stripBackticks,
} from "~/composables/useFormatters";

const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();

const loadingCell = ref(true);
const config = ref<any>(null);
const indexData = ref<any>(null);
const selectedProbe = ref("PRB-BH-02");
const selectedSlot = ref("SLOT-WD-DINNER");
const selectedBasket = ref("BSK-SR-BURGER-1");
const selectedState = ref("existing_non_subscriber");
const previewSynthetic = ref(true);

const probeSearch = ref("");
const probeGovFilter = ref("");
const probeTierFilter = ref("ALL");

const activeProbeObj = computed(() =>
  (config.value?.probes || []).find((p: any) => p.probe_id === selectedProbe.value)
);
const activeBasketObj = computed(() =>
  (config.value?.baskets || []).find((b: any) => b.basket_id === selectedBasket.value)
);

const probeGovOptions = computed(() => {
  const set = new Set<string>();
  for (const p of config.value?.probes || []) {
    if (p.governorate) set.add(p.governorate);
  }
  return Array.from(set);
});

const probeSelectOptions = computed(() =>
  (config.value?.probes || []).map((p: any) => ({
    value: p.probe_id,
    label: lang.value === "ar" ? p.area_name_ar : p.area_name_en,
    badge: p.probe_id,
    badgeTone: (p.density_tier === "HIGH_DENSITY" ? "sky" : "neutral") as "sky" | "neutral",
    description: `${formatGovernorate(p.governorate, lang.value)} · ${lang.value === "ar" ? "مجمع" : "Block"} ${p.block_no} · ${formatDensityTier(p.density_tier, lang.value)}`,
  }))
);

const slotSelectOptions = computed(() =>
  (config.value?.time_slots || []).map((s: any) => ({
    value: s.slot_id,
    label: lang.value === "ar" ? s.name_ar : s.name_en,
    badge: s.regime,
    badgeTone: (s.regime === "RAMADAN" ? "violet" : "emerald") as "violet" | "emerald",
    description: `${s.local_time_ast} · ${s.days_spec || ""}`.trim(),
  }))
);

const basketSelectOptions = computed(() =>
  (config.value?.baskets || []).map((b: any) => ({
    value: b.basket_id,
    label: lang.value === "ar" ? b.name_ar : b.name_en,
    badge: b.category,
    badgeTone: (b.category === "Burgers" ? "amber" : "sky") as "amber" | "sky",
    description: b.specification,
  }))
);

const stateSelectOptions = computed(() => [
  {
    value: "existing_non_subscriber",
    label: t.value.existingNonSub,
    badge: "Base",
    badgeTone: "neutral" as const,
    description: lang.value === "ar" ? "بدون اشتراك أو خصم أول طلب" : "Standard checkout without membership perks",
  },
  {
    value: "subscriber",
    label: t.value.subscriberState,
    badge: "Pro",
    badgeTone: "emerald" as const,
    description: lang.value === "ar" ? "حساب مشترك فعال (غير مدمج)" : "Active paid membership tier (isolated cohort)",
  },
  {
    value: "new_user",
    label: t.value.newUserState,
    badge: "New",
    badgeTone: "sky" as const,
    description: lang.value === "ar" ? "حساب جديد بعروض الاستحواذ" : "First-order acquisition state (isolated cohort)",
  },
]);

const probeGovSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colGovernorate})` },
  ...probeGovOptions.value.map((gov) => ({
    value: gov,
    label: formatGovernorate(gov, lang.value),
  })),
]);

const filteredProbes = computed(() => {
  const q = probeSearch.value.trim().toLowerCase();
  return (config.value?.probes || []).filter((p: any) => {
    if (probeGovFilter.value && p.governorate !== probeGovFilter.value) return false;
    if (probeTierFilter.value !== "ALL" && p.density_tier !== probeTierFilter.value) return false;
    if (q) {
      const hay = `${p.probe_id} ${p.area_name_en} ${p.area_name_ar} ${p.block_no} ${p.landmark_anchor}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
});

const chartOption = computed(() => ({
  backgroundColor: "transparent",
  tooltip: { trigger: "axis" },
  xAxis: {
    type: "category",
    data: (indexData.value?.indices || []).map((x: any) => formatPlatformName(x.platform_id, lang.value)),
    axisLabel: { color: "#B8C1D1" },
  },
  yAxis: {
    type: "value",
    axisLabel: { color: "#B8C1D1" },
    splitLine: { lineStyle: { color: "#232A36" } },
  },
  series: [
    {
      type: "bar",
      barMaxWidth: 44,
      data: (indexData.value?.indices || []).map((x: any) => x.relative_index),
      itemStyle: { color: "#34D399", borderRadius: [4, 4, 0, 0] },
    },
  ],
}));

async function loadIndex() {
  loadingCell.value = true;
  try {
    const qs = new URLSearchParams({
      probe_id: selectedProbe.value,
      slot_id: selectedSlot.value,
      basket_id: selectedBasket.value,
      customer_state: selectedState.value,
      include_sandbox: previewSynthetic.value ? "true" : "false",
    });
    indexData.value = await apiFetch(`/baskets/index?${qs.toString()}`);
  } finally {
    loadingCell.value = false;
  }
}

onMounted(async () => {
  config.value = await apiFetch("/baskets/config");
  await loadIndex();
});

watch([selectedProbe, selectedSlot, selectedBasket, selectedState, previewSynthetic], loadIndex);
</script>
