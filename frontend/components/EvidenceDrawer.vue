<template>
  <div
    v-if="activeEvidenceId"
    class="fixed inset-0 z-50 flex justify-end bg-black/75 backdrop-blur-sm"
    @click.self="closeEvidence()"
  >
    <aside
      role="dialog"
      aria-modal="true"
      class="h-full w-full max-w-lg overflow-y-auto bg-graphite-900 border-s border-graphite-700 p-5 sm:p-6 shadow-2xl"
    >
      <div class="flex items-start justify-between gap-3 border-b border-graphite-700 pb-4">
        <div class="min-w-0">
          <p class="text-[11px] font-mono uppercase tracking-wider text-slateink-400">
            {{ t.evidenceDrawerTitle }}
          </p>
          <div class="mt-1 flex items-center gap-2">
            <h3 class="font-mono text-sm sm:text-base font-semibold text-slateink-100 truncate">
              {{ activeEvidenceId }}
            </h3>
            <button
              type="button"
              class="rounded border border-graphite-700 bg-graphite-850 px-2 py-0.5 text-[10px] text-slateink-300 hover:bg-graphite-800 inline-flex items-center gap-1"
              @click="copyEvidenceId"
            >
              <Copy class="h-3 w-3" />
              <span>{{ t.copyId }}</span>
            </button>
          </div>
        </div>
        <button
          type="button"
          class="btn-secondary !px-2.5 !py-1.5"
          @click="closeEvidence()"
        >
          <X class="h-3.5 w-3.5" />
          <span>{{ t.close }}</span>
        </button>
      </div>

      <div v-if="loading" class="mt-6">
        <SkeletonBlock :rows="5" row-height="22px" />
      </div>
      <div v-else-if="errorMsg" class="mt-6 rounded border border-rose-800 bg-rose-950/40 p-3 text-xs text-rose-300">
        {{ errorMsg }}
      </div>
      <div v-else-if="record" class="mt-5 space-y-4 text-xs sm:text-sm">
        <div class="flex flex-wrap items-center gap-2">
          <EpistemicBadge
            :info-class="record.information_class"
            :admiralty="`${record.admiralty_code} · ${record.confidence}`"
          />
          <span class="rounded bg-graphite-800 border border-graphite-700 px-2 py-0.5 font-mono text-xs text-slateink-200">
            {{ record.source_id }}
          </span>
          <span
            v-if="record.is_stale"
            class="rounded bg-amber-950/70 border border-amber-700/60 px-2 py-0.5 text-xs text-amber-300"
          >
            {{ lang === "ar" ? "يتطلب إعادة تحقق" : "Stale / Re-verify" }}
          </span>
        </div>

        <div class="surface-sub p-3.5">
          <p class="text-[11px] uppercase tracking-wider text-slateink-400">
            {{ lang === "ar" ? "الملاحظة الأصلية" : "Original Observation" }}
          </p>
          <p class="mt-1.5 text-xs sm:text-sm leading-relaxed text-slateink-100">{{ record.original_observation }}</p>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <div class="surface-sub p-3">
            <p class="text-slateink-400">{{ lang === "ar" ? "طريقة الجمع" : "Collection Method" }}</p>
            <p class="mt-1 font-mono text-slateink-100">{{ record.collection_method }}</p>
          </div>
          <div class="surface-sub p-3">
            <p class="text-slateink-400">{{ lang === "ar" ? "وقت الالتقاط (UTC)" : "Captured At (UTC)" }}</p>
            <p class="mt-1 font-mono text-slateink-100">{{ formatShortDate(record.captured_at) }}</p>
          </div>
        </div>

        <div class="surface-sub p-3.5">
          <p class="text-[11px] uppercase tracking-wider text-slateink-400">
            {{ lang === "ar" ? "المرجع الرسمي / الرابط" : "Authoritative Reference / URL" }}
          </p>
          <a
            v-if="isHttpUrl(record.source_url_or_ref)"
            :href="record.source_url_or_ref"
            target="_blank"
            rel="noopener noreferrer"
            class="mt-1.5 inline-flex items-center gap-1.5 break-all font-mono text-xs text-sky-300 hover:underline"
          >
            <span>{{ record.source_url_or_ref }}</span>
            <ExternalLink class="h-3.5 w-3.5 shrink-0" />
          </a>
          <p v-else class="mt-1.5 break-all font-mono text-xs text-sky-300">
            {{ record.source_url_or_ref }}
          </p>
        </div>

        <div class="surface-sub p-3.5">
          <p class="text-[11px] uppercase tracking-wider text-slateink-400">
            {{ lang === "ar" ? "الحمولة المهيكلة" : "Structured Payload" }}
          </p>
          <pre class="mt-2 overflow-x-auto font-mono text-xs text-slateink-300">{{ JSON.stringify(record.extracted_content, null, 2) }}</pre>
        </div>
      </div>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { Copy, ExternalLink, X } from "lucide-vue-next";
import { formatShortDate } from "~/composables/useFormatters";

const { activeEvidenceId, closeEvidence, lang } = useWorkspace();
const { t } = useI18nBilingual();
const { apiFetch } = useApi();
const { notify } = useToast();

const loading = ref(false);
const errorMsg = ref("");
const record = ref<any>(null);

function isHttpUrl(refStr: string | null | undefined): boolean {
  return !!refStr && (refStr.startsWith("http://") || refStr.startsWith("https://"));
}

async function copyEvidenceId() {
  if (!activeEvidenceId.value || !import.meta.client) return;
  try {
    await navigator.clipboard.writeText(activeEvidenceId.value);
    notify(`${t.value.copied}: ${activeEvidenceId.value}`, "success", 2500);
  } catch {
    notify(activeEvidenceId.value, "info", 2500);
  }
}

function onKeydown(ev: KeyboardEvent) {
  if (ev.key === "Escape" && activeEvidenceId.value) {
    closeEvidence();
  }
}

onMounted(() => window.addEventListener("keydown", onKeydown));
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown);
  if (import.meta.client) document.body.style.overflow = "";
});

watch(activeEvidenceId, async (newId) => {
  if (import.meta.client) {
    document.body.style.overflow = newId ? "hidden" : "";
  }
  if (!newId) {
    record.value = null;
    return;
  }
  loading.value = true;
  errorMsg.value = "";
  try {
    record.value = await apiFetch(`/evidence/records/${encodeURIComponent(newId)}`);
  } catch (err: any) {
    errorMsg.value = err?.data?.detail || "Unable to load evidence record.";
  } finally {
    loading.value = false;
  }
});
</script>
