<template>
  <div class="space-y-6">
    <div class="border-b border-graphite-800 pb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-xl font-semibold text-slateink-100">{{ t.navCoverage }} (KIQ-03 · M01–M03)</h1>
        <p class="mt-1 text-xs text-slateink-400">
          {{ summary?.sample_frame || t.pageSubCoverage }}
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <button type="button" :disabled="scanning" class="btn-primary h-9" @click="scanCandidates">
          {{ scanning ? "..." : (lang === "ar" ? "فحص تطابق الكيانات (المرحلة ٢)" : "Scan Candidate Matches (Stage 2)") }}
        </button>
        <button type="button" :disabled="syncing" class="btn-sky h-9" @click="syncOpenData">
          {{ syncing ? "..." : t.syncOpenData }}
        </button>
      </div>
    </div>

    <div v-if="scanResult" class="surface-sub p-3 text-xs font-mono text-emerald-300">
      Stage 2 Entity Review Assistant scanned {{ scanResult.branches_scanned }} branch(es) -> Proposed {{ scanResult.new_review_pairs_proposed }} review pair(s) (Zero auto-merges without human approval).
    </div>

    <div v-if="syncResult" class="surface-sub p-3 text-xs font-mono text-emerald-300">
      Sync Run {{ syncResult.run_id }} -> {{ syncResult.run_status }} | Ingested: {{ syncResult.records_ingested }} | Changes: {{ syncResult.changes_detected }}
    </div>

    <!-- Separate Counts -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="surface-card p-4">
        <p class="text-[11px] uppercase text-slateink-400">{{ lang === "ar" ? "العلامات التجارية المميزة" : "Distinct Brands" }}</p>
        <p class="mt-1.5 font-mono text-2xl font-semibold tabular-nums">{{ summary?.counts.distinct_brands ?? 0 }}</p>
      </div>
      <div class="surface-card p-4">
        <p class="text-[11px] uppercase text-slateink-400">{{ lang === "ar" ? "المطاعم المرجعية" : "Canonical Restaurants" }}</p>
        <p class="mt-1.5 font-mono text-2xl font-semibold tabular-nums">{{ summary?.counts.canonical_restaurants ?? 0 }}</p>
      </div>
      <div class="surface-card p-4">
        <p class="text-[11px] uppercase text-slateink-400">{{ lang === "ar" ? "الفروع الفعلية" : "Physical Branches" }}</p>
        <p class="mt-1.5 font-mono text-2xl font-semibold text-emerald-400 tabular-nums">{{ summary?.counts.physical_branches ?? 0 }}</p>
      </div>
      <div class="surface-card p-4">
        <p class="text-[11px] uppercase text-slateink-400">{{ lang === "ar" ? "بانتظار مراجعة التطابق" : "Pending Entity Review" }}</p>
        <p class="mt-1.5 font-mono text-2xl font-semibold text-amber-300 tabular-nums">{{ summary?.counts.pending_entity_reviews ?? 0 }}</p>
      </div>
    </div>

    <!-- Governorate Chart & Human Entity Review Queue / Merge Audit -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <div class="surface-card p-5 space-y-2">
        <div class="flex items-center justify-between">
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "الفروع حسب محافظات البحرين (انقر للتصفية)" : "Branches by Bahrain Governorate (Click bar to filter)" }}
          </h2>
          <button
            v-if="govFilter"
            type="button"
            class="chip-active"
            @click="toggleGovFromChart(govFilter)"
          >
            {{ formatGovernorate(govFilter, lang) }} ×
          </button>
        </div>
        <EChartBox :option="govChartOption" height="250px" @chart-click="onGovChartClick" />
      </div>

      <div class="surface-card p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-graphite-800 pb-2.5">
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "طابور مراجعة التطابق وسجل الدمج (الدقة ≥ 0.98)" : "Entity Review Queue & Audit Ledger (Precision >= 0.98)" }}
          </h2>
          <div class="flex items-center gap-1">
            <button type="button" :class="reviewTab === 'queue' ? 'chip-active' : 'chip'" @click="reviewTab = 'queue'">
              {{ lang === "ar" ? "الطلبات" : "Queue" }} ({{ reviewData?.pairs?.length ?? 0 }})
            </button>
            <button type="button" :class="reviewTab === 'audits' ? 'chip-active' : 'chip'" @click="reviewTab = 'audits'">
              {{ lang === "ar" ? "سجل الدمج" : "Merge Ledger" }} ({{ reviewData?.merge_audits?.length ?? 0 }})
            </button>
          </div>
        </div>

        <template v-if="reviewTab === 'queue'">
          <div v-if="!reviewData?.pairs?.length" class="text-xs text-slateink-400 py-4">
            {{ lang === "ar" ? "لا توجد أزواج غير مؤكدة بانتظار المراجعة." : "No uncertain entity pairs currently pending review." }}
          </div>
          <div v-else class="space-y-2.5 max-h-[250px] overflow-y-auto pe-1">
            <div v-for="pair in reviewData.pairs" :key="pair.pair_id" class="surface-sub p-3 text-xs space-y-2">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="font-mono text-[11px] text-amber-300">
                  Score: {{ Number(pair.match_score).toFixed(2) }} · {{ pair.decision }}
                </span>
                <div v-if="pair.features" class="flex flex-wrap gap-1 font-mono text-[10px] text-slateink-400">
                  <span v-if="pair.features.en_sim !== undefined" class="rounded bg-graphite-900 px-1.5 py-0.5">
                    EN {{ Number(pair.features.en_sim).toFixed(2) }}
                  </span>
                  <span v-if="pair.features.ar_sim !== undefined" class="rounded bg-graphite-900 px-1.5 py-0.5">
                    AR {{ Number(pair.features.ar_sim).toFixed(2) }}
                  </span>
                  <span v-if="pair.features.block_match !== undefined" class="rounded bg-graphite-900 px-1.5 py-0.5">
                    Blk {{ pair.features.block_match ? "✓" : "—" }}
                  </span>
                </div>
              </div>

              <!-- Side-by-side differentiating branch context -->
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <div class="rounded bg-graphite-900/70 border border-graphite-800 p-2">
                  <p class="font-medium text-slateink-100">{{ pair.left_name_en }}</p>
                  <p v-if="pair.left_name_ar" class="text-slateink-300 mt-0.5">{{ pair.left_name_ar }}</p>
                  <p class="font-mono text-[10px] text-slateink-400 mt-1">
                    {{ formatGovernorate(pair.left_governorate, lang) }} · Blk {{ pair.left_block_no ?? "—" }} · {{ pair.left_branch_id }}
                  </p>
                </div>
                <div class="rounded bg-graphite-900/70 border border-graphite-800 p-2">
                  <p class="font-medium text-slateink-100">{{ pair.right_name_en }}</p>
                  <p v-if="pair.right_name_ar" class="text-slateink-300 mt-0.5">{{ pair.right_name_ar }}</p>
                  <p class="font-mono text-[10px] text-slateink-400 mt-1">
                    {{ formatGovernorate(pair.right_governorate, lang) }} · Blk {{ pair.right_block_no ?? "—" }} · {{ pair.right_branch_id }}
                  </p>
                </div>
              </div>

              <div v-if="pair.decision === 'PENDING'" class="flex gap-2">
                <button type="button" class="btn-primary !py-1" @click="decidePair(pair.pair_id, 'MERGED')">
                  {{ lang === "ar" ? "اعتماد الدمج" : "Approve Merge" }}
                </button>
                <button type="button" class="btn-danger !py-1" @click="decidePair(pair.pair_id, 'REJECTED')">
                  {{ lang === "ar" ? "رفض" : "Reject" }}
                </button>
              </div>
            </div>
          </div>
        </template>

        <template v-else>
          <div v-if="!reviewData?.merge_audits?.length" class="text-xs text-slateink-400 py-4">
            {{ lang === "ar" ? "لا توجد عمليات دمج مسجلة بعد." : "No entity merges recorded yet." }}
          </div>
          <div v-else class="space-y-2 max-h-[250px] overflow-y-auto pe-1">
            <div v-for="aud in reviewData.merge_audits" :key="aud.merge_id" class="surface-sub p-2.5 text-xs flex flex-wrap items-center justify-between gap-2">
              <div class="min-w-0">
                <p class="font-mono text-[11px] text-slateink-200 truncate">
                  {{ aud.canonical_restaurant_id }} ⇐ {{ aud.merged_restaurant_id }}
                </p>
                <p class="text-[10px] text-slateink-400 font-mono">
                  {{ aud.merge_method }} · {{ aud.is_undone ? `UNDONE (${aud.undo_reason || ""})` : "ACTIVE MERGE" }}
                </p>
              </div>
              <button
                v-if="!aud.is_undone"
                type="button"
                class="btn-danger !py-1 !px-2.5 !text-[11px]"
                @click="undoMergeAction(aud.merge_id)"
              >
                {{ lang === "ar" ? "التراجع عن الدمج" : "Undo Merge" }}
              </button>
            </div>
          </div>
        </template>
      </div>
    </div>

    <!-- Bilingual Restaurant Directory with Multi-Facet Filters, Sorting & Pagination -->
    <section class="surface-card p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-sm font-semibold">
            {{ lang === "ar" ? "دليل المطاعم المرجعي ثنائي اللغة" : "Canonical Bilingual Restaurant Directory" }}
          </h2>
          <p class="text-[11px] text-slateink-400 font-mono mt-0.5">
            {{
              totalCount
                ? `${t.showingPrefix} ${offset + 1}–${Math.min(offset + restaurants.length, totalCount)} ${t.ofWord} ${totalCount}`
                : `${t.showingPrefix} 0 ${t.ofWord} 0`
            }}
          </p>
        </div>
        <button
          v-if="hasActiveFilters"
          type="button"
          class="btn-secondary !h-8 !text-[11px]"
          @click="resetFilters"
        >
          {{ t.clearFilters }}
        </button>
      </div>

      <!-- Filter Bar -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <input
          v-model="searchQ"
          type="text"
          :placeholder="lang === 'ar' ? 'ابحث بالعربية أو الإنجليزية أو المجمع...' : 'Search EN / AR name or block...'"
          class="input-control"
        />
        <ModernSelect
          v-model="govFilter"
          :options="govSelectOptions"
          :icon="MapPin"
          @change="onFilterChange"
        />
        <ModernSelect
          v-model="catFilter"
          :options="catSelectOptions"
          :icon="Tag"
          searchable
          :min-menu-width="260"
          @change="onFilterChange"
        />
        <ModernSelect
          v-model="pageSize"
          :options="pageSizeOptions"
          :icon="ListFilter"
          :min-menu-width="190"
          @change="onFilterChange"
        />
      </div>

      <SkeletonBlock v-if="loadingTable" :rows="6" row-height="18px" />
      <div v-else-if="!restaurants.length" class="text-xs text-slateink-400 py-6 text-center">
        {{ hasActiveFilters ? t.noResults : `Click "${t.syncOpenData}" above to ingest bilingual outlets from data.gov.bh.` }}
      </div>
      <div v-else class="overflow-x-auto">
        <table class="data-table">
          <thead>
            <tr>
              <th>
                <button type="button" class="inline-flex items-center gap-1 hover:text-slateink-100" @click="toggleSort('name_en')">
                  <span>{{ t.colEnglishName }}</span>
                  <span class="font-mono text-[10px]">{{ sortIndicator('name_en') }}</span>
                </button>
              </th>
              <th>{{ t.colArabicName }}</th>
              <th>
                <button type="button" class="inline-flex items-center gap-1 hover:text-slateink-100" @click="toggleSort('category')">
                  <span>{{ t.colCategory }}</span>
                  <span class="font-mono text-[10px]">{{ sortIndicator('category') }}</span>
                </button>
              </th>
              <th>
                <button type="button" class="inline-flex items-center gap-1 hover:text-slateink-100" @click="toggleSort('governorate')">
                  <span>{{ t.colGovernorate }}</span>
                  <span class="font-mono text-[10px]">{{ sortIndicator('governorate') }}</span>
                </button>
              </th>
              <th>
                <button type="button" class="inline-flex items-center gap-1 hover:text-slateink-100" @click="toggleSort('block_no')">
                  <span>{{ t.colBlock }}</span>
                  <span class="font-mono text-[10px]">{{ sortIndicator('block_no') }}</span>
                </button>
              </th>
              <th>{{ t.colEvidence }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in restaurants" :key="r.branch_id">
              <td class="text-slateink-100 font-medium">
                <NuxtLink :to="`/restaurants/${r.restaurant_id}`" class="text-sky-300 hover:underline">
                  {{ r.name_en }}
                </NuxtLink>
              </td>
              <td class="text-slateink-200">{{ r.name_ar || "—" }}</td>
              <td class="font-mono text-slateink-300">{{ r.category }}</td>
              <td class="text-slateink-200 whitespace-nowrap">{{ formatGovernorate(r.governorate, lang) }}</td>
              <td class="font-mono tabular-nums">{{ r.block_no ?? "—" }}</td>
              <td>
                <EpistemicBadge info-class="Verified" admiralty="A1" :evidence-id="r.evidence_id" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Pagination Bar -->
      <div v-if="totalCount > pageSize" class="flex items-center justify-between pt-2 border-t border-graphite-800 text-xs">
        <span class="font-mono text-slateink-400">
          Page {{ currentPage }} / {{ totalPages }}
        </span>
        <div class="flex items-center gap-2">
          <button type="button" :disabled="offset === 0" class="btn-secondary !py-1" @click="prevPage">
            {{ t.previous }}
          </button>
          <button type="button" :disabled="offset + pageSize >= totalCount" class="btn-secondary !py-1" @click="nextPage">
            {{ t.next }}
          </button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ListFilter, MapPin, Tag } from "lucide-vue-next";
import { formatGovernorate } from "~/composables/useFormatters";

const { t, lang } = useI18nBilingual();
const { apiFetch } = useApi();
const { notify } = useToast();

const summary = ref<any>(null);
const reviewData = ref<any>(null);
const reviewTab = ref<"queue" | "audits">("queue");
const restaurants = ref<any[]>([]);
const totalCount = ref(0);
const facets = ref<{ governorates: string[]; categories: string[] }>({ governorates: [], categories: [] });

const searchQ = ref("");
const govFilter = ref("");
const catFilter = ref("");
const sortBy = ref("name_en");
const sortDir = ref<"asc" | "desc">("asc");
const pageSize = ref(25);
const offset = ref(0);

const loadingTable = ref(true);
const syncing = ref(false);
const scanning = ref(false);
const syncResult = ref<any>(null);
const scanResult = ref<any>(null);

const hasActiveFilters = computed(() => !!(searchQ.value || govFilter.value || catFilter.value));

const govSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colGovernorate})` },
  ...facets.value.governorates.map((gov) => ({
    value: gov,
    label: formatGovernorate(gov, lang.value),
  })),
]);

const catSelectOptions = computed(() => [
  { value: "", label: `${t.value.all} (${t.value.colCategory})` },
  ...facets.value.categories.map((cat) => ({
    value: cat,
    label: cat,
  })),
]);

const pageSizeOptions = computed(() => [
  { value: 25, label: `25 ${lang.value === "ar" ? "صف / صفحة" : "rows / page"}` },
  { value: 50, label: `50 ${lang.value === "ar" ? "صف / صفحة" : "rows / page"}` },
  { value: 100, label: `100 ${lang.value === "ar" ? "صف / صفحة" : "rows / page"}` },
]);
const currentPage = computed(() => Math.floor(offset.value / pageSize.value) + 1);
const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / pageSize.value)));

const allGovernorates = ["CAPITAL", "MUHARRAQ", "NORTHERN", "SOUTHERN"];

const govChartOption = computed(() => {
  const countsMap = new Map<string, number>();
  for (const g of summary.value?.by_governorate || []) {
    countsMap.set((g.governorate || "").toUpperCase(), g.branches);
  }
  return {
    backgroundColor: "transparent",
    tooltip: { trigger: "axis" },
    grid: { top: 28, right: 16, bottom: 28, left: 40 },
    xAxis: {
      type: "category",
      data: allGovernorates.map((g) => formatGovernorate(g, lang.value)),
      axisLabel: { color: "#B8C1D1", fontSize: 11 },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: "#B8C1D1", fontSize: 11 },
      splitLine: { lineStyle: { color: "#232A36" } },
    },
    series: [
      {
        type: "bar",
        barMaxWidth: 44,
        label: { show: true, position: "top", color: "#D8DEE9", fontSize: 11 },
        data: allGovernorates.map((gov) => ({
          value: countsMap.get(gov) ?? 0,
          rawGov: gov,
          itemStyle: {
            color: govFilter.value && govFilter.value !== gov ? "#1E3A5F" : "#38BDF8",
            borderRadius: [4, 4, 0, 0],
          },
        })),
      },
    ],
  };
});

function toggleGovFromChart(rawGov: string) {
  govFilter.value = govFilter.value === rawGov ? "" : rawGov;
  offset.value = 0;
  loadRestaurants();
}

function onGovChartClick(params: any) {
  const rawGov = params?.data?.rawGov || allGovernorates[params?.dataIndex];
  if (rawGov) toggleGovFromChart(rawGov);
}

function sortIndicator(col: string) {
  if (sortBy.value !== col) return "⇅";
  return sortDir.value === "asc" ? "↑" : "↓";
}

function toggleSort(col: string) {
  if (sortBy.value === col) {
    sortDir.value = sortDir.value === "asc" ? "desc" : "asc";
  } else {
    sortBy.value = col;
    sortDir.value = "asc";
  }
  offset.value = 0;
  loadRestaurants();
}

function onFilterChange() {
  offset.value = 0;
  loadRestaurants();
}

function resetFilters() {
  searchQ.value = "";
  govFilter.value = "";
  catFilter.value = "";
  offset.value = 0;
  loadRestaurants();
}

function prevPage() {
  offset.value = Math.max(0, offset.value - pageSize.value);
  loadRestaurants();
}

function nextPage() {
  if (offset.value + pageSize.value < totalCount.value) {
    offset.value += pageSize.value;
    loadRestaurants();
  }
}

let debounceTimer: ReturnType<typeof setTimeout> | null = null;
watch(searchQ, () => {
  if (debounceTimer) clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => {
    offset.value = 0;
    loadRestaurants();
  }, 250);
});

async function loadAll() {
  const [s, rq] = await Promise.all([
    apiFetch<any>("/coverage/summary"),
    apiFetch<any>("/coverage/review-queue"),
  ]);
  summary.value = s;
  reviewData.value = rq;
  await loadRestaurants();
}

async function loadRestaurants() {
  loadingTable.value = true;
  try {
    const qs = new URLSearchParams({
      paginated: "true",
      limit: String(pageSize.value),
      offset: String(offset.value),
      sort_by: sortBy.value,
      sort_dir: sortDir.value,
    });
    if (searchQ.value.trim()) qs.set("q", searchQ.value.trim());
    if (govFilter.value) qs.set("governorate", govFilter.value);
    if (catFilter.value) qs.set("category", catFilter.value);
    const res = await apiFetch<any>(`/coverage/restaurants?${qs.toString()}`);
    restaurants.value = res.items || [];
    totalCount.value = res.total ?? 0;
    if (res.facets) facets.value = res.facets;
  } finally {
    loadingTable.value = false;
  }
}

async function syncOpenData() {
  syncing.value = true;
  try {
    syncResult.value = await apiFetch("/evidence/sync/bahrain-open-data?limit=50", { method: "POST" });
    notify(`Synced ${syncResult.value.records_ingested} records`, "success");
    await loadAll();
  } catch (err: any) {
    notify(err?.data?.detail || "Sync failed", "error");
  } finally {
    syncing.value = false;
  }
}

async function scanCandidates() {
  scanning.value = true;
  try {
    scanResult.value = await apiFetch("/coverage/scan-candidates", { method: "POST" });
    notify(`Proposed ${scanResult.value.new_review_pairs_proposed} review pair(s)`, "info");
    await loadAll();
  } catch (err: any) {
    notify(err?.data?.detail || "Candidate scan failed", "error");
  } finally {
    scanning.value = false;
  }
}

async function decidePair(pairId: string, decision: string) {
  try {
    await apiFetch(`/coverage/review-queue/${pairId}/resolve`, {
      method: "POST",
      body: { decision, reason: "Analyst dashboard review" },
    });
    notify(`Review pair marked ${decision}`, "success");
    await loadAll();
  } catch (err: any) {
    notify(err?.data?.detail || "Review update failed", "error");
  }
}

async function undoMergeAction(mergeId: string) {
  try {
    await apiFetch(`/coverage/merges/${mergeId}/undo`, {
      method: "POST",
      body: { reason: "Analyst reversal from coverage dashboard" },
    });
    notify(`Merge ${mergeId} reversed`, "info");
    await loadAll();
  } catch (err: any) {
    notify(err?.data?.detail || "Undo merge failed", "error");
  }
}

onMounted(loadAll);
onBeforeUnmount(() => {
  if (debounceTimer) clearTimeout(debounceTimer);
});
</script>
