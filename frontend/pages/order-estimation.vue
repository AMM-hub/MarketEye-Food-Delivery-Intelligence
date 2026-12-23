<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-xl font-semibold text-slateink-100">{{ t.navOrderEst }} (M14)</h1>
        <p class="mt-1 text-xs text-slateink-400">{{ t.pageSubOrderEst }}</p>
      </div>
      <button type="button" :disabled="runningBench" class="btn-sky h-9" @click="runBenchmark">
        {{ runningBench ? "..." : (lang === "ar" ? "تشغيل اختبار LMO-CV المعياري" : "Run LMO-CV Validation Benchmark") }}
      </button>
    </div>

    <!-- Live Market Publication Gate (Always Honest) -->
    <div class="surface-card p-5 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="text-sm font-semibold">
          {{ lang === "ar" ? "بوابة نشر تقدير حجم الطلبات الحية في البحرين (KIQ-11)" : "Live Bahrain Order-Volume Publication Gate (KIQ-11)" }}
        </h2>
        <EpistemicBadge :info-class="liveStatus?.information_class || 'Unavailable'" />
      </div>
      <p class="text-xs text-slateink-200">{{ liveStatus?.message }}</p>
      <div class="space-y-1.5">
        <p class="text-[11px] text-slateink-400">
          {{
            lang === "ar"
              ? "المتطلبات الإلزامية للنشر: ≥ ٤٠ تاجراً، ≥ ٤ فئات، ≥ ١٢ أسبوعاً لكل تاجر، ودقة تغطية ثقة ٨٠٪ ضمن ±٥ نقاط."
              : "Mandatory thresholds (>=40 merchants, >=4 categories, >=12w history, 80% CI coverage within +-5 pts):"
          }}
        </p>
        <div v-if="liveStatus?.unmet_thresholds?.length" class="flex flex-wrap gap-1.5">
          <span
            v-for="th in liveStatus.unmet_thresholds"
            :key="th"
            class="rounded bg-amber-950/50 border border-amber-800/60 px-2.5 py-0.5 text-[11px] text-amber-200"
          >
            {{ formatThresholdCode(th, lang) }}
          </span>
        </div>
      </div>
    </div>

    <!-- Primary vs Challenger LMO-CV Validation Result -->
    <div v-if="benchResult" class="space-y-4">
      <div class="surface-sub p-3 text-xs text-amber-300">
        {{ benchResult.mode }} — {{ benchResult.disclaimer }}
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div class="surface-card p-4 space-y-1.5">
          <h3 class="text-xs font-semibold text-emerald-300">Primary: Empirical-Bayes</h3>
          <p class="font-mono text-xs tabular-nums">LMO 80% Coverage: {{ ((benchResult.primary_empirical_bayes?.lmo_80ci_coverage ?? 0) * 100).toFixed(1) }}%</p>
          <p class="font-mono text-xs text-slateink-300">Per-Branch Weekly Range: {{ benchResult.primary_empirical_bayes?.per_branch_weekly_range?.join(" – ") || "Unavailable" }}</p>
        </div>
        <div class="surface-card p-4 space-y-1.5">
          <h3 class="text-xs font-semibold text-sky-300">Challenger: Quantile GBDT (CQR)</h3>
          <p class="font-mono text-xs tabular-nums">LMO 80% Coverage: {{ ((benchResult.challenger_quantile_gbdt?.lmo_80ci_coverage ?? 0) * 100).toFixed(1) }}%</p>
          <p class="font-mono text-xs text-slateink-300">Per-Branch Weekly Range: {{ benchResult.challenger_quantile_gbdt?.per_branch_weekly_range?.join(" – ") || "Unavailable" }}</p>
        </div>
        <div class="surface-card p-4 space-y-1.5">
          <h3 class="text-xs font-semibold text-violet-300">3-View Triangulation (Deduplicated)</h3>
          <p class="font-mono text-xs">Status: {{ benchResult.triangulation.information_class }}</p>
          <p class="font-mono text-xs tabular-nums">Model Divergence: {{ benchResult.triangulation.model_divergence_pct }}%</p>
          <p class="font-mono text-xs tabular-nums">Market Weekly Ceiling: {{ benchResult.triangulation.top_down_ceiling_weekly_orders }}</p>
        </div>
      </div>

      <div class="surface-card p-5">
        <h3 class="text-sm font-semibold mb-2">Model LMO-CV Interval Coverage Comparison (Nominal Target 80%)</h3>
        <EChartBox :option="benchChartOption" height="240px" />
      </div>
    </div>

    <!-- Custodian Law 31/2018 Safe-Harbor Summary & RBAC Operator Console -->
    <section class="surface-card p-5 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="text-sm font-semibold">
          {{ lang === "ar" ? "إفصاحات أمين البيانات المستقل (قانون رقم ٣١/٢٠١٨)" : "Independent Merchant Custodian Aggregates (Law No. 31/2018)" }}
        </h2>
        <div class="flex items-center gap-2">
          <span class="font-mono text-[11px] text-slateink-400">
            {{ lang === "ar" ? "الصلاحية المطلوبة: Custodian_Operator" : "Role Required: Custodian_Operator / Admin" }}
            ({{ authUser?.role || (lang === "ar" ? "غير مسجل" : "Guest") }})
          </span>
          <button v-if="!authUser" type="button" class="btn-sky !py-1 !px-2.5 !text-[11px]" @click="openAuthModal()">
            {{ t.signInRbac }}
          </button>
        </div>
      </div>
      <p class="text-xs text-slateink-300">
        Released category cells: {{ custodian?.items?.length ?? 0 }} · Enforces ≥ 5 distinct CR groups/cell,
        ≤ 35% single-group cap, ≥ 30d historical lag, zero future pricing.
      </p>
      <div class="flex flex-wrap gap-2 text-xs">
        <button type="button" class="btn-sky h-9" @click="runCustodianRelease">
          {{ lang === "ar" ? "تشغيل بوابة الإفراج الآمن (قانون ٣١/٢٠١٨)" : "Trigger Law 31/2018 Safe-Harbor Release (Enclave)" }}
        </button>
      </div>
      <div v-if="custodianActionMsg" class="surface-sub p-3 font-mono text-xs text-amber-300">
        {{ custodianActionMsg }}
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { formatThresholdCode } from "~/composables/useFormatters";

const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();
const { authUser, openAuthModal } = useWorkspace();
const { notify } = useToast();

const liveStatus = ref<any>(null);
const custodian = ref<any>(null);
const benchResult = ref<any>(null);
const runningBench = ref(false);
const custodianActionMsg = ref("");

const benchChartOption = computed(() => {
  if (!benchResult.value) return {};
  const pCov = Number(((benchResult.value.primary_empirical_bayes?.lmo_80ci_coverage ?? 0) * 100).toFixed(1));
  const cCov = Number(((benchResult.value.challenger_quantile_gbdt?.lmo_80ci_coverage ?? 0) * 100).toFixed(1));
  return {
    backgroundColor: "transparent",
    tooltip: { trigger: "axis" },
    grid: { top: 28, right: 20, bottom: 30, left: 40 },
    xAxis: {
      type: "category",
      data: ["Primary Empirical-Bayes", "Challenger Quantile GBDT", "Nominal Target"],
      axisLabel: { color: "#B8C1D1", fontSize: 11 },
    },
    yAxis: {
      type: "value",
      min: 0,
      max: 100,
      axisLabel: { color: "#B8C1D1", formatter: "{value}%" },
      splitLine: { lineStyle: { color: "#232A36" } },
    },
    series: [
      {
        type: "bar",
        barMaxWidth: 48,
        label: { show: true, position: "top", color: "#D8DEE9", formatter: "{c}%" },
        data: [
          { value: pCov, itemStyle: { color: "#34D399", borderRadius: [4, 4, 0, 0] } },
          { value: cCov, itemStyle: { color: "#38BDF8", borderRadius: [4, 4, 0, 0] } },
          { value: 80, itemStyle: { color: "#64748B", borderRadius: [4, 4, 0, 0] } },
        ],
      },
    ],
  };
});

async function loadData() {
  const [st, cu] = await Promise.all([
    apiFetch("/order-estimation/status"),
    apiFetch("/evidence/custodian-aggregates"),
  ]);
  liveStatus.value = st;
  custodian.value = cu;
}

async function runBenchmark() {
  runningBench.value = true;
  try {
    benchResult.value = await apiFetch("/order-estimation/validate-benchmark", { method: "POST" });
    notify("LMO-CV benchmark completed", "success");
  } catch (err: any) {
    notify(err?.data?.detail || "Benchmark failed", "error");
  } finally {
    runningBench.value = false;
  }
}

async function runCustodianRelease() {
  custodianActionMsg.value = "";
  try {
    const res = await apiFetch<any>("/custodian/release", { method: "POST" });
    custodianActionMsg.value = `Enclave export evaluated ${res.cells_evaluated} cell(s): released ${res.cells_released}, suppressed ${res.cells_suppressed}.`;
    custodian.value = await apiFetch("/evidence/custodian-aggregates");
    notify("Custodian enclave check executed", "success");
  } catch (err: any) {
    custodianActionMsg.value = err?.data?.detail || "Custodian enclave boundary enforced (sign in via RBAC Sign In).";
    notify("RBAC authorization required for Custodian release", "error");
  }
}

onMounted(loadData);
</script>
