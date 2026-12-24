<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-xl font-semibold text-slateink-100">{{ t.navEvidence }}</h1>
        <p class="mt-1 text-xs text-slateink-400">{{ t.pageSubEvidence }}</p>
      </div>
      <div class="flex flex-wrap gap-2">
        <button type="button" :disabled="syncing" class="btn-primary h-9" @click="runApprovedFeeds">
          {{ syncing ? "..." : (lang === "ar" ? "تشغيل مزامنة المستوى الثاني (خاضعة لبوابة الموافقة)" : "Run Tier-2 Sync (SAR-gated)") }}
        </button>
        <button type="button" :disabled="syncing" class="btn-sky h-9" @click="runSync">
          {{ syncing ? "..." : t.syncOpenData }}
        </button>
      </div>
    </div>

    <!-- M14 Gate Card + Custodian Gate Card -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <div class="surface-card p-5 space-y-2.5">
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">{{ lang === "ar" ? "بوابة تقدير حجم الطلبات M14" : "M14 Order Volume Estimation Gate" }}</h2>
          <EpistemicBadge :info-class="m14Status?.information_class || 'Unavailable'" />
        </div>
        <p class="text-xs text-slateink-200">{{ m14Status?.message }}</p>
        <div v-if="m14Status?.unmet_thresholds?.length" class="flex flex-wrap gap-1.5 pt-1">
          <span
            v-for="th in m14Status.unmet_thresholds"
            :key="th"
            class="rounded bg-graphite-850 border border-graphite-700 px-2 py-0.5 text-[11px] text-slateink-300"
          >
            {{ formatThresholdCode(th, lang) }}
          </span>
        </div>
      </div>

      <div class="surface-card p-5 space-y-2.5">
        <h2 class="text-sm font-semibold">{{ lang === "ar" ? "أمين البيانات المستقل (قانون ٣١/٢٠١٨)" : "Independent Merchant Custodian (Law 31/2018)" }}</h2>
        <p class="text-xs text-slateink-300">
          {{ lang === "ar" ? "الضوابط:" : "Safeguards:" }}
          ≥ {{ custodian?.law_31_2018_safeguards?.min_cr_groups_per_cell ?? 5 }} CR groups/cell ·
          ≤ {{ (custodian?.law_31_2018_safeguards?.max_single_group_share || 0.35) * 100 }}% single share ·
          ≥ {{ custodian?.law_31_2018_safeguards?.min_lag_days ?? 30 }}d historical lag
        </p>
        <p class="font-mono text-xs text-slateink-400">
          {{ lang === "ar" ? "المجاميع المفرج عنها:" : "Released anonymized aggregates:" }} {{ custodian?.items?.length ?? 0 }}
        </p>
      </div>
    </div>

    <!-- 5-Gold-Dataset Evaluation + Hash Chain & Kill Criteria -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <div class="surface-card p-5 space-y-2.5">
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? `مجموعة اختبارات الذهب (${goldEval?.total_gold_records ?? 1400} سجل)` : `5 Gold Datasets Benchmark Suite (${goldEval?.total_gold_records ?? 1400} Records)` }}
          </h2>
          <span
            v-if="goldEval"
            class="rounded px-2 py-0.5 font-mono text-[11px] border"
            :class="goldEval.all_benchmarks_passed ? 'bg-emerald-950/60 border-emerald-700/70 text-emerald-300' : 'bg-amber-950/60 border-amber-700/70 text-amber-300'"
          >
            {{ goldEval.all_benchmarks_passed ? (lang === "ar" ? "اجتاز جميع المعايير" : "ALL 5 BENCHMARKS PASSED") : "CHECK STATUS" }}
          </span>
        </div>
        <p class="text-[11px] text-slateink-400">
          {{ lang === "ar" ? "اختبارات انحدار على بيانات مُولّدة ذاتياً — ليست مقياس دقة سوقية." : "Regression tests on self-generated data — not a market-accuracy metric." }}
        </p>
        <SkeletonBlock v-if="loading" :rows="4" row-height="14px" />
        <div v-else-if="goldEval" class="font-mono text-[11px] text-slateink-300 space-y-1">
          <p>Entity Pairs ({{ goldEval.datasets.entity_pairs.count }}): Precision {{ goldEval.datasets.entity_pairs.precision }} · Recall {{ goldEval.datasets.entity_pairs.recall }} (FP={{ goldEval.datasets.entity_pairs.auto_merge_fp }})</p>
          <p>Product Pairs ({{ goldEval.datasets.product_matches.count }}): Precision {{ goldEval.datasets.product_matches.precision }} · Recall {{ goldEval.datasets.product_matches.recall }} (FP={{ goldEval.datasets.product_matches.auto_match_fp }})</p>
          <p>Promo Classifier ({{ goldEval.datasets.promo_classes.count }}): Macro F1 {{ goldEval.datasets.promo_classes.macro_f1 }}</p>
          <p>Ownership Gate ({{ goldEval.datasets.ownership_links.count }}): {{ goldEval.datasets.ownership_links.false_verified_allowed }} False Verified</p>
          <p>Analyst Q&amp;A ({{ goldEval.datasets.analyst_qa.count }}): {{ goldEval.datasets.analyst_qa.unsupported_claims }} Unsupported · Citation {{ goldEval.datasets.analyst_qa.citation_accuracy }}</p>
        </div>
      </div>

      <div class="surface-card p-5 space-y-2.5">
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "معايير الإلغاء وسلسلة التدقيق التشفيرية" : "Kill Criteria & Cryptographic Audit Chain" }}
          </h2>
          <span
            v-if="loading"
            class="rounded bg-graphite-850 border border-graphite-700 px-2 py-0.5 font-mono text-[11px] text-slateink-400"
          >
            {{ t.verifyingChain }}
          </span>
          <span
            v-else-if="auditChain"
            class="rounded px-2 py-0.5 font-mono text-[11px] border"
            :class="auditChain.chain_valid ? 'bg-emerald-950/60 border-emerald-700/70 text-emerald-300' : 'bg-rose-950/60 border-rose-700/70 text-rose-300'"
          >
            {{ auditChain.chain_valid ? `${t.chainValid} (${auditChain.entries_verified})` : t.tamperAlert }}
          </span>
        </div>
        <SkeletonBlock v-if="loading" :rows="4" row-height="14px" />
        <div v-else-if="killCriteria" class="font-mono text-[11px] text-slateink-300 space-y-1">
          <p>Collection Success Rate: {{ killCriteria.mvp_success_criteria.collection_success_pct ?? "N/A" }}% (Target ≥ 95%)</p>
          <p>Decisions Acted On: {{ killCriteria.mvp_success_criteria.decisions_acted_on }} (Target ≥ 3)</p>
          <p>Compliance Incidents: {{ killCriteria.mvp_success_criteria.compliance_incidents }}</p>
          <p>Flagged / Killed Sources: {{ killCriteria.kill_triggers.sources_flagged.length }}</p>
        </div>
      </div>
    </div>

    <!-- PDPL 72-Hour Incident Response Register -->
    <section class="surface-card p-5 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="text-sm font-semibold">
          {{ lang === "ar" ? "سجل حوادث قانون حماية البيانات الشخصية (مهلة ٧٢ ساعة)" : "PDPL Law No. 30/2018 Incident Response & 72-Hour Notification Register" }}
        </h2>
        <button type="button" class="btn-danger h-8" @click="logDrillIncident">
          {{ lang === "ar" ? "تسجيل تمرين امتثال" : "Log Compliance Drill Incident" }}
        </button>
      </div>
      <div v-if="!incidents.length" class="text-xs text-slateink-400">
        {{ lang === "ar" ? "صفر حوادث أمنية أو متعلقة بحماية البيانات." : "Zero open security or PDPL incidents recorded." }}
      </div>
      <div v-else class="space-y-2">
        <div v-for="inc in incidents" :key="inc.incident_id" class="surface-sub p-3 text-xs flex flex-wrap justify-between gap-2">
          <div>
            <span class="font-mono text-rose-300">[{{ inc.severity }} · {{ inc.incident_type }}]</span>
            <span class="ms-2 font-medium text-slateink-100">{{ inc.title }}</span>
            <p class="text-slateink-400 mt-0.5">{{ inc.summary }}</p>
          </div>
          <div class="font-mono text-[11px] text-amber-300">
            Owner: {{ inc.owner_name }} · {{ inc.personal_data_affected ? `PDPA 72h Due: ${formatShortDate(inc.pdpa_72h_deadline_utc)}` : "No PII Affected" }}
          </div>
        </div>
      </div>
    </section>

    <!-- Collection Run Logs with Status Filter -->
    <section class="surface-card p-5 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h2 class="text-sm font-semibold">{{ lang === "ar" ? "سجل تشغيل جامعات البيانات" : "Collection Run Audit Log" }}</h2>
        <div class="flex items-center gap-1">
          <button
            v-for="st in ['ALL', 'SUCCEEDED', 'FAILED']"
            :key="st"
            type="button"
            :class="runFilter === st ? 'chip-active' : 'chip'"
            @click="runFilter = st"
          >
            {{ st === "ALL" ? t.all : st === "SUCCEEDED" ? (lang === "ar" ? "ناجحة" : "Succeeded") : (lang === "ar" ? "فاشلة" : "Failed / Blocked") }}
          </button>
        </div>
      </div>
      <div v-if="!filteredRuns.length" class="text-xs text-slateink-400 py-2">
        {{ runs.length ? t.noResults : `No collection runs recorded yet. Trigger "${t.syncOpenData}" above.` }}
      </div>
      <div v-else class="overflow-x-auto">
        <table class="data-table">
          <thead>
            <tr>
              <th>{{ lang === "ar" ? "المصدر" : "Source" }}</th>
              <th>{{ lang === "ar" ? "حالة التشغيل" : "Run Status" }}</th>
              <th>{{ lang === "ar" ? "السجلات" : "Ingested" }}</th>
              <th>{{ lang === "ar" ? "التغييرات" : "Changes" }}</th>
              <th>{{ lang === "ar" ? "ملاحظات / عوائق" : "Error / Blocker" }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in filteredRuns" :key="r.run_id">
              <td class="font-mono whitespace-nowrap">{{ r.source_id }}</td>
              <td class="whitespace-nowrap" :class="r.run_status.startsWith('SUCCEEDED') ? 'text-emerald-300' : 'text-rose-300'">
                {{ formatRunStatus(r.run_status, lang) }}
              </td>
              <td class="font-mono tabular-nums">{{ r.records_ingested }}</td>
              <td class="font-mono tabular-nums">{{ r.changes_detected }}</td>
              <td class="text-slateink-400">{{ r.error_message || "—" }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- All 22 Source Approval Records with Tier, Status & Search Filters -->
    <section class="surface-card p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "سجلات اعتماد المصادر (SAR-001 إلى SAR-022)" : "Source Approval Records (SAR-001 to SAR-022)" }}
          </h2>
          <p class="text-[11px] font-mono text-slateink-400 mt-0.5">
            {{ t.showingPrefix }} {{ filteredSars.length }} {{ t.ofWord }} {{ sars.length }}
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <input v-model="sarSearch" type="text" :placeholder="t.searchPlaceholder" class="input-control !w-44" />
          <div class="flex items-center gap-1">
            <button
              v-for="tr in [0, 1, 2, 3, 4]"
              :key="tr"
              type="button"
              :class="sarTier === tr ? 'chip-active' : 'chip'"
              @click="sarTier = tr"
            >
              {{ tr === 0 ? t.all : `T${tr}` }}
            </button>
          </div>
          <div class="w-56">
            <ModernSelect
              v-model="sarStatusFilter"
              :options="sarStatusSelectOptions"
              :icon="ShieldCheck"
              searchable
              size="sm"
              :min-menu-width="260"
            />
          </div>
        </div>
      </div>

      <SkeletonBlock v-if="loading" :rows="6" row-height="18px" />
      <div v-else-if="!filteredSars.length" class="py-4 text-xs text-slateink-400 text-center">
        {{ t.noResults }}
      </div>
      <div v-else class="overflow-x-auto">
        <table class="data-table">
          <thead>
            <tr>
              <th>{{ t.colSarSource }}</th>
              <th>{{ t.colName }}</th>
              <th>{{ t.colTier }}</th>
              <th>{{ t.colRating }}</th>
              <th>{{ t.colGateStatus }}</th>
              <th>{{ t.colLegalBasis }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="s in filteredSars" :key="s.sar_id">
              <td class="font-mono text-sky-300 whitespace-nowrap">{{ s.sar_id }} · {{ s.source_id }}</td>
              <td class="text-slateink-100">{{ s.source_name }}</td>
              <td class="font-mono whitespace-nowrap">T{{ s.tier }}</td>
              <td class="font-mono whitespace-nowrap">{{ s.reliability_rating }}</td>
              <td class="whitespace-nowrap">
                <span
                  class="rounded px-2 py-0.5 text-[11px] font-medium border"
                  :class="
                    s.status === 'APPROVED_FOR_PROD'
                      ? 'bg-emerald-950/70 border-emerald-700/60 text-emerald-300'
                      : s.status === 'SUSPENDED_OR_KILLED' || s.status === 'RESTRICTED_SESSION_ONLY'
                        ? 'bg-rose-950/70 border-rose-700/60 text-rose-300'
                        : 'bg-amber-950/70 border-amber-700/60 text-amber-300'
                  "
                >
                  {{ formatSarStatus(s.status, lang) }}
                </span>
              </td>
              <td class="text-slateink-300">{{ s.legal_basis }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ShieldCheck } from "lucide-vue-next";
import {
  formatRunStatus,
  formatSarStatus,
  formatShortDate,
  formatThresholdCode,
} from "~/composables/useFormatters";

const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();
const { notify } = useToast();

const loading = ref(true);
const sars = ref<any[]>([]);
const runs = ref<any[]>([]);
const custodian = ref<any>(null);
const m14Status = ref<any>(null);
const goldEval = ref<any>(null);
const killCriteria = ref<any>(null);
const auditChain = ref<any>(null);
const incidents = ref<any[]>([]);
const syncing = ref(false);

const runFilter = ref("ALL");
const sarSearch = ref("");
const sarTier = ref(0);
const sarStatusFilter = ref("");

const filteredRuns = computed(() => {
  if (runFilter.value === "ALL") return runs.value;
  if (runFilter.value === "SUCCEEDED") return runs.value.filter((r) => r.run_status?.startsWith("SUCCEEDED"));
  return runs.value.filter((r) => !r.run_status?.startsWith("SUCCEEDED"));
});

const sarStatusOptions = computed(() => {
  const set = new Set<string>();
  for (const s of sars.value) if (s.status) set.add(s.status);
  return Array.from(set).sort();
});

const sarStatusSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colGateStatus})` },
  ...sarStatusOptions.value.map((st) => ({
    value: st,
    label: formatSarStatus(st, lang.value),
    badgeTone: (st === "APPROVED_FOR_PROD" ? "emerald" : st === "SUSPENDED_OR_KILLED" ? "amber" : "neutral") as "emerald" | "amber" | "neutral",
  })),
]);

const filteredSars = computed(() => {
  const q = sarSearch.value.trim().toLowerCase();
  return sars.value.filter((s) => {
    if (sarTier.value && s.tier !== sarTier.value) return false;
    if (sarStatusFilter.value && s.status !== sarStatusFilter.value) return false;
    if (q) {
      const hay = `${s.sar_id} ${s.source_id} ${s.source_name} ${s.legal_basis}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
});

async function loadAll() {
  loading.value = true;
  try {
    const [sarList, runList, cust, m14, ge, kc, ac, inc] = await Promise.all([
      apiFetch<any[]>("/evidence/sources"),
      apiFetch<any[]>("/evidence/runs"),
      apiFetch<any>("/evidence/custodian-aggregates"),
      apiFetch<any>("/evidence/order-estimation/status"),
      apiFetch<any>("/governance/gold-eval"),
      apiFetch<any>("/governance/kill-criteria"),
      apiFetch<any>("/governance/audit-logs/verify"),
      apiFetch<any[]>("/governance/incidents"),
    ]);
    sars.value = sarList;
    runs.value = runList;
    custodian.value = cust;
    m14Status.value = m14;
    goldEval.value = ge;
    killCriteria.value = kc;
    auditChain.value = ac;
    incidents.value = inc;
  } finally {
    loading.value = false;
  }
}

async function runApprovedFeeds() {
  syncing.value = true;
  try {
    const res = await apiFetch<any>("/evidence/sync/approved-feeds", { method: "POST" });
    notify(`Executed ${res.executed_count} Tier-2 feeds`, "success");
    await loadAll();
  } catch (err: any) {
    notify(err?.data?.detail || "Feed execution failed", "error");
  } finally {
    syncing.value = false;
  }
}

async function logDrillIncident() {
  try {
    await apiFetch("/governance/incidents", {
      method: "POST",
      body: {
        title: "Scheduled PDPL Tabletop Drill Verification",
        severity: "LOW",
        incident_type: "COMPLIANCE_ALERT",
        owner_name: "DPO Bahrain",
        personal_data_affected: false,
        summary: "Quarterly PDPL 72-hour readiness tabletop check.",
      },
    });
    notify("Compliance drill incident logged", "info");
    await loadAll();
  } catch (err: any) {
    notify(err?.data?.detail || "Failed to log drill", "error");
  }
}

async function runSync() {
  syncing.value = true;
  try {
    const res = await apiFetch<any>("/evidence/sync/bahrain-open-data?limit=50", { method: "POST" });
    notify(`Open Data sync: ${res.records_ingested} records`, "success");
    await loadAll();
  } catch (err: any) {
    notify(err?.data?.detail || "Open Data sync failed", "error");
  } finally {
    syncing.value = false;
  }
}

onMounted(loadAll);
</script>
