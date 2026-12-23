<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4">
      <h1 class="text-xl font-semibold text-slateink-100">{{ t.navIntelligence }} (M10–M18)</h1>
      <p class="mt-1 text-xs text-slateink-400">{{ t.pageSubIntelligence }}</p>
    </div>

    <!-- M11 Temporal Baseline Gate & M12 Weak Signals -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <div class="surface-card p-5 space-y-2">
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">{{ lang === "ar" ? "جاهزية خط الأساس الزمني M11" : "M11 Temporal Baseline Readiness" }}</h2>
          <EpistemicBadge :info-class="temporal?.information_class || 'Unavailable'" />
        </div>
        <p class="text-xs text-slateink-200">{{ temporal?.message }}</p>
        <p class="font-mono text-[11px] text-slateink-400">
          Observed span: {{ temporal?.history_days ?? 0 }} / {{ temporal?.required_days ?? 180 }} days · Snapshots: {{ temporal?.snapshot_count ?? 0 }}
        </p>
      </div>

      <div class="surface-card p-5 space-y-2">
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">{{ lang === "ar" ? "مرشح الضوضاء للإشارات الضعيفة M12" : "M12 Weak Signal Noise Filter" }}</h2>
          <span class="font-mono text-xs text-slateink-400">Requires ≥ 2 Independent Tiers</span>
        </div>
        <p class="text-xs text-slateink-300">
          Emitted Multi-Source Signals: <span class="font-mono text-emerald-300">{{ weakSignals?.emitted_signals_count ?? 0 }}</span> ·
          Suppressed Single-Source Noise: <span class="font-mono text-amber-300">{{ weakSignals?.suppressed_single_source_noise ?? 0 }}</span>
        </p>
      </div>
    </div>

    <!-- M16 Bilingual Gulf Arabic & English Customer Sentiment Analyzer -->
    <section class="surface-card p-5 space-y-3">
      <h2 class="text-sm font-semibold">
        {{ lang === "ar" ? "محلل مشاعر العملاء ثنائي اللغة وتحديد السبب الجذري M16" : "M16 Bilingual Customer Feedback & Root-Cause Analyzer (KIQ-10 · KIQ-B05)" }}
      </h2>
      <textarea
        v-model="feedbackText"
        rows="2"
        class="w-full rounded-md border border-graphite-700 bg-graphite-850 p-2.5 text-xs text-slateink-100 focus:border-emerald-500 focus:outline-none"
      />
      <button type="button" class="btn-primary h-9" @click="analyzeSentiment">
        {{ lang === "ar" ? "تحليل المواضيع (الأسطول مقابل المطبخ)" : "Analyze Topics & Fleet vs Kitchen Split" }}
      </button>
      <div v-if="sentimentRes" class="surface-sub p-3.5 text-xs space-y-1.5">
        <div class="flex flex-wrap gap-3 font-mono">
          <span>Sentiment: <strong class="text-amber-300">{{ sentimentRes.sentiment }} ({{ sentimentRes.sentiment_score }})</strong></span>
          <span>Root Cause: <strong class="text-sky-300">{{ sentimentRes.root_cause_split }}</strong></span>
          <span>Topics: {{ sentimentRes.topics.join(", ") }}</span>
        </div>
        <p class="text-slateink-400">{{ sentimentRes.caveat }}</p>
      </div>
    </section>

    <!-- M10 Cross-Source Correlation Hypotheses with Platform Filter -->
    <section class="surface-card p-5 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 class="text-sm font-semibold">{{ lang === "ar" ? "الارتباطات المتقاطعة بين المصادر M10" : "M10 Cross-Source Correlations" }}</h2>
          <p class="text-[11px] text-amber-300 mt-0.5">{{ correlations?.disclaimer }}</p>
        </div>
        <div class="w-44">
          <ModernSelect
            v-model="corrPlatform"
            :options="corrPlatformSelectOptions"
            :icon="Building2"
            size="sm"
            :min-menu-width="200"
          />
        </div>
      </div>
      <div v-if="!filteredCorrelations.length" class="text-xs text-slateink-400 py-2">{{ t.noResults }}</div>
      <div v-else class="space-y-2.5">
        <div v-for="c in filteredCorrelations" :key="c.correlation_id" class="surface-sub p-3.5 text-xs space-y-1.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="font-medium text-sky-300">
              {{ formatPlatformName(c.platform_id, lang) }} · Gap: {{ c.temporal_gap_days }}d
            </span>
            <EpistemicBadge
              :info-class="c.information_class"
              :evidence-id="c.supporting_evidence_ids?.[0]"
            />
          </div>
          <p class="text-slateink-100">{{ lang === "ar" ? c.summary_ar : c.summary_en }}</p>
          <p class="text-slateink-400">Alternative explanation: {{ c.alternative_explanations }}</p>
        </div>
      </div>
    </section>

    <!-- M17 Opportunity Finder & M18 Prediction / Backtest Gate -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <section class="surface-card p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">{{ lang === "ar" ? "مستكشف فجوات العرض M17" : "M17 Opportunity Finder (Supply Gaps Only)" }}</h2>
          <span class="rounded bg-amber-950/60 border border-amber-700/70 px-2 py-0.5 text-[10px] font-medium text-amber-300">
            {{ t.demandUnproven }}
          </span>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <input v-model="oppFilter" type="text" :placeholder="t.searchPlaceholder" class="input-control !h-8 flex-1" />
          <button
            v-if="(opportunities?.opportunities || []).length > 4"
            type="button"
            class="btn-secondary !h-8 !text-[11px]"
            @click="showAllOpps = !showAllOpps"
          >
            {{ showAllOpps ? (lang === "ar" ? "عرض أقل" : "Show top 4") : `${lang === "ar" ? "عرض الكل" : "Show all"} (${opportunities.opportunities.length})` }}
          </button>
        </div>
        <p class="text-xs text-slateink-400">{{ opportunities?.disclaimer }}</p>
        <div class="space-y-2">
          <div v-for="opp in visibleOpportunities" :key="opp.opportunity_id" class="surface-sub p-3 text-xs space-y-1">
            <div class="flex items-center justify-between gap-2">
              <span class="font-mono text-sky-300">{{ opp.area_name_en }} · {{ opp.category }}</span>
              <EpistemicBadge :info-class="opp.information_class" />
            </div>
            <p class="text-slateink-200">{{ lang === "ar" ? opp.statement_ar : opp.statement_en }}</p>
          </div>
        </div>
      </section>

      <section class="surface-card p-5 space-y-3">
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">{{ lang === "ar" ? "بوابة التنبؤ بسلوك المنافسين M18" : "M18 Competitor Behavior Prediction Gate" }}</h2>
          <EpistemicBadge :info-class="predictions?.information_class || 'Unavailable'" />
        </div>
        <p class="text-xs text-slateink-200">{{ predictions?.message }}</p>
        <button type="button" class="btn-secondary h-9 !border-violet-700/80 !bg-violet-950/60 !text-violet-300" @click="runWalkForwardCheck">
          {{ lang === "ar" ? "تشغيل اختبار Brier الاسترجاعي" : "Run Walk-Forward Brier Back-Test Demo" }}
        </button>
        <div v-if="backtestRes" class="surface-sub p-3 font-mono text-xs space-y-1">
          <p class="text-emerald-300">Passed: {{ backtestRes.backtest_passed }} · Folds: {{ backtestRes.folds }} · Brier: {{ backtestRes.brier_score }}</p>
          <p class="text-slateink-400">{{ backtestRes.message }}</p>
        </div>
      </section>
    </div>

    <!-- Interactive Bilingual AI Analyst Q&A Workbench -->
    <section class="surface-card p-5 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="text-sm font-semibold">
          {{ lang === "ar" ? "محلل الذكاء الاصطناعي الموثق بالأدلة (للقراءة فقط)" : "AI Analyst Q&A (Read-Only Evidence-Cited · Zero Unsupported Claims)" }}
        </h2>
        <div class="flex flex-wrap gap-1.5 text-[11px]">
          <button type="button" class="chip" @click="askPreset('Is OasisEdge live in Bahrain as of December 2026?')">
            OasisEdge Status
          </button>
          <button type="button" class="chip" @click="askPreset('Can SwiftBite Q3 2026 GCC GMV (USD 2.3B) be used as Bahrain GMV?')">
            SwiftBite GMV Scope
          </button>
          <button type="button" class="chip" @click="askPreset('What is the current M14 restaurant weekly order estimate in Bahrain?')">
            M14 Estimate Gate
          </button>
        </div>
      </div>
      <form class="flex flex-wrap gap-2" @submit.prevent="runAnalystQa">
        <input
          v-model="qaQuestion"
          type="text"
          :placeholder="lang === 'ar' ? 'اطرح أي سؤال حول سوق التوصيل في البحرين...' : 'Ask any Bahrain delivery market intelligence question...'"
          class="input-control flex-1 min-w-[260px]"
        />
        <button type="submit" :disabled="askingQa" class="btn-sky h-9 whitespace-nowrap">
          {{ askingQa ? "..." : (lang === "ar" ? "اسأل المحلل" : "Ask AI Analyst") }}
        </button>
      </form>
      <div v-if="qaResult" class="surface-sub p-4 space-y-2.5 text-xs">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <EpistemicBadge
            :info-class="qaResult.information_class"
            :admiralty="qaResult.engine_used"
            :evidence-id="qaResult.cited_evidence_ids?.[0]"
          />
          <span class="font-mono text-[11px] text-emerald-300">
            Unsupported Claims: {{ qaResult.unsupported_claims_count }} · Citations: {{ qaResult.cited_evidence_ids.length }}
          </span>
        </div>
        <p class="text-slateink-100 leading-relaxed">{{ lang === "ar" ? qaResult.answer_ar : qaResult.answer_en }}</p>
        <div v-if="qaResult.cited_evidence_ids?.length" class="flex flex-wrap gap-1.5">
          <EpistemicBadge
            v-for="eid in qaResult.cited_evidence_ids"
            :key="eid"
            :info-class="qaResult.information_class"
            :evidence-id="eid"
          />
        </div>
      </div>
    </section>

    <!-- Staged AI Agents Architecture Console (Stages 1–3) with Stage Filter -->
    <section class="surface-card p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex flex-wrap items-center gap-3">
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "معمارية وكلاء الذكاء الاصطناعي وضوابط الصلاحيات (المراحل ١–٣)" : "Staged AI Agent Architecture & Permission Guardrails (Stages 1–3)" }}
          </h2>
          <div class="flex items-center gap-1">
            <button
              v-for="st in [0, 1, 2, 3]"
              :key="st"
              type="button"
              :class="stageFilter === st ? 'chip-active' : 'chip'"
              @click="stageFilter = st"
            >
              {{ st === 0 ? t.all : `S${st}` }}
            </button>
          </div>
        </div>
        <button type="button" class="btn-primary h-9" @click="runChiefAnalyst">
          {{ lang === "ar" ? "مواءمة تقارير المرحلة ٣" : "Reconcile Specialists (Stage 3 Chief Analyst)" }}
        </button>
      </div>
      <div v-if="chiefResult" class="surface-sub p-3 text-xs font-mono text-emerald-300">
        Chief Analyst Report {{ chiefResult.report_id }} ({{ chiefResult.report_type }}) → Validator Passed: {{ chiefResult.validator_passed }}
      </div>
      <div class="overflow-x-auto">
        <table class="data-table">
          <thead>
            <tr>
              <th>{{ lang === "ar" ? "الوكيل" : "Agent" }}</th>
              <th>{{ lang === "ar" ? "المرحلة" : "Stage" }}</th>
              <th>{{ lang === "ar" ? "المسموح" : "Can Do" }}</th>
              <th>{{ lang === "ar" ? "المحظور" : "Cannot Do" }}</th>
              <th>{{ lang === "ar" ? "الحالة" : "Status" }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="ag in filteredAgents" :key="ag.agent_name">
              <td class="font-mono text-sky-300 whitespace-nowrap">{{ ag.agent_name }}</td>
              <td class="font-mono whitespace-nowrap">S{{ ag.stage }}</td>
              <td class="text-slateink-200">{{ ag.can_do }}</td>
              <td class="text-rose-300">{{ ag.cannot_do }}</td>
              <td class="font-mono text-emerald-300 whitespace-nowrap">{{ ag.last_run_status }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Stage 2 ResearchAgent Source Proposal Form -->
      <div class="pt-3 border-t border-graphite-800 space-y-3 text-xs">
        <p class="font-medium text-slateink-200">
          {{ lang === "ar" ? "وكيل البحث (المرحلة ٢) — اقتراح مصدر مرشح (دون تفعيل)" : "Stage 2 ResearchAgent — Propose Candidate Source (Forced Pending Legal Counsel)" }}
        </p>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label class="block text-[10px] text-slateink-400 mb-1">Source ID</label>
            <input v-model="propSourceId" type="text" placeholder="SRC-091" class="input-control" />
          </div>
          <div>
            <label class="block text-[10px] text-slateink-400 mb-1">Candidate Source Name</label>
            <input v-model="propName" type="text" placeholder="Candidate Source Name" class="input-control" />
          </div>
          <div>
            <label class="block text-[10px] text-slateink-400 mb-1">Proposed Legal Basis</label>
            <input v-model="propLegal" type="text" placeholder="Proposed Legal Basis" class="input-control" />
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-3">
          <button
            type="button"
            class="btn-secondary !border-amber-700/80 !bg-amber-950/60 !text-amber-300 h-9"
            @click="proposeSource"
          >
            {{ lang === "ar" ? "إدراج المقترح ببوابة الموافقة القانونية" : "Queue Proposal to Legal SAR Gate" }}
          </button>
          <p v-if="propResult" class="font-mono text-amber-300">{{ propResult }}</p>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { Building2 } from "lucide-vue-next";
import { formatPlatformName } from "~/composables/useFormatters";

const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();
const { notify } = useToast();

const correlations = ref<any>(null);
const temporal = ref<any>(null);
const weakSignals = ref<any>(null);
const opportunities = ref<any>(null);
const predictions = ref<any>(null);
const backtestRes = ref<any>(null);
const agents = ref<any[]>([]);
const chiefResult = ref<any>(null);
const feedbackText = ref("التوصيل متأخر ساعة كاملة لكن الأكل وصل طازج ولذيذ");
const sentimentRes = ref<any>(null);

const corrPlatform = ref("");
const oppFilter = ref("");
const showAllOpps = ref(false);
const stageFilter = ref(0);
const askingQa = ref(false);

const qaQuestion = ref("Which group owns CoralRunner and why must CoralRunner and DuneDash not be double counted?");
const qaResult = ref<any>(null);
const propSourceId = ref("SRC-091");
const propName = ref("Bahrain Tourism Hospitality Calendar");
const propLegal = ref("Public Official Government Portal");
const propResult = ref("");

const corrPlatforms = computed(() => {
  const set = new Set<string>();
  for (const c of correlations.value?.candidates || []) if (c.platform_id) set.add(c.platform_id);
  return Array.from(set);
});

const corrPlatformSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colPlatform})` },
  ...corrPlatforms.value.map((pid) => ({ value: pid, label: formatPlatformName(pid, lang.value) })),
]);

const filteredCorrelations = computed(() =>
  (correlations.value?.candidates || []).filter((c: any) => !corrPlatform.value || c.platform_id === corrPlatform.value)
);

const visibleOpportunities = computed(() => {
  const q = oppFilter.value.trim().toLowerCase();
  const list = (opportunities.value?.opportunities || []).filter((opp: any) => {
    if (!q) return true;
    return `${opp.area_name_en} ${opp.category} ${opp.statement_en} ${opp.statement_ar}`.toLowerCase().includes(q);
  });
  return showAllOpps.value ? list : list.slice(0, 4);
});

const filteredAgents = computed(() =>
  agents.value.filter((ag) => !stageFilter.value || ag.stage === stageFilter.value)
);

function askPreset(q: string) {
  qaQuestion.value = q;
  runAnalystQa();
}

async function runAnalystQa() {
  if (!qaQuestion.value.trim()) return;
  askingQa.value = true;
  try {
    qaResult.value = await apiFetch("/intelligence/qa", {
      method: "POST",
      body: { question: qaQuestion.value },
    });
  } catch (err: any) {
    notify(err?.data?.detail || "Q&A query failed", "error");
  } finally {
    askingQa.value = false;
  }
}

async function proposeSource() {
  propResult.value = "";
  try {
    const res = await apiFetch<any>("/governance/agents/research/propose-source", {
      method: "POST",
      body: {
        source_id: propSourceId.value,
        name: propName.value,
        tier: 2,
        endpoint_or_ref: "https://btea.bh/calendar",
        proposed_legal_basis: propLegal.value,
        rationale: "Tracks Bahrain seasonal tourism surges.",
      },
    });
    propResult.value = `Queued ${res.sar_id} -> Forced Status: ${res.status} (can_collect=${res.can_collect})`;
    notify(`Proposed source ${res.sar_id} queued for legal review`, "info");
  } catch (err: any) {
    propResult.value = err?.data?.detail || "Source already exists.";
  }
}

async function analyzeSentiment() {
  sentimentRes.value = await apiFetch("/intelligence/sentiment/analyze", {
    method: "POST",
    body: { text: feedbackText.value },
  });
}

async function runWalkForwardCheck() {
  backtestRes.value = await apiFetch("/intelligence/predictions/backtest", {
    method: "POST",
    body: {
      platform_id: "PLAT-BH-PEARLDROP",
      event_type: "FEE_WAIVER_WAVE",
      horizon_days: 30,
      series: [
        { observed_date: "2026-01-10", promo_velocity: 0.2, fee_delta: -0.1, occurred: false },
        { observed_date: "2026-02-10", promo_velocity: 0.9, fee_delta: 0.4, occurred: true },
        { observed_date: "2026-03-10", promo_velocity: 0.1, fee_delta: -0.2, occurred: false },
        { observed_date: "2026-04-10", promo_velocity: 0.85, fee_delta: 0.5, occurred: true },
        { observed_date: "2026-05-10", promo_velocity: 0.15, fee_delta: -0.1, occurred: false },
        { observed_date: "2026-06-10", promo_velocity: 0.92, fee_delta: 0.6, occurred: true },
        { observed_date: "2026-07-10", promo_velocity: 0.25, fee_delta: -0.2, occurred: false },
        { observed_date: "2026-08-10", promo_velocity: 0.95, fee_delta: 0.5, occurred: true },
      ],
    },
  });
}

async function runChiefAnalyst() {
  chiefResult.value = await apiFetch("/governance/agents/chief/reconcile?report_type=MONTHLY", { method: "POST" });
  agents.value = await apiFetch<any[]>("/governance/agents");
  notify("Stage 3 Chief Analyst report generated", "success");
}

onMounted(async () => {
  const [c, tm, ws, opp, pr, ag] = await Promise.all([
    apiFetch<any>("/intelligence/correlations"),
    apiFetch<any>("/intelligence/temporal/status"),
    apiFetch<any>("/intelligence/weak-signals"),
    apiFetch<any>("/intelligence/opportunities"),
    apiFetch<any>("/intelligence/predictions"),
    apiFetch<any[]>("/governance/agents"),
  ]);
  correlations.value = c;
  temporal.value = tm;
  weakSignals.value = ws;
  opportunities.value = opp;
  predictions.value = pr;
  agents.value = ag;
});
</script>
