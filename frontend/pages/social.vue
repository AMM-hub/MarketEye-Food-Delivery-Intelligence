<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-xl font-semibold text-slateink-100">{{ t.navSocial }} (M07–M09)</h1>
        <p class="mt-1 text-xs text-slateink-400">{{ t.pageSubSocial }}</p>
      </div>
      <button type="button" :disabled="runningAgent" class="btn-primary h-9" @click="runMarketingAgent">
        {{ runningAgent ? "..." : (lang === "ar" ? "تشغيل وكيل التسويق (المرحلة ٢)" : "Run Stage 2 Marketing & Social Agent") }}
      </button>
    </div>

    <div v-if="agentOut" class="surface-sub p-3.5 text-xs space-y-1">
      <p class="font-mono text-emerald-300">
        Stage 2 {{ agentOut.agent_name }}: Reviewed {{ agentOut.ad_creatives_reviewed }} ad creative(s) &amp;
        {{ agentOut.cataloged_promotions_reviewed }} promotion(s)
      </p>
      <p class="text-slateink-400">{{ agentOut.constraint_note }}</p>
    </div>

    <!-- Non-claim policy & short-video archive regional block banner -->
    <div class="surface-card p-4 text-xs flex flex-wrap items-center justify-between gap-2">
      <span class="text-amber-300">{{ overview?.m07_policy }}</span>
      <span class="rounded bg-rose-950/70 border border-rose-800 px-2.5 py-0.5 text-[11px] font-medium text-rose-300">
        Short-Video Ad Archive (SRC-018 BH): {{ formatSarStatus(overview?.short_video_archive_status || "SUSPENDED_OR_KILLED", lang) }}
      </span>
    </div>

    <!-- Tab Switcher -->
    <div class="flex flex-wrap items-center gap-2 border-b border-graphite-800 pb-3">
      <button
        type="button"
        :class="activeTab === 'ads' ? 'chip-active !px-3.5 !py-1.5 !text-xs' : 'chip !px-3.5 !py-1.5 !text-xs'"
        @click="activeTab = 'ads'"
      >
        {{ t.tabAdsStream }}
      </button>
      <button
        type="button"
        :class="activeTab === 'ocr' ? 'chip-active !px-3.5 !py-1.5 !text-xs' : 'chip !px-3.5 !py-1.5 !text-xs'"
        @click="activeTab = 'ocr'"
      >
        {{ t.tabOcrWorkbench }}
      </button>
    </div>

    <template v-if="activeTab === 'ads'">
      <!-- M07 Official Ad Library & Announcements with Filters -->
      <section class="surface-card p-5 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-sm font-semibold">
              {{ lang === "ar" ? "الإعلانات الرسمية والإفصاحات المرصودة M07" : "M07 Observed Official Ads & Campaign Disclosures" }}
            </h2>
            <p class="text-[11px] font-mono text-slateink-400 mt-0.5">
              {{ t.showingPrefix }} {{ filteredAds.length }} {{ t.ofWord }} {{ (overview?.ads || []).length }}
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <input v-model="adSearch" type="text" :placeholder="t.searchPlaceholder" class="input-control !w-44" />
            <div class="w-44">
              <ModernSelect
                v-model="adPlatform"
                :options="adPlatformSelectOptions"
                :icon="Building2"
                size="sm"
                :min-menu-width="200"
              />
            </div>
            <div class="w-44">
              <ModernSelect
                v-model="adLibrary"
                :options="adLibrarySelectOptions"
                :icon="Library"
                size="sm"
                :min-menu-width="210"
              />
            </div>
          </div>
        </div>

        <div v-if="!filteredAds.length" class="py-4 text-xs text-slateink-400 text-center">{{ t.noResults }}</div>
        <div v-else class="space-y-2.5">
          <div v-for="ad in filteredAds" :key="ad.ad_id" class="surface-sub p-3.5 text-xs space-y-1.5">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span class="font-medium text-slateink-100">
                {{ formatPlatformName(ad.platform_id, lang) }} · {{ ad.advertiser_name }}
                <span class="font-mono text-[11px] text-sky-300 ms-2">[{{ ad.source_library }}]</span>
              </span>
              <EpistemicBadge :info-class="ad.information_class" :evidence-id="ad.evidence_id" />
            </div>
            <p class="text-slateink-200">{{ lang === "ar" ? ad.creative_text_ar : ad.creative_text_en }}</p>
            <div class="flex flex-wrap gap-2 pt-1 text-[11px] text-slateink-400">
              <span>{{ t.colType }}: <strong class="text-slateink-200">{{ formatPromoType(ad.detected_promo_type, lang) }}</strong></span>
              <span>·</span>
              <span>{{ t.colFunding }}: <strong class="text-amber-300">{{ formatFundingSource(ad.funding_source, lang) }}</strong></span>
              <span>·</span>
              <span>Spend/Targeting Disclosed: {{ ad.budget_disclosed ? "Yes" : "No (Never Inferred)" }}</span>
            </div>
          </div>
        </div>
      </section>

      <!-- M08 Panel Notification Intelligence -->
      <section class="surface-card p-5 space-y-2">
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">{{ lang === "ar" ? "تدفق إشعارات وعروض اللجنة M08" : "M08 Panel Notification & Offer Stream" }}</h2>
          <EpistemicBadge :info-class="overview?.m08_notifications?.information_class || 'Unavailable'" />
        </div>
        <p class="text-xs text-slateink-300">{{ overview?.m08_notifications?.note }}</p>
      </section>
    </template>

    <!-- TAB 2: M09 Redaction-First Bilingual OCR Extractor -->
    <section v-else class="surface-card p-5 space-y-4">
      <div class="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "محلل الفواتير ثنائي اللغة M09 (ينقّح البيانات الشخصية أولاً)" : "M09 Bilingual OCR Parser (Redacts Bahrain PII Before Parsing)" }}
          </h2>
          <p class="text-xs text-slateink-400 mt-0.5">
            {{ lang === "ar" ? "أدخل نص فاتورة أو إشعار لاستخراج الحقول المالية دون حفظ أرقام الهواتف أو العناوين." : "Paste receipt or promo notification text to strip Bahrain PII and parse amounts." }}
          </p>
        </div>
        <span class="rounded bg-amber-950/70 border border-amber-700/70 px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wider text-amber-300 shrink-0">
          SYNTHETIC SAMPLE
        </span>
      </div>
      <textarea
        v-model="ocrInput"
        rows="4"
        class="w-full rounded-md border border-graphite-700 bg-graphite-850 p-2.5 text-xs text-slateink-100 focus:border-emerald-500 focus:outline-none"
      />
      <button type="button" class="btn-sky h-9" @click="extractOcr">
        {{ lang === "ar" ? "تنقيح البيانات الشخصية واستخراج الحقول" : "Redact PII & Extract Receipt Fields" }}
      </button>

      <div v-if="ocrResult" class="surface-sub p-4 space-y-3 text-xs">
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-graphite-800 pb-2">
          <span class="font-medium text-emerald-300">
            {{ t.colPlatform }}: {{ formatPlatformName(ocrResult.detected_platform_id, lang) }}
          </span>
          <div class="flex flex-wrap gap-1.5">
            <span
              v-for="tag in ocrResult.pii_tags_stripped"
              :key="tag"
              class="rounded bg-amber-950/70 border border-amber-700/60 px-2 py-0.5 font-mono text-[10px] text-amber-300"
            >
              Stripped: {{ tag }}
            </span>
          </div>
        </div>
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div
            v-for="(val, key) in ocrResult.amounts || {}"
            :key="key"
            class="rounded bg-graphite-900/70 border border-graphite-800 p-2.5"
          >
            <p class="text-[10px] uppercase text-slateink-400">{{ String(key).replace(/_/g, " ") }}</p>
            <p class="mt-1 font-mono text-sm font-semibold text-sky-300 tabular-nums">
              {{ val }} {{ ocrResult.currency }}
            </p>
          </div>
        </div>
        <div>
          <p class="text-[10px] uppercase text-slateink-400 mb-1">Redacted Receipt Text</p>
          <pre class="whitespace-pre-wrap font-mono text-[11px] text-slateink-300 rounded bg-graphite-900/60 p-2.5 border border-graphite-800">{{ ocrResult.redacted_text }}</pre>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { Building2, Library } from "lucide-vue-next";
import {
  formatFundingSource,
  formatPlatformName,
  formatPromoType,
  formatSarStatus,
} from "~/composables/useFormatters";

const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();
const { notify } = useToast();

const activeTab = ref<"ads" | "ocr">("ads");
const overview = ref<any>(null);
const agentOut = ref<any>(null);
const runningAgent = ref(false);

const adSearch = ref("");
const adPlatform = ref("");
const adLibrary = ref("");

const adPlatforms = computed(() => {
  const set = new Set<string>();
  for (const a of overview.value?.ads || []) if (a.platform_id) set.add(a.platform_id);
  return Array.from(set);
});

const adLibraries = computed(() => {
  const set = new Set<string>();
  for (const a of overview.value?.ads || []) if (a.source_library) set.add(a.source_library);
  return Array.from(set);
});

const adPlatformSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colPlatform})` },
  ...adPlatforms.value.map((pid) => ({ value: pid, label: formatPlatformName(pid, lang.value) })),
]);

const adLibrarySelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (Library)` },
  ...adLibraries.value.map((lib) => ({ value: lib, label: lib })),
]);

const filteredAds = computed(() => {
  const q = adSearch.value.trim().toLowerCase();
  return (overview.value?.ads || []).filter((ad: any) => {
    if (adPlatform.value && ad.platform_id !== adPlatform.value) return false;
    if (adLibrary.value && ad.source_library !== adLibrary.value) return false;
    if (q && !`${ad.advertiser_name} ${ad.creative_text_en} ${ad.creative_text_ar}`.toLowerCase().includes(q)) return false;
    return true;
  });
});

const ocrInput = ref(
  "Customer: Ali Hasan, Phone: +973 1000 0000\nPearlDrop Bahrain Receipt (Demo)\nSubtotal: BHD 4.500\nDelivery Fee: BHD 0.500\nGrand Total: BHD 5.000 — Code: BAH15"
);
const ocrResult = ref<any>(null);

async function loadData() {
  overview.value = await apiFetch("/social/overview");
}

async function runMarketingAgent() {
  runningAgent.value = true;
  try {
    agentOut.value = await apiFetch("/social/agent/run", { method: "POST" });
    notify("Stage 2 Marketing agent run complete", "success");
  } finally {
    runningAgent.value = false;
  }
}

async function extractOcr() {
  ocrResult.value = await apiFetch("/social/ocr/extract", {
    method: "POST",
    body: { raw_text: ocrInput.value },
  });
}

onMounted(loadData);
</script>
