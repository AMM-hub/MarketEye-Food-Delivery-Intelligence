<template>
  <div class="min-h-screen bg-graphite-950 text-slateink-100 flex flex-col md:flex-row">
    <AppSidebar />

    <div class="flex-1 min-w-0 flex flex-col">
      <!-- Unified Top Bar on Mobile (< md) OR when Phone Exec View is active -->
      <header
        class="sticky top-0 z-30 border-b border-graphite-800 bg-graphite-900/95 backdrop-blur px-4 py-2.5 flex items-center justify-between gap-2"
        :class="mobileExecView ? 'flex' : 'flex md:hidden'"
      >
        <div class="flex items-center gap-2.5 min-w-0">
          <button
            type="button"
            class="inline-flex h-8 w-8 items-center justify-center rounded-md border border-graphite-700 bg-graphite-850 text-slateink-200 hover:bg-graphite-800"
            :aria-label="t.openNav"
            @click="toggleSidebar(true)"
          >
            <Menu class="h-4 w-4" />
          </button>
          <span class="truncate font-mono text-xs sm:text-sm font-bold tracking-wider text-slateink-100">
            {{ mobileExecView ? t.mobileBriefTitle : "MARKET EYE" }}
          </span>
        </div>

        <div class="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            class="btn-secondary !px-2.5 !py-1 !text-[11px]"
            @click="lang = lang === 'en' ? 'ar' : 'en'"
          >
            {{ lang === "en" ? "العربية" : "EN" }}
          </button>
          <button
            type="button"
            class="btn-secondary !px-2.5 !py-1 !text-[11px]"
            @click="openAuthModal()"
          >
            <ShieldCheck class="h-3.5 w-3.5 text-emerald-400" />
            <span class="hidden sm:inline">{{ authUser ? authUser.role : t.signInRbac }}</span>
          </button>
          <button
            v-if="mobileExecView"
            type="button"
            class="btn-primary !px-2.5 !py-1 !text-[11px]"
            @click="mobileExecView = false"
          >
            {{ t.exitMobileBrief }}
          </button>
        </div>
      </header>

      <main class="flex-1 min-w-0 flex flex-col">
        <div class="border-b border-violet-800/50 bg-violet-950/35 px-4 sm:px-6 py-2">
          <div class="max-w-[1440px] mx-auto flex flex-wrap items-center justify-between gap-2 text-[11px] text-violet-200">
            <span class="font-medium">
              {{
                lang === "ar"
                  ? "نسخة عرض افتراضية — جميع المنصات والعلامات والبنوك والأرقام هي بيانات اصطناعية تجريبية."
                  : "SYNTHETIC SHOWCASE EDITION — All platforms, brands, banks, and figures are 100% fictional demo fixtures."
              }}
            </span>
            <span class="rounded bg-violet-900/60 border border-violet-700/70 px-2 py-0.5 font-mono text-[10px] text-violet-200">
              {{ lang === "ar" ? "بيانات تجريبية غير حقيقية" : "NO LIVE PLATFORM SCRAPING" }}
            </span>
          </div>
        </div>

        <div class="p-4 sm:p-6 max-w-[1440px] w-full mx-auto flex-1">
          <NuxtPage />
        </div>

        <footer class="border-t border-graphite-800/80 bg-graphite-925/80 px-4 sm:px-6 py-4 mt-4">
          <div class="max-w-[1440px] mx-auto text-[11px] leading-relaxed text-slateink-400">
            Personal portfolio / R&amp;D prototype — not a commercial data broker.
            Fictional showcase names (SwiftBite, DuneDash, PearlDrop, BayExpress, CoralRunner, OasisEdge, GulfCart)
            and restaurant groups are synthetic fixtures only; any resemblance to real entities is coincidental.
            Live metrics remain Unavailable unless a source holds counsel-approved SAR clearance. Synthetic fixtures are
            labelled. Designed around Bahrain PDPL (Law 30/2018) and Competition Law (Law 31/2018) principles — not
            certified or legally approved.
          </div>
        </footer>
      </main>
    </div>

    <EvidenceDrawer />
    <AuthModal />
    <ToastStack />
  </div>
</template>

<script setup lang="ts">
import { Menu, ShieldCheck } from "lucide-vue-next";

const { isRtl, lang, t } = useI18nBilingual();
const { operatingMode, mobileExecView, toggleSidebar, openAuthModal, authUser } = useWorkspace();

useHead(() => ({
  htmlAttrs: {
    dir: isRtl.value ? "rtl" : "ltr",
    lang: lang.value,
  },
}));

onMounted(() => {
  const savedLang = localStorage.getItem("me_lang");
  if (savedLang === "en" || savedLang === "ar") {
    lang.value = savedLang;
  }
  const savedMode = localStorage.getItem("me_mode");
  if (savedMode === "MODE_A" || savedMode === "MODE_B" || savedMode === "MODE_C") {
    operatingMode.value = savedMode;
  }
});

watch(lang, (val) => {
  if (import.meta.client) localStorage.setItem("me_lang", val);
});

watch(operatingMode, (val) => {
  if (import.meta.client) localStorage.setItem("me_mode", val);
});
</script>
