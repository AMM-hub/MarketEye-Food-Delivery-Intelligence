<template>
  <div class="space-y-6">
    <!-- Header & Report Generation Toolbar -->
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="text-xl font-semibold tracking-tight text-slateink-100">
          {{ t.navOverview }}
        </h1>
        <p class="mt-1 text-xs text-slateink-400 flex flex-wrap items-center gap-2">
          <span>{{ t.pageSubOverview }}</span>
          <span class="rounded bg-emerald-950/60 border border-emerald-800/70 px-2 py-0.5 font-mono text-[11px] text-emerald-300">
            {{ overview?.active_slot_regime || "STANDARD" }}
          </span>
          <span class="rounded bg-graphite-850 border border-graphite-700 px-2 py-0.5 font-mono text-[11px] text-slateink-200">
            {{ formatOperatingMode(operatingMode, lang) }}
          </span>
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <div class="w-48">
          <ModernSelect
            v-model="reportType"
            :options="reportTypeOptions"
            :icon="FileText"
            size="sm"
            :min-menu-width="210"
          />
        </div>
        <button type="button" :disabled="generating" class="btn-primary h-8" @click="generateDailyReport">
          {{ generating ? "..." : t.generateDaily }}
        </button>
        <a
          v-if="latestReportId"
          :href="`${apiBase}/reports/${latestReportId}/pdf`"
          target="_blank"
          class="btn-secondary h-8"
        >
          {{ t.downloadPdf }}
        </a>
      </div>
    </div>

    <!-- Explicit Pipeline Failure Alert Banner -->
    <div
      v-if="overview?.collection_failures?.length"
      class="rounded-lg border border-rose-800/80 bg-rose-950/30 p-3.5 text-xs text-rose-200"
    >
      <p class="font-semibold">
        {{ lang === "ar" ? `إخفاقات الجمع المصرّح بها (${overview.collection_failures.length})` : `Collection Failure Visibility (${overview.collection_failures.length} logged blocker(s))` }}
      </p>
      <p class="mt-1 text-rose-300/90">
        {{ overview.collection_failures[0].source_id }} — {{ formatRunStatus(overview.collection_failures[0].run_status, lang) }}
        ({{ overview.collection_failures[0].error_message }})
      </p>
    </div>

    <!-- KPI Grid (Responsive 1 -> 2 -> 3 -> 5 cols + Loading Skeletons) -->
    <div v-if="!mobileExecView" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
      <template v-if="loading">
        <div v-for="n in 5" :key="n" class="surface-card p-4">
          <SkeletonBlock :rows="3" row-height="14px" />
        </div>
      </template>
      <template v-else>
        <div class="surface-card p-4">
          <p class="text-[11px] uppercase tracking-wider text-slateink-400">{{ t.activeKiqs }}</p>
          <p class="mt-2 font-mono text-2xl font-semibold text-slateink-100 tabular-nums">
            {{ overview?.kpis.kiqs_active_in_mode ?? "—" }}
          </p>
          <p class="mt-1 text-[11px] text-slateink-400">
            {{ lang === "ar" ? `النطاق الأولي: ${overview?.kpis.kiqs_in_mvp ?? 0}` : `MVP Scope: ${overview?.kpis.kiqs_in_mvp ?? 0}` }}
          </p>
        </div>
        <div class="surface-card p-4">
          <p class="text-[11px] uppercase tracking-wider text-slateink-400">{{ t.mvpPlatforms }}</p>
          <p class="mt-2 font-mono text-2xl font-semibold text-emerald-400 tabular-nums">
            {{ overview?.kpis.live_mvp_platforms ?? "—" }}
          </p>
          <p class="mt-1 text-[11px] text-slateink-400">
            {{ lang === "ar" ? "سويفت بايت · ديون داش · بيرل دروب · باي إكسبرس" : "SwiftBite · DuneDash · PearlDrop · BayExpress" }}
          </p>
        </div>
        <div class="surface-card p-4">
          <p class="text-[11px] uppercase tracking-wider text-slateink-400">{{ t.branchesSeeded }}</p>
          <p class="mt-2 font-mono text-2xl font-semibold text-slateink-100 tabular-nums">
            {{ overview?.kpis.canonical_branches_seeded ?? 0 }}
          </p>
          <p class="mt-1 text-[11px] text-slateink-400">Synthetic Demo Outlets</p>
        </div>
        <div class="surface-card p-4">
          <p class="text-[11px] uppercase tracking-wider text-slateink-400">{{ t.sarsApproved }}</p>
          <p class="mt-2 font-mono text-2xl font-semibold text-sky-300 tabular-nums">
            {{ overview?.kpis.sars_approved ?? 0 }} / {{ overview?.kpis.sars_total ?? 22 }}
          </p>
          <p class="mt-1 text-[11px] text-slateink-400">
            {{ lang === "ar" ? "بوابة اعتماد صارمة" : "Strict Legal SAR Gate" }}
          </p>
        </div>
        <div class="surface-card p-4">
          <p class="text-[11px] uppercase tracking-wider text-slateink-400">{{ t.alertUseful }}</p>
          <p class="mt-2 font-mono text-2xl font-semibold text-slateink-100 tabular-nums">
            {{
              overview?.kpis.alert_useful_pct !== null && overview?.kpis.alert_useful_pct !== undefined
                ? `${overview.kpis.alert_useful_pct}%`
                : formatInfoClass("Unavailable", lang)
            }}
          </p>
          <p class="mt-1 text-[11px] text-slateink-400">
            {{ lang === "ar" ? `الأصوات: ${overview?.kpis.alert_feedback_total ?? 0}` : `Votes: ${overview?.kpis.alert_feedback_total ?? 0}` }}
          </p>
        </div>
      </template>
    </div>

    <!-- Top Intelligence Developments -->
    <section class="surface-card p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-sm font-semibold text-slateink-100">{{ t.topDevelopments }}</h2>
          <p class="text-[11px] text-slateink-400 mt-0.5">
            {{ lang === "ar" ? "مرتبة حسب أولوية السؤال الذكي × الحداثة" : "Ranked by KIQ Priority × Novelty" }}
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-1.5">
          <button
            v-for="cls in ['ALL', 'Verified', 'Observed', 'Hypothesis']"
            :key="cls"
            type="button"
            :class="signalClassFilter === cls ? 'chip-active' : 'chip'"
            @click="signalClassFilter = cls"
          >
            {{ cls === "ALL" ? t.all : formatInfoClass(cls, lang) }}
          </button>
        </div>
      </div>

      <SkeletonBlock v-if="loading" :rows="4" row-height="20px" />
      <div v-else-if="!filteredSignals.length" class="py-4 text-xs text-slateink-400">
        {{ t.noResults }}
      </div>
      <div v-else class="space-y-3">
        <div
          v-for="sig in filteredSignals"
          :key="sig.signal_id"
          class="surface-sub p-4 flex flex-col gap-2"
        >
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex flex-wrap items-center gap-2 min-w-0">
              <span class="rounded bg-graphite-800 border border-graphite-700 px-2 py-0.5 font-mono text-[11px] text-amber-300 whitespace-nowrap shrink-0">
                {{ sig.kiq_id }}
              </span>
              <span class="font-medium text-sm text-slateink-100">
                {{ lang === "ar" ? sig.title_ar : sig.title_en }}
              </span>
            </div>
            <EpistemicBadge
              :info-class="sig.information_class"
              :admiralty="sig.confidence"
              :evidence-id="sig.evidence_ids?.[0]"
            />
          </div>
          <p class="text-xs leading-relaxed text-slateink-300">
            {{ lang === "ar" ? sig.summary_ar : sig.summary_en }}
          </p>
        </div>
      </div>
    </section>

    <!-- Generated Report Preview + Delivery Channel Guard -->
    <div v-if="generatedReport" class="surface-card p-5 space-y-3 border-emerald-800/60">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h3 class="text-sm font-semibold text-emerald-300">
          {{ lang === "ar" ? generatedReport.title_ar : generatedReport.title_en }}
        </h3>
        <span class="font-mono text-xs px-2 py-0.5 rounded bg-emerald-950 border border-emerald-700/70 text-emerald-300">
          {{ lang === "ar" ? "المدقق:" : "Citation Validator:" }}
          {{ generatedReport.validator_passed ? (lang === "ar" ? "اجتاز" : "PASSED") : (lang === "ar" ? "مرفوض" : "REJECTED") }}
        </span>
      </div>
      <p class="text-xs text-slateink-300">
        {{ generatedReport.report_json?.collection_health_summary }}
      </p>
      <div class="flex flex-wrap items-center gap-2 pt-2 border-t border-graphite-800">
        <div class="w-48">
          <ModernSelect
            v-model="deliveryChannel"
            :options="deliveryChannelOptions"
            :icon="Send"
            size="sm"
            :min-menu-width="210"
          />
        </div>
        <input v-model="deliveryRecipient" type="text" class="input-control !w-52 !h-8" />
        <label class="inline-flex items-center gap-1.5 text-xs text-slateink-300 cursor-pointer px-2">
          <input v-model="deliveryOptIn" type="checkbox" class="rounded border-graphite-700 bg-graphite-850 accent-emerald-500" />
          <span>{{ lang === "ar" ? "موافقة موثقة" : "Opt-in Verified" }}</span>
        </label>
        <button type="button" class="btn-sky h-9" @click="sendReportDelivery">
          {{ lang === "ar" ? "إرسال التقرير" : "Dispatch Delivery" }}
        </button>
        <span v-if="deliveryResult" class="font-mono text-xs text-amber-300">
          {{ deliveryResult.status }} — {{ deliveryResult.detail }}
        </span>
      </div>
    </div>

    <!-- Point-in-Time Historical Market Reconstructor -->
    <section v-if="!mobileExecView" class="surface-card p-5 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h2 class="text-sm font-semibold text-slateink-100">
          {{ lang === "ar" ? "إعادة بناء حالة السوق تاريخياً" : "Point-in-Time Market Reconstruction (Append-Only History)" }}
        </h2>
        <div class="flex items-center gap-2">
          <input v-model="historyDate" type="date" class="input-control !w-40" />
          <button type="button" class="btn-sky h-9 whitespace-nowrap" @click="loadHistorySnapshot">
            {{ lang === "ar" ? "استرجاع التاريخ" : "Reconstruct As-Of Date" }}
          </button>
        </div>
      </div>

      <div v-if="historySnapshot" class="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
        <div class="surface-sub p-3">
          <p class="text-[10px] uppercase text-slateink-400">{{ lang === "ar" ? "المنصات المتتبعة" : "Platforms Tracked" }}</p>
          <p class="mt-1 font-mono text-lg font-semibold text-slateink-100">{{ historySnapshot.platforms_active_state.length }}</p>
        </div>
        <div class="surface-sub p-3">
          <p class="text-[10px] uppercase text-slateink-400">{{ lang === "ar" ? "الفروع المرجعية" : "Branches" }}</p>
          <p class="mt-1 font-mono text-lg font-semibold text-emerald-300">{{ historySnapshot.counts_as_of.branches }}</p>
        </div>
        <div class="surface-sub p-3">
          <p class="text-[10px] uppercase text-slateink-400">{{ lang === "ar" ? "العروض النشطة" : "Active Promos" }}</p>
          <p class="mt-1 font-mono text-lg font-semibold text-sky-300">{{ historySnapshot.counts_as_of.active_promotions }}</p>
        </div>
        <div class="surface-sub p-3">
          <p class="text-[10px] uppercase text-slateink-400">{{ lang === "ar" ? "سجلات الأدلة" : "Evidence Records" }}</p>
          <p class="mt-1 font-mono text-lg font-semibold text-amber-300">{{ historySnapshot.counts_as_of.evidence_records }}</p>
        </div>
      </div>
    </section>

    <!-- Active KIQs Table with Search + Cadence + Scope Filters -->
    <section v-if="!mobileExecView" class="surface-card p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-sm font-semibold text-slateink-100">
            {{ t.activeKiqs }} ({{ formatOperatingMode(operatingMode, lang) }})
          </h2>
          <p class="text-[11px] text-slateink-400 mt-0.5 font-mono">
            {{ t.showingPrefix }} {{ filteredKiqs.length }} {{ t.ofWord }} {{ kiqs.length }}
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <input
            v-model="kiqSearch"
            type="text"
            :placeholder="t.searchPlaceholder"
            class="input-control !w-48"
          />
          <div class="w-44">
            <ModernSelect
              v-model="kiqCadence"
              :options="cadenceSelectOptions"
              :icon="CalendarClock"
              size="sm"
              :min-menu-width="200"
            />
          </div>
          <div class="flex items-center gap-1">
            <button
              v-for="sc in ['ALL', 'MVP', 'EXP']"
              :key="sc"
              type="button"
              :class="kiqScope === sc ? 'chip-active' : 'chip'"
              @click="kiqScope = sc"
            >
              {{ sc === "ALL" ? t.all : sc === "MVP" ? "MVP" : "EXP / ADV" }}
            </button>
          </div>
        </div>
      </div>

      <SkeletonBlock v-if="loading" :rows="5" row-height="18px" />
      <div v-else-if="!filteredKiqs.length" class="py-4 text-xs text-slateink-400">
        {{ t.noResults }}
      </div>
      <div v-else class="overflow-x-auto">
        <table class="data-table">
          <thead>
            <tr>
              <th>KIQ</th>
              <th>{{ lang === "ar" ? "السؤال الذكي" : "Question" }}</th>
              <th>{{ lang === "ar" ? "القرار المدعوم" : "Decision" }}</th>
              <th>{{ lang === "ar" ? "الدورية" : "Cadence" }}</th>
              <th>{{ lang === "ar" ? "النطاق" : "Scope" }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="k in filteredKiqs" :key="k.kiq_id">
              <td class="font-mono text-sky-300 whitespace-nowrap">{{ k.kiq_id }}</td>
              <td class="text-slateink-200 max-w-md">{{ lang === "ar" ? k.question_ar : k.question_en }}</td>
              <td class="text-slateink-300">{{ k.decision_informed }}</td>
              <td class="font-mono text-slateink-400 whitespace-nowrap">{{ k.cadence }}</td>
              <td class="whitespace-nowrap">
                <span
                  class="rounded px-2 py-0.5 font-mono text-[10px] border"
                  :class="k.in_mvp ? 'bg-emerald-950/70 border-emerald-700/60 text-emerald-300' : 'bg-graphite-850 border-graphite-700 text-slateink-400'"
                >
                  {{ k.in_mvp ? "MVP" : "EXP / ADV" }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { CalendarClock, FileText, Send } from "lucide-vue-next";
import { formatInfoClass, formatOperatingMode, formatRunStatus } from "~/composables/useFormatters";

const { operatingMode, mobileExecView } = useWorkspace();
const { t, lang } = useI18nBilingual();
const { apiFetch, apiBase } = useApi();
const { notify } = useToast();

const loading = ref(true);
const overview = ref<any>(null);
const kiqs = ref<any[]>([]);
const generating = ref(false);
const generatedReport = ref<any>(null);
const reportType = ref("DAILY");
const deliveryChannel = ref("EMAIL");
const deliveryRecipient = ref("exec@marketeye.bh");
const deliveryOptIn = ref(false);
const deliveryResult = ref<any>(null);
const historyDate = ref("2026-12-12");
const historySnapshot = ref<any>(null);

const signalClassFilter = ref("ALL");
const kiqSearch = ref("");
const kiqCadence = ref("");
const kiqScope = ref("ALL");

const latestReportId = computed(
  () => generatedReport.value?.report_id || overview.value?.latest_report_id || null
);

const filteredSignals = computed(() => {
  const list = overview.value?.top_signals || [];
  if (signalClassFilter.value === "ALL") return list;
  return list.filter((s: any) => s.information_class === signalClassFilter.value);
});

const cadenceOptions = computed(() => {
  const set = new Set<string>();
  for (const k of kiqs.value) {
    if (k.cadence) set.add(k.cadence);
  }
  return Array.from(set).sort();
});

const reportTypeOptions = computed(() => [
  { value: "DAILY", label: lang.value === "ar" ? "يومي (08:00 AST)" : "DAILY (08:00 AST)", badge: "D", badgeTone: "emerald" as const },
  { value: "WEEKLY", label: lang.value === "ar" ? "أسبوعي (الأحد)" : "WEEKLY (Sunday)", badge: "W", badgeTone: "sky" as const },
  { value: "MONTHLY", label: lang.value === "ar" ? "شهري" : "MONTHLY", badge: "M", badgeTone: "amber" as const },
  { value: "QUARTERLY", label: lang.value === "ar" ? "ربع سنوي" : "QUARTERLY", badge: "Q", badgeTone: "violet" as const },
]);

const deliveryChannelOptions = [
  { value: "EMAIL", label: "Email" },
  { value: "WHATSAPP_BUSINESS", label: "WhatsApp Business" },
];

const cadenceSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (Cadence)` },
  ...cadenceOptions.value.map((cad) => ({ value: cad, label: cad })),
]);

const filteredKiqs = computed(() => {
  const q = kiqSearch.value.trim().toLowerCase();
  return kiqs.value.filter((k) => {
    if (kiqScope.value === "MVP" && !k.in_mvp) return false;
    if (kiqScope.value === "EXP" && k.in_mvp) return false;
    if (kiqCadence.value && k.cadence !== kiqCadence.value) return false;
    if (q) {
      const hay = `${k.kiq_id} ${k.question_en} ${k.question_ar} ${k.decision_informed}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
});

async function loadData() {
  loading.value = true;
  try {
    const [ov, kList] = await Promise.all([
      apiFetch<any>("/overview"),
      apiFetch<any[]>("/kiqs"),
    ]);
    overview.value = ov;
    kiqs.value = kList;
  } catch (err: any) {
    notify(err?.data?.detail || "Failed to load overview data", "error");
  } finally {
    loading.value = false;
  }
}

async function generateDailyReport() {
  generating.value = true;
  try {
    generatedReport.value = await apiFetch("/reports/generate", {
      method: "POST",
      body: { report_type: reportType.value, tenant_id: "TENANT-MODE-C" },
    });
    notify(lang.value === "ar" ? "تم توليد التقرير بنجاح" : "Intelligence brief generated", "success");
    await loadData();
  } catch (err: any) {
    notify(err?.data?.detail || "Report generation failed", "error");
  } finally {
    generating.value = false;
  }
}

async function sendReportDelivery() {
  if (!latestReportId.value) return;
  try {
    deliveryResult.value = await apiFetch(`/reports/${latestReportId.value}/deliver`, {
      method: "POST",
      body: {
        channel: deliveryChannel.value,
        recipient_ref: deliveryRecipient.value,
        opt_in_verified: deliveryOptIn.value,
      },
    });
    notify(`Delivery status: ${deliveryResult.value.status}`, "info");
  } catch (err: any) {
    notify(err?.data?.detail || "Delivery check failed", "error");
  }
}

async function loadHistorySnapshot() {
  try {
    historySnapshot.value = await apiFetch(`/governance/history/snapshot?as_of=${historyDate.value}`);
  } catch (err: any) {
    notify(err?.data?.detail || "Unable to load history snapshot", "error");
  }
}

watch(operatingMode, loadData);
onMounted(loadData);
</script>
