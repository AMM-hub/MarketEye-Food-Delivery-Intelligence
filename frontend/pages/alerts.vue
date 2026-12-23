<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-xl font-semibold text-slateink-100">{{ t.navAlerts }}</h1>
        <p class="mt-1 text-xs text-slateink-400">{{ t.pageSubAlerts }}</p>
      </div>
      <div
        class="surface-sub px-3.5 py-2 text-xs font-mono flex items-center gap-2"
        :class="alertsData?.summary?.kill_warning ? 'border-rose-700/80 text-rose-300' : 'text-slateink-200'"
      >
        <span>{{ t.alertUseful }}:</span>
        <strong class="text-emerald-300">{{ usefulLabel }}</strong>
        <span class="text-slateink-400">
          ({{ lang === "ar" ? "حد الإلغاء:" : "Kill rule:" }} &lt;{{ alertsData?.summary?.kill_threshold_pct ?? 20 }}%)
        </span>
      </div>
    </div>

    <!-- Filter Bar -->
    <div class="surface-card p-4 flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-2 flex-1">
        <input
          v-model="searchQ"
          type="text"
          :placeholder="t.searchPlaceholder"
          class="input-control !w-52"
        />
        <div class="w-40">
          <ModernSelect
            v-model="kiqFilter"
            :options="kiqSelectOptions"
            :icon="Filter"
            size="sm"
            :min-menu-width="190"
          />
        </div>
        <div class="w-44">
          <ModernSelect
            v-model="classFilter"
            :options="classSelectOptions"
            :icon="Shield"
            size="sm"
            :min-menu-width="200"
          />
        </div>
        <div class="flex items-center gap-1">
          <button
            v-for="st in ['ALL', 'UNREVIEWED', 'REVIEWED']"
            :key="st"
            type="button"
            :class="reviewFilter === st ? 'chip-active' : 'chip'"
            @click="reviewFilter = st"
          >
            {{
              st === "ALL"
                ? t.all
                : st === "UNREVIEWED"
                  ? (lang === "ar" ? "غير مراجع" : "Needs Review")
                  : (lang === "ar" ? "تمت المراجعة" : "Reviewed")
            }}
          </button>
        </div>
      </div>
      <span class="font-mono text-[11px] text-slateink-400">
        {{ t.showingPrefix }} {{ filteredItems.length }} {{ t.ofWord }} {{ (alertsData?.items || []).length }}
      </span>
    </div>

    <SkeletonBlock v-if="loading" :rows="4" row-height="24px" />
    <div v-else-if="!filteredItems.length" class="surface-card p-6 text-center text-xs text-slateink-400">
      {{ t.noResults }}
    </div>
    <div v-else class="space-y-4">
      <div v-for="item in filteredItems" :key="item.signal_id" class="surface-card p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-2">
            <span class="rounded bg-graphite-800 border border-graphite-700 px-2 py-0.5 font-mono text-xs text-amber-300 whitespace-nowrap">
              {{ item.kiq_id }}
            </span>
            <h2 class="text-sm font-semibold text-slateink-100">
              {{ lang === "ar" ? item.title_ar : item.title_en }}
            </h2>
          </div>
          <EpistemicBadge
            :info-class="item.information_class"
            :admiralty="item.confidence"
            :evidence-id="item.evidence_ids?.[0]"
          />
        </div>

        <p class="text-xs leading-relaxed text-slateink-200">{{ lang === "ar" ? item.summary_ar : item.summary_en }}</p>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          <div class="surface-sub p-3">
            <p class="text-slateink-400 font-medium">{{ t.whyItFired }}</p>
            <p class="mt-1 text-slateink-200">{{ item.why_it_fired }}</p>
          </div>
          <div class="surface-sub p-3">
            <p class="text-slateink-400 font-medium">{{ t.whatDisproves }}</p>
            <p class="mt-1 text-slateink-200">{{ item.what_would_disprove }}</p>
          </div>
        </div>

        <!-- Recorded Decisions Strip -->
        <div v-if="item.feedback_history?.length" class="flex flex-wrap gap-1.5 pt-1">
          <span
            v-for="fb in item.feedback_history"
            :key="fb.feedback_id"
            class="inline-flex items-center gap-1.5 rounded bg-graphite-850 border border-graphite-700 px-2 py-0.5 text-[11px] text-slateink-200"
          >
            <strong :class="fb.feedback_type === 'Acted on' ? 'text-emerald-300' : fb.feedback_type === 'Noted' ? 'text-sky-300' : 'text-slateink-400'">
              {{ fb.feedback_type }}
            </strong>
            <span v-if="fb.note" class="text-slateink-400">· {{ fb.note }}</span>
          </span>
        </div>

        <div class="space-y-2.5 pt-2 border-t border-graphite-800">
          <input
            v-model="decisionNotes[item.signal_id]"
            type="text"
            :placeholder="lang === 'ar' ? 'ملاحظة قرار اختيارية...' : 'Optional decision note (recorded with verdict)...'"
            class="input-control"
          />
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="flex flex-wrap items-center gap-2">
              <button type="button" class="btn-primary h-8" @click="sendFeedback(item.signal_id, 'Acted on')">
                {{ t.actedOn }}
              </button>
              <button type="button" class="btn-sky h-8" @click="sendFeedback(item.signal_id, 'Noted')">
                {{ t.noted }}
              </button>
              <button type="button" class="btn-secondary h-8" @click="sendFeedback(item.signal_id, 'Not useful')">
                {{ t.notUseful }}
              </button>
            </div>
            <span class="font-mono text-xs text-slateink-400">
              {{ lang === "ar" ? "القرارات المسجلة:" : "Recorded decisions:" }} {{ item.feedback_history?.length || 0 }}
            </span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Filter, Shield } from "lucide-vue-next";
import { formatInfoClass } from "~/composables/useFormatters";

const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();
const { notify } = useToast();

const loading = ref(true);
const alertsData = ref<any>(null);
const decisionNotes = reactive<Record<string, string>>({});

const searchQ = ref("");
const kiqFilter = ref("");
const classFilter = ref("");
const reviewFilter = ref("ALL");

const usefulLabel = computed(() => {
  const pct = alertsData.value?.summary?.useful_pct;
  if (pct === null || pct === undefined) return t.value.noVotesYet;
  return `${pct}%`;
});

const kiqOptions = computed(() => {
  const set = new Set<string>();
  for (const item of alertsData.value?.items || []) if (item.kiq_id) set.add(item.kiq_id);
  return Array.from(set).sort();
});

const classOptions = computed(() => {
  const set = new Set<string>();
  for (const item of alertsData.value?.items || []) if (item.information_class) set.add(item.information_class);
  return Array.from(set);
});

const kiqSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (KIQ)` },
  ...kiqOptions.value.map((k) => ({ value: k, label: k })),
]);

const classSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${lang.value === "ar" ? "التصنيف" : "Class"})` },
  ...classOptions.value.map((c) => ({ value: c, label: formatInfoClass(c, lang.value) })),
]);

const filteredItems = computed(() => {
  const q = searchQ.value.trim().toLowerCase();
  return (alertsData.value?.items || []).filter((item: any) => {
    if (kiqFilter.value && item.kiq_id !== kiqFilter.value) return false;
    if (classFilter.value && item.information_class !== classFilter.value) return false;
    const count = item.feedback_history?.length || 0;
    if (reviewFilter.value === "UNREVIEWED" && count > 0) return false;
    if (reviewFilter.value === "REVIEWED" && count === 0) return false;
    if (q) {
      const hay = `${item.kiq_id} ${item.title_en} ${item.title_ar} ${item.summary_en} ${item.summary_ar}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
});

async function loadAlerts() {
  loading.value = true;
  try {
    alertsData.value = await apiFetch("/alerts");
  } finally {
    loading.value = false;
  }
}

async function sendFeedback(signalId: string, feedbackType: string) {
  try {
    await apiFetch(`/alerts/${signalId}/feedback`, {
      method: "POST",
      body: { feedback_type: feedbackType, note: decisionNotes[signalId] || null },
    });
    decisionNotes[signalId] = "";
    notify(`Decision recorded: ${feedbackType}`, "success");
    await loadAlerts();
  } catch (err: any) {
    notify(err?.data?.detail || "Failed to record decision", "error");
  }
}

onMounted(loadAlerts);
</script>
