<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-start justify-between gap-3">
      <div>
        <NuxtLink to="/coverage" class="text-xs font-mono text-sky-400 hover:underline">
          ← {{ t.navCoverage }}
        </NuxtLink>
        <h1 class="mt-2 text-xl font-semibold text-slateink-100">
          {{ lang === "ar" ? (profile?.brand?.name_ar || profile?.brand?.name_en) : profile?.brand?.name_en }}
          <span v-if="lang === 'en' && profile?.brand?.name_ar" class="ms-2 text-sm font-normal text-slateink-400">
            ({{ profile.brand.name_ar }})
          </span>
        </h1>
        <div class="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slateink-400">
          <span class="rounded bg-graphite-850 border border-graphite-700 px-2 py-0.5 font-mono text-[11px] text-slateink-200">
            {{ profile?.brand?.primary_category }}
          </span>
          <span class="rounded bg-graphite-850 border border-graphite-700 px-2 py-0.5 font-mono text-[11px] text-slateink-300">
            {{ profile?.country_code || "BH" }}
          </span>
          <span v-if="profile?.restaurant_id" class="font-mono text-[11px] text-slateink-500">
            ID: {{ profile.restaurant_id }}
          </span>
          <span v-if="profile?.is_cloud_kitchen_brand" class="rounded bg-amber-950 border border-amber-700/60 px-2 py-0.5 text-[11px] text-amber-300">
            {{ lang === "ar" ? "حماية المطبخ السحابي مفعّلة" : "Cloud Kitchen Guard Active" }}
          </span>
        </div>
      </div>

      <!-- Registry identity badge is strictly Verified when backed by registry evidence -->
      <EpistemicBadge
        v-if="profile"
        info-class="Verified"
        admiralty="A1"
        :evidence-id="profile.evidence_id"
      />
    </div>

    <div v-if="loading" class="surface-card p-6">
      <SkeletonBlock :rows="4" row-height="18px" />
    </div>
    <div v-else-if="loadError" class="surface-card p-5 text-xs text-rose-300">
      {{ loadError }}
    </div>

    <template v-else-if="profile">
      <!-- Corporate Ownership & Identity -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="surface-card p-5 space-y-3">
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-sm font-semibold">
              {{ lang === "ar" ? "التحقق من الملكية والسجل التجاري M13" : "M13 Ownership & CR Verification" }}
            </h2>
            <EpistemicBadge
              :info-class="profile.ownership.verification_status === 'Verified' ? 'Verified' : 'Hypothesis'"
              :evidence-id="profile.ownership.relationships?.[0]?.evidence_id || null"
            />
          </div>
          <p class="text-xs text-slateink-300">
            {{ lang === "ar" ? "المجموعة المالكة:" : "Holding Group:" }}
            <span class="text-slateink-100 font-medium">
              {{ profile.ownership.group_name_en || (lang === "ar" ? "مستقل / غير مرتبط" : "Independent / Unlinked") }}
            </span>
          </p>
          <p class="text-xs text-slateink-300">
            {{ lang === "ar" ? "الكيان القانوني (سجلات):" : "Legal CR Entity:" }}
            <span class="font-mono">
              {{ profile.ownership.company_legal_name || (lang === "ar" ? "بانتظار مطابقة السجل التجاري" : "Pending Commercial Registry (CR) Lookup") }}
            </span>
            <span v-if="profile.ownership.sijilat_cr_no" class="ms-2 text-sky-300">({{ profile.ownership.sijilat_cr_no }})</span>
          </p>
        </div>

        <div class="surface-card p-5 space-y-2.5">
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "المعرفات الموحدة ثنائية اللغة" : "Bilingual Normalized Identifiers" }}
          </h2>
          <p class="text-xs font-mono text-slateink-300">EN Norm: {{ profile.brand.normalized_en }}</p>
          <p class="text-xs font-mono text-slateink-300">AR Norm: {{ profile.brand.normalized_ar || "—" }}</p>
          <p class="text-xs text-slateink-400">
            {{ lang === "ar" ? "القوائم المرصودة بالمنصات:" : "Platform Listings Observed:" }} {{ profile.platform_listings.length }}
          </p>
        </div>
      </div>

      <!-- Physical Branches & Bahrain Block Anchors -->
      <section class="surface-card p-5 space-y-3">
        <h2 class="text-sm font-semibold">
          {{ lang === "ar" ? `الفروع الفعلية والمجمعات (${profile.branches.length})` : `Physical Branches & Bahrain Block Locations (${profile.branches.length})` }}
        </h2>
        <div class="overflow-x-auto">
          <table class="data-table">
            <thead>
              <tr>
                <th>{{ lang === "ar" ? "اسم الفرع (EN / AR)" : "Branch Name (EN / AR)" }}</th>
                <th>{{ t.colGovernorate }}</th>
                <th>{{ t.colBlock }}</th>
                <th>{{ lang === "ar" ? "الإحداثيات" : "Coordinates" }}</th>
                <th>{{ t.colEvidence }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="b in profile.branches" :key="b.branch_id">
                <td class="text-slateink-100">{{ b.branch_name_en }} · {{ b.branch_name_ar || "—" }}</td>
                <td class="text-slateink-200 whitespace-nowrap">{{ formatGovernorate(b.governorate, lang) }}</td>
                <td class="font-mono tabular-nums">{{ b.block_no ?? "—" }}</td>
                <td class="font-mono text-slateink-400 tabular-nums">{{ b.latitude }}, {{ b.longitude }}</td>
                <td>
                  <EpistemicBadge info-class="Verified" admiralty="A1" :evidence-id="b.evidence_id" />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- M05 Interactive Cross-Platform Menu Product Matching Guard -->
      <section class="surface-card p-5 space-y-3">
        <h2 class="text-sm font-semibold">
          {{ lang === "ar" ? "مطابق المنتجات ثنائي اللغة M05 (حماية الوجبة مقابل الفردي)" : "M05 Bilingual Product Matcher (Meal vs Single & Modifier Guard)" }}
        </h2>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <input
            v-model="leftProd"
            type="text"
            placeholder="Left item (e.g. Double Beef Burger)"
            class="input-control"
          />
          <input
            v-model="rightProd"
            type="text"
            placeholder="Right item (e.g. Double Cheese Burger)"
            class="input-control"
          />
        </div>
        <button type="button" class="btn-sky h-9" @click="checkProductMatch">
          {{ lang === "ar" ? "تقييم تطابق المنتج (الدقة ≥ 0.95)" : "Score Product Pair (Precision >= 0.95 Gate)" }}
        </button>
        <div v-if="matchResult" class="surface-sub p-3 font-mono text-xs flex flex-wrap items-center gap-3">
          <span>
            Band:
            <strong :class="matchResult.band === 'AUTO_MATCH' ? 'text-emerald-300' : 'text-amber-300'">{{ matchResult.band }}</strong>
          </span>
          <span>Score: {{ matchResult.score }}</span>
          <span class="text-slateink-300">Reason: {{ matchResult.reason }}</span>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { formatGovernorate } from "~/composables/useFormatters";

const route = useRoute();
const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();

const loading = ref(true);
const profile = ref<any>(null);
const loadError = ref("");
const leftProd = ref("Double Beef Burger");
const rightProd = ref("Double Cheese Burger");
const matchResult = ref<any>(null);

async function loadProfile() {
  loading.value = true;
  loadError.value = "";
  try {
    profile.value = await apiFetch<any>(`/restaurants/${route.params.id}`);
  } catch (err: any) {
    loadError.value = err?.data?.detail || "Restaurant record not found.";
  } finally {
    loading.value = false;
  }
}

async function checkProductMatch() {
  matchResult.value = await apiFetch("/restaurants/product-match", {
    method: "POST",
    body: {
      left_name: leftProd.value,
      right_name: rightProd.value,
      left_category: profile.value?.brand?.primary_category || "Burgers",
      right_category: profile.value?.brand?.primary_category || "Burgers",
    },
  });
}

onMounted(loadProfile);
</script>
