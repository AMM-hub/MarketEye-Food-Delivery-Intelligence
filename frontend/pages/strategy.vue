<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4">
      <h1 class="text-xl font-semibold text-slateink-100">{{ t.navStrategy }} (M19)</h1>
      <p class="mt-1 text-xs text-slateink-400">{{ t.pageSubStrategy }}</p>
    </div>

    <!-- Platform Registry with Search, Status Chips & MVP Toggle -->
    <section class="surface-card p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "سجل المنصات المعتمد في البحرين" : "Verified Bahrain Platform Registry (2026-12-12)" }}
          </h2>
          <p class="text-[11px] font-mono text-slateink-400 mt-0.5">
            {{ t.showingPrefix }} {{ filteredPlatforms.length }} {{ t.ofWord }} {{ (data?.platforms || []).length }}
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <input v-model="platSearch" type="text" :placeholder="t.searchPlaceholder" class="input-control !w-44" />
          <div class="flex flex-wrap items-center gap-1">
            <button
              v-for="st in ['ALL', 'LIVE', 'PILOT_PENDING', 'NOT_LIVE_IN_BAHRAIN']"
              :key="st"
              type="button"
              :class="platStatusFilter === st ? 'chip-active' : 'chip'"
              @click="platStatusFilter = st"
            >
              {{ st === "ALL" ? t.all : formatPlatformStatus(st, lang) }}
            </button>
          </div>
          <label class="inline-flex items-center gap-1.5 text-xs text-slateink-300 cursor-pointer px-1">
            <input v-model="mvpOnly" type="checkbox" class="accent-emerald-500" />
            <span>{{ lang === "ar" ? "نطاق MVP فقط" : "In MVP Probes" }}</span>
          </label>
        </div>
      </div>

      <SkeletonBlock v-if="loading" :rows="4" row-height="18px" />
      <div v-else-if="!filteredPlatforms.length" class="py-4 text-xs text-slateink-400">{{ t.noResults }}</div>
      <div v-else class="overflow-x-auto">
        <table class="data-table">
          <thead>
            <tr>
              <th>{{ t.colPlatform }}</th>
              <th>{{ lang === "ar" ? "المجموعة المالكة" : "Parent / Group Link" }}</th>
              <th>{{ lang === "ar" ? "الحالة" : "Status" }}</th>
              <th>{{ lang === "ar" ? "بنقاط القياس" : "In MVP Probes" }}</th>
              <th>{{ lang === "ar" ? "ملاحظات" : "Notes" }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in filteredPlatforms" :key="p.platform_id">
              <td class="font-medium text-slateink-100 whitespace-nowrap">
                {{ p.name }} <span class="text-slateink-400">({{ p.name_ar }})</span>
              </td>
              <td class="font-mono text-sky-300 whitespace-nowrap">{{ p.parent_group_id }} · {{ p.parent_company }}</td>
              <td class="whitespace-nowrap">
                <span
                  class="rounded px-2 py-0.5 text-[11px] font-medium border"
                  :class="
                    p.status === 'LIVE'
                      ? 'bg-emerald-950/70 border-emerald-700/60 text-emerald-300'
                      : p.status === 'PILOT_PENDING'
                        ? 'bg-amber-950/70 border-amber-700/60 text-amber-300'
                        : 'bg-graphite-850 border-graphite-700 text-slateink-300'
                  "
                >
                  {{ formatPlatformStatus(p.status, lang) }}
                </span>
              </td>
              <td class="font-mono whitespace-nowrap">{{ p.in_mvp_probes ? (lang === "ar" ? "نعم" : "YES") : (lang === "ar" ? "لا" : "NO") }}</td>
              <td class="text-slateink-300">{{ p.notes }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Merchant Programs & Corporate Disclosures -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <section class="surface-card p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "برامج التجار وشراكات الدفع (KIQ-05)" : "Merchant Programs & Payment Partnerships (KIQ-05)" }}
          </h2>
          <div class="w-44">
            <ModernSelect
              v-model="progPlatform"
              :options="progPlatformSelectOptions"
              :icon="Building2"
              size="sm"
              :min-menu-width="200"
            />
          </div>
        </div>
        <div v-for="m in filteredPrograms" :key="m.program_id" class="surface-sub p-3.5 text-xs space-y-1.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="font-medium text-slateink-100">{{ lang === "ar" ? m.title_ar : m.title_en }}</span>
            <EpistemicBadge :info-class="m.information_class" :evidence-id="m.evidence_id" />
          </div>
          <p class="text-slateink-300">{{ m.terms_summary }}</p>
          <p class="font-mono text-[11px] text-slateink-400">
            {{ formatPlatformName(m.platform_id, lang) }} · Eligibility: {{ m.eligibility }} | Window: {{ m.start_date || "—" }} → {{ m.end_date || "Ongoing" }}
          </p>
        </div>
      </section>

      <section class="surface-card p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "الإفصاحات المالية (مقيدة بالنطاق الجغرافي)" : "Corporate Disclosures (Strictly Scope-Tagged)" }}
          </h2>
          <div class="flex items-center gap-1">
            <button
              v-for="sc in ['ALL', 'GROUP', 'BAHRAIN']"
              :key="sc"
              type="button"
              :class="scopeFilter === sc ? 'chip-active' : 'chip'"
              @click="scopeFilter = sc"
            >
              {{ sc === "ALL" ? t.all : sc }}
            </button>
          </div>
        </div>
        <div v-for="d in filteredDisclosures" :key="d.disclosure_id" class="surface-sub p-3.5 text-xs space-y-1.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="font-mono text-sky-300">{{ d.exchange }} · {{ d.period_label }} · Scope: {{ d.scope_level }}</span>
            <EpistemicBadge info-class="Verified" admiralty="A1" :evidence-id="d.evidence_id" />
          </div>
          <div class="font-semibold text-slateink-100">{{ d.metric_name }}: {{ d.metric_value }}</div>
          <p class="text-amber-300/90">{{ d.scope_caveat }}</p>
        </div>
      </section>
    </div>

    <!-- Weekly Subscription Comparison Matrix (M19) -->
    <section class="surface-card p-5 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="text-sm font-semibold">
          {{ lang === "ar" ? "مقارنة باقات الاشتراك الأسبوعية للمنصات (M19)" : "Weekly Platform Subscription Comparison (M19 · KIQ-02)" }}
        </h2>
        <div class="w-44">
          <ModernSelect
            v-model="subPlatform"
            :options="subPlatformSelectOptions"
            :icon="Building2"
            size="sm"
            :min-menu-width="200"
          />
        </div>
      </div>
      <div class="overflow-x-auto">
        <table class="data-table">
          <thead>
            <tr>
              <th>{{ lang === "ar" ? "الباقة" : "Plan" }}</th>
              <th>{{ t.colPlatform }}</th>
              <th>{{ lang === "ar" ? "السعر الشهري (د.ب)" : "Monthly Price (BHD)" }}</th>
              <th>{{ lang === "ar" ? "المزايا والإفصاحات" : "Benefits & Disclosures" }}</th>
              <th>{{ lang === "ar" ? "الفترة التجريبية" : "Trial / Eligibility" }}</th>
              <th>{{ t.colEvidence }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="s in filteredSubs" :key="s.plan_id">
              <td class="font-medium text-slateink-100 whitespace-nowrap">{{ s.plan_name }}</td>
              <td class="text-sky-300 whitespace-nowrap">{{ formatPlatformName(s.platform_id, lang) }}</td>
              <td class="font-mono text-amber-300 tabular-nums whitespace-nowrap">{{ s.monthly_price_bhd }}</td>
              <td class="text-slateink-200">{{ s.benefits_summary }}</td>
              <td class="text-slateink-400">{{ s.trial_offer || "—" }} · {{ s.eligibility_notes }}</td>
              <td>
                <EpistemicBadge :info-class="s.information_class" :evidence-id="s.evidence_id" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Regulatory Watch -->
    <section class="surface-card p-5 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="text-sm font-semibold">{{ lang === "ar" ? "الرصد التنظيمي في البحرين والخليج" : "GCC & Bahrain Regulatory Watch" }}</h2>
        <div class="w-40">
          <ModernSelect
            v-model="regCountry"
            :options="regCountrySelectOptions"
            :icon="Globe"
            size="sm"
            :min-menu-width="180"
          />
        </div>
      </div>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div v-for="r in filteredRegEvents" :key="r.reg_id" class="surface-sub p-3.5 text-xs space-y-1.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="font-mono font-semibold text-slateink-100">{{ r.country_code }} · {{ r.instrument_ref }}</span>
            <EpistemicBadge info-class="Verified" admiralty="A1" :evidence-id="r.evidence_id" />
          </div>
          <p class="text-slateink-300">{{ lang === "ar" ? r.summary_ar : r.summary_en }}</p>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { Building2, Globe } from "lucide-vue-next";
import { formatPlatformName, formatPlatformStatus } from "~/composables/useFormatters";

const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();

const loading = ref(true);
const data = ref<any>(null);

const platSearch = ref("");
const platStatusFilter = ref("ALL");
const mvpOnly = ref(false);
const progPlatform = ref("");
const scopeFilter = ref("ALL");
const subPlatform = ref("");
const regCountry = ref("");

const filteredPlatforms = computed(() => {
  const q = platSearch.value.trim().toLowerCase();
  return (data.value?.platforms || []).filter((p: any) => {
    if (platStatusFilter.value !== "ALL" && p.status !== platStatusFilter.value) return false;
    if (mvpOnly.value && !p.in_mvp_probes) return false;
    if (q && !`${p.name} ${p.name_ar} ${p.parent_company} ${p.notes}`.toLowerCase().includes(q)) return false;
    return true;
  });
});

const programPlatformOptions = computed(() => {
  const set = new Set<string>();
  for (const m of data.value?.merchant_programs || []) if (m.platform_id) set.add(m.platform_id);
  return Array.from(set);
});

const filteredPrograms = computed(() =>
  (data.value?.merchant_programs || []).filter((m: any) => !progPlatform.value || m.platform_id === progPlatform.value)
);

const filteredDisclosures = computed(() =>
  (data.value?.corporate_disclosures || []).filter((d: any) => {
    if (scopeFilter.value === "ALL") return true;
    return (d.scope_level || "").toUpperCase().includes(scopeFilter.value);
  })
);

const subPlatformOptions = computed(() => {
  const set = new Set<string>();
  for (const s of data.value?.subscriptions || []) if (s.platform_id) set.add(s.platform_id);
  return Array.from(set);
});

const filteredSubs = computed(() =>
  (data.value?.subscriptions || []).filter((s: any) => !subPlatform.value || s.platform_id === subPlatform.value)
);

const regCountryOptions = computed(() => {
  const set = new Set<string>();
  for (const r of data.value?.regulatory_events || []) if (r.country_code) set.add(r.country_code);
  return Array.from(set);
});

const filteredRegEvents = computed(() =>
  (data.value?.regulatory_events || []).filter((r: any) => !regCountry.value || r.country_code === regCountry.value)
);

const progPlatformSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colPlatform})` },
  ...programPlatformOptions.value.map((pid) => ({ value: pid, label: formatPlatformName(pid, lang.value) })),
]);

const subPlatformSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colPlatform})` },
  ...subPlatformOptions.value.map((pid) => ({ value: pid, label: formatPlatformName(pid, lang.value) })),
]);

const regCountrySelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (GCC)` },
  ...regCountryOptions.value.map((c) => ({ value: c, label: c })),
]);

onMounted(async () => {
  try {
    data.value = await apiFetch("/strategy/overview");
  } finally {
    loading.value = false;
  }
});
</script>
