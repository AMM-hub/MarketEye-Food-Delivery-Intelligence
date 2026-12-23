<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-xl font-semibold text-slateink-100">{{ t.navPromotions }} (KIQ-06 · M06 &amp; M20)</h1>
        <p class="mt-1 text-xs text-slateink-400">{{ t.pageSubPromotions }}</p>
      </div>
      <EpistemicBadge
        :info-class="promoData?.panel_summary?.information_class || 'Unavailable'"
        :admiralty="formatSarStatus(promoData?.panel_summary?.sar_status, lang)"
      />
    </div>

    <!-- Clean View Switcher: Production Campaigns vs QA Compliance Sandboxes -->
    <div class="flex flex-wrap items-center gap-2 border-b border-graphite-800 pb-3">
      <button
        type="button"
        :class="activeTab === 'campaigns' ? 'chip-active !px-3.5 !py-1.5 !text-xs' : 'chip !px-3.5 !py-1.5 !text-xs'"
        @click="activeTab = 'campaigns'"
      >
        {{ t.tabCampaigns }}
      </button>
      <button
        type="button"
        :class="activeTab === 'sandboxes' ? 'chip-active !px-3.5 !py-1.5 !text-xs' : 'chip !px-3.5 !py-1.5 !text-xs'"
        @click="activeTab = 'sandboxes'"
      >
        {{ t.tabSandboxes }}
      </button>
    </div>

    <!-- TAB 1: Production Tracked Campaigns & Consented Consumer Panel -->
    <template v-if="activeTab === 'campaigns'">
      <section class="surface-card p-5 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-sm font-semibold">
              {{ lang === "ar" ? "حملات المنصات المتتبعة وإفصاح التمويل" : "Tracked Platform Campaigns & Funding Disclosures" }}
            </h2>
            <p class="text-[11px] font-mono text-slateink-400 mt-0.5">
              {{ t.showingPrefix }} {{ filteredPromos.length }} {{ t.ofWord }} {{ (promoData?.promotions || []).length }}
            </p>
          </div>
          <button v-if="hasPromoFilters" type="button" class="btn-secondary !h-8 !text-[11px]" @click="clearPromoFilters">
            {{ t.clearFilters }}
          </button>
        </div>

        <!-- Multi-Facet Filter Bar -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <input v-model="promoSearch" type="text" :placeholder="t.searchPlaceholder" class="input-control" />
          <ModernSelect
            v-model="platformFilter"
            :options="promoPlatformSelectOptions"
            :icon="Building2"
          />
          <ModernSelect
            v-model="typeFilter"
            :options="promoTypeSelectOptions"
            :icon="Tag"
          />
          <ModernSelect
            v-model="fundingFilter"
            :options="fundingSelectOptions"
            :icon="Wallet"
          />
        </div>

        <SkeletonBlock v-if="loading" :rows="4" row-height="18px" />
        <div v-else-if="!filteredPromos.length" class="py-6 text-center text-xs text-slateink-400">{{ t.noResults }}</div>
        <div v-else class="overflow-x-auto">
          <table class="data-table">
            <thead>
              <tr>
                <th>{{ t.colPlatform }}</th>
                <th>{{ t.colCampaign }}</th>
                <th>{{ t.colType }}</th>
                <th>{{ t.colFunding }}</th>
                <th>{{ t.colEvidence }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in filteredPromos" :key="p.promo_id">
                <td class="text-sky-300 font-medium whitespace-nowrap">{{ formatPlatformName(p.platform_id, lang) }}</td>
                <td class="text-slateink-100">{{ lang === "ar" ? p.title_ar : p.title_en }}</td>
                <td class="whitespace-nowrap">
                  <span class="rounded bg-graphite-850 border border-graphite-700 px-2 py-0.5 text-[11px] text-slateink-200">
                    {{ formatPromoType(p.promo_type, lang) }}
                  </span>
                </td>
                <td class="text-amber-300 whitespace-nowrap">{{ formatFundingSource(p.funding_source, lang) }}</td>
                <td>
                  <EpistemicBadge :info-class="p.information_class" :evidence-id="p.evidence_id" />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- M20 Consumer Panel Status Card -->
      <div class="surface-card p-5 space-y-2.5">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-sm font-semibold">{{ lang === "ar" ? "حالة لجنة المستهلكين الموافِقين M20" : "M20 Consented Consumer Panel Status" }}</h2>
          <span class="rounded bg-amber-950/60 border border-amber-700/70 px-2.5 py-0.5 text-[11px] text-amber-300">
            SAR-020: {{ formatSarStatus(promoData?.panel_summary?.sar_status, lang) }}
          </span>
        </div>
        <p class="text-xs text-slateink-300">{{ promoData?.panel_summary?.note }}</p>
        <div class="flex flex-wrap gap-4 pt-1 text-xs font-mono text-slateink-400">
          <span>Active Panelists: n = {{ promoData?.panel_summary?.active_panel_n ?? 0 }}</span>
          <span>Raw Image TTL: ≤ 30 days (AWS me-south-1)</span>
        </div>
      </div>
    </template>

    <!-- TAB 2: Sandboxes & PDPL Compliance Testbench -->
    <template v-else>
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="surface-card p-5 space-y-3">
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "مصنّف العروض ثنائي اللغة (الخليجية والإنجليزية)" : "Bilingual Promo Classifier (Gulf Arabic & English)" }}
          </h2>
          <textarea
            v-model="promoText"
            rows="3"
            class="w-full rounded-md border border-graphite-700 bg-graphite-850 p-2.5 text-xs text-slateink-100 focus:border-emerald-500 focus:outline-none"
          />
          <button type="button" class="btn-primary h-9" @click="runPromoClassify">
            {{ lang === "ar" ? "تصنيف العرض ومصدر التمويل" : "Classify Offer & Funding Disclosure" }}
          </button>
          <div v-if="promoResult" class="surface-sub p-3.5 text-xs grid grid-cols-1 sm:grid-cols-3 gap-2">
            <div>
              <p class="text-[10px] text-slateink-400">{{ t.colType }}</p>
              <p class="font-medium text-emerald-300 mt-0.5">{{ formatPromoType(promoResult.promo_type, lang) }}</p>
            </div>
            <div>
              <p class="text-[10px] text-slateink-400">Value / Code</p>
              <p class="font-mono text-slateink-100 mt-0.5">{{ promoResult.discount_value_text || "—" }} / {{ promoResult.promo_code || "—" }}</p>
            </div>
            <div>
              <p class="text-[10px] text-slateink-400">{{ t.colFunding }}</p>
              <p class="font-medium text-amber-300 mt-0.5">{{ formatFundingSource(promoResult.funding_source, lang) }}</p>
            </div>
          </div>
        </div>

        <div class="surface-card p-5 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 class="text-sm font-semibold">
              {{ lang === "ar" ? "مختبر تنقيح البيانات الشخصية M20 في البحرين" : "In-Bahrain M20 PII Redaction Sandbox (AWS me-south-1)" }}
            </h2>
            <span class="rounded bg-amber-950/70 border border-amber-700/70 px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wider text-amber-300">
              SYNTHETIC SAMPLE
            </span>
          </div>
          <textarea
            v-model="piiSampleText"
            rows="3"
            class="w-full rounded-md border border-graphite-700 bg-graphite-850 p-2.5 text-xs text-slateink-100 focus:border-emerald-500 focus:outline-none"
          />
          <button type="button" class="btn-sky h-9" @click="runTextRedact">
            {{ lang === "ar" ? "تشغيل محرك التنقيح PDPL" : "Run PDPL Redaction Engine" }}
          </button>
          <div v-if="redactResult" class="surface-sub p-3 text-xs space-y-2">
            <div class="flex flex-wrap gap-1.5">
              <span
                v-for="tag in redactResult.pii_tags_detected"
                :key="tag"
                class="rounded bg-amber-950/70 border border-amber-700/60 px-2 py-0.5 font-mono text-[10px] text-amber-300"
              >
                {{ tag }}
              </span>
            </div>
            <pre class="whitespace-pre-wrap font-mono text-slateink-200">{{ redactResult.redacted_text }}</pre>
          </div>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <section class="surface-card p-5 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 class="text-sm font-semibold">M20 Receipt PNG EXIF Strip &amp; Blackout Mask Preview</h2>
            <span class="rounded bg-amber-950/70 border border-amber-700/70 px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wider text-amber-300">
              SYNTHETIC SAMPLE
            </span>
          </div>
          <input type="file" accept="image/png,image/jpeg" class="block w-full text-xs text-slateink-300" @change="handleImageSelect" />
          <input v-model="imageHintText" type="text" placeholder="OCR hint text" class="input-control" />
          <button type="button" :disabled="!selectedImageFile" class="btn-sky h-9" @click="runImageRedact">
            Redact &amp; Strip EXIF Preview
          </button>
          <div v-if="imageRedactRes" class="surface-sub p-3 text-xs space-y-2">
            <p class="font-mono text-emerald-300">
              EXIF Stripped: {{ imageRedactRes.exif_stripped }} · Masked Boxes: {{ imageRedactRes.boxes_masked }} · SHA256: {{ imageRedactRes.image_sha256.slice(0, 14) }}...
            </p>
            <img :src="`data:image/png;base64,${imageRedactRes.redacted_png_base64}`" alt="Redacted receipt preview" class="max-h-40 rounded border border-graphite-700" />
          </div>
        </section>

        <section class="surface-card p-5 space-y-3">
          <h2 class="text-sm font-semibold">PDPL Law No. 30/2018 Panelist Consent Lifecycle</h2>
          <div class="flex flex-wrap gap-2 text-xs">
            <button type="button" class="btn-primary h-8" @click="registerPanelist">1. Register Consenting</button>
            <button type="button" :disabled="!activeMemberUuid" class="btn-sky h-8" @click="submitPanelSandbox">2. Sandbox Receipt</button>
            <button type="button" :disabled="!activeMemberUuid" class="btn-secondary h-8" @click="exportPanelData">3. Export PDPL</button>
            <button type="button" :disabled="!activeMemberUuid" class="btn-danger h-8" @click="erasePanelMember">4. Revoke &amp; Erase</button>
          </div>

          <div v-if="pdplSummary" class="surface-sub p-3 text-xs space-y-2">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span class="font-medium text-emerald-300">{{ pdplSummary.action }}</span>
              <span class="font-mono text-[11px] text-slateink-400">{{ pdplSummary.ref }}</span>
            </div>
            <p class="text-slateink-300">{{ pdplSummary.detail }}</p>
            <button type="button" class="text-[11px] font-mono text-sky-300 hover:underline" @click="showRawPdpl = !showRawPdpl">
              {{ showRawPdpl ? "Hide Raw JSON" : "View Raw JSON" }}
            </button>
            <pre v-if="showRawPdpl" class="mt-2 pt-2 border-t border-graphite-800 text-[11px] font-mono text-slateink-300 overflow-x-auto max-h-40">{{ pdplLog }}</pre>
          </div>
        </section>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { Building2, Tag, Wallet } from "lucide-vue-next";
import {
  formatFundingSource,
  formatPlatformName,
  formatPromoType,
  formatSarStatus,
} from "~/composables/useFormatters";

const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();
const { notify } = useToast();

const loading = ref(true);
const activeTab = ref<"campaigns" | "sandboxes">("campaigns");
const promoData = ref<any>(null);

const promoSearch = ref("");
const platformFilter = ref("");
const typeFilter = ref("");
const fundingFilter = ref("");

const hasPromoFilters = computed(() => !!(promoSearch.value || platformFilter.value || typeFilter.value || fundingFilter.value));

const promoPlatforms = computed(() => {
  const set = new Set<string>();
  for (const p of promoData.value?.promotions || []) if (p.platform_id) set.add(p.platform_id);
  return Array.from(set);
});

const promoTypes = computed(() => {
  const set = new Set<string>();
  for (const p of promoData.value?.promotions || []) if (p.promo_type) set.add(p.promo_type);
  return Array.from(set);
});

const fundingOptions = computed(() => {
  const set = new Set<string>();
  for (const p of promoData.value?.promotions || []) if (p.funding_source) set.add(p.funding_source);
  return Array.from(set);
});

const promoPlatformSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colPlatform})` },
  ...promoPlatforms.value.map((pid) => ({ value: pid, label: formatPlatformName(pid, lang.value) })),
]);

const promoTypeSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colType})` },
  ...promoTypes.value.map((pt) => ({ value: pt, label: formatPromoType(pt, lang.value) })),
]);

const fundingSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colFunding})` },
  ...fundingOptions.value.map((fs) => ({ value: fs, label: formatFundingSource(fs, lang.value) })),
]);

const filteredPromos = computed(() => {
  const q = promoSearch.value.trim().toLowerCase();
  return (promoData.value?.promotions || []).filter((p: any) => {
    if (platformFilter.value && p.platform_id !== platformFilter.value) return false;
    if (typeFilter.value && p.promo_type !== typeFilter.value) return false;
    if (fundingFilter.value && p.funding_source !== fundingFilter.value) return false;
    if (q && !`${p.title_en} ${p.title_ar} ${p.platform_id}`.toLowerCase().includes(q)) return false;
    return true;
  });
});

function clearPromoFilters() {
  promoSearch.value = "";
  platformFilter.value = "";
  typeFilter.value = "";
  fundingFilter.value = "";
}

const promoText = ref("توصيل مجاني وخصم 25% لحاملي بطاقة بنك الهلال فيزا — كود PEARL25");
const promoResult = ref<any>(null);
const piiSampleText = ref("Customer: Ahmed Ali\nPhone: +973 1000 0000\nAddress: Flat 4, Building 120, Block 340\nCard: **** 8899\nSubtotal: 4.500 BHD");
const redactResult = ref<any>(null);
const selectedImageFile = ref<File | null>(null);
const imageHintText = ref("Customer: Sara (+973 1000 0000) Total: BHD 4.500");
const imageRedactRes = ref<any>(null);
const activeMemberUuid = ref("");
const pdplLog = ref("");
const pdplSummary = ref<{ action: string; ref: string; detail: string } | null>(null);
const showRawPdpl = ref(false);

function handleImageSelect(ev: Event) {
  const input = ev.target as HTMLInputElement;
  selectedImageFile.value = input.files?.[0] || null;
}

async function runImageRedact() {
  if (!selectedImageFile.value) return;
  const fd = new FormData();
  fd.append("file", selectedImageFile.value);
  fd.append("ocr_text_hint", imageHintText.value);
  imageRedactRes.value = await apiFetch("/promotions/panel/redact-image", { method: "POST", body: fd });
}

async function registerPanelist() {
  const res = await apiFetch<any>("/panel/members", {
    method: "POST",
    body: { governorate: "CAPITAL", primary_platform_id: "PLAT-BH-SWIFTBITE", preferred_language: "ar" },
  });
  activeMemberUuid.value = res.member_uuid;
  pdplLog.value = JSON.stringify(res, null, 2);
  pdplSummary.value = {
    action: "Panelist Registered",
    ref: res.member_uuid,
    detail: `Consent status: ${res.consent_status} · AWS me-south-1 partition active.`,
  };
  notify("Consenting panelist registered", "success");
}

async function submitPanelSandbox() {
  if (!activeMemberUuid.value) return;
  try {
    const res = await apiFetch<any>("/panel/submissions", {
      method: "POST",
      body: {
        member_uuid: activeMemberUuid.value,
        platform_id: "PLAT-BH-SWIFTBITE",
        submission_type: "NOTIFICATION",
        customer_state: "subscriber",
        ocr_raw_text: `Customer: Demo (+973 1000 0000) Free delivery on SwiftBite! ${Date.now()}`,
        is_sandbox: true,
      },
    });
    pdplLog.value = JSON.stringify(res, null, 2);
    pdplSummary.value = {
      action: "Sandbox Receipt Ingested & Redacted",
      ref: res.submission_id || activeMemberUuid.value,
      detail: `PII stripped before persistence.`,
    };
  } catch (err: any) {
    pdplLog.value = JSON.stringify(err?.data || { error: "Submission blocked" }, null, 2);
    pdplSummary.value = { action: "Submission Guarded", ref: activeMemberUuid.value, detail: err?.data?.detail || "Blocked by policy" };
  }
}

async function exportPanelData() {
  if (!activeMemberUuid.value) return;
  const res = await apiFetch<any>(`/panel/members/${activeMemberUuid.value}/export`);
  pdplLog.value = JSON.stringify(res, null, 2);
  pdplSummary.value = {
    action: "PDPL Portable Data Export Generated",
    ref: activeMemberUuid.value,
    detail: `Exported member record and ${(res.submissions || []).length} redacted submissions.`,
  };
}

async function erasePanelMember() {
  if (!activeMemberUuid.value) return;
  const res = await apiFetch<any>(`/panel/members/${activeMemberUuid.value}`, { method: "DELETE" });
  pdplLog.value = JSON.stringify(res, null, 2);
  pdplSummary.value = {
    action: "Consent Revoked & Record Erased",
    ref: activeMemberUuid.value,
    detail: "PDPL Law No. 30/2018 right-to-erasure completed.",
  };
  promoData.value = await apiFetch("/promotions");
  notify("Panelist erased under PDPL", "info");
}

async function runPromoClassify() {
  promoResult.value = await apiFetch("/promotions/classify", {
    method: "POST",
    body: { text: promoText.value },
  });
}

async function runTextRedact() {
  redactResult.value = await apiFetch("/promotions/panel/redact-text", {
    method: "POST",
    body: { raw_text: piiSampleText.value },
  });
}

onMounted(async () => {
  try {
    promoData.value = await apiFetch("/promotions");
  } finally {
    loading.value = false;
  }
});
</script>
