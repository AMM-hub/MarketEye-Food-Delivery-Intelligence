<template>
  <div>
    <!-- Backdrop for Mobile Slide-Over Drawer (and Phone Exec View Drawer) -->
    <div
      v-if="sidebarOpen"
      class="fixed inset-0 z-40 bg-black/70 backdrop-blur-sm"
      :class="mobileExecView ? '' : 'md:hidden'"
      @click="toggleSidebar(false)"
    />

    <aside
      class="bg-graphite-900 border-e border-graphite-800 flex flex-col justify-between transition-transform duration-200"
      :class="[
        mobileExecView
          ? sidebarOpen
            ? 'fixed inset-y-0 start-0 z-50 w-72 flex shadow-2xl'
            : 'hidden'
          : sidebarOpen
            ? 'fixed inset-y-0 start-0 z-50 w-72 flex shadow-2xl md:sticky md:top-0 md:h-screen md:w-64 md:shadow-none'
            : 'hidden md:flex md:sticky md:top-0 md:h-screen md:w-64 shrink-0',
      ]"
    >
      <!-- Brand Header -->
      <div class="border-b border-graphite-800 px-4 py-3.5 shrink-0 flex items-start justify-between gap-2">
        <div class="min-w-0">
          <div class="flex items-center gap-2">
            <span class="font-mono text-sm font-bold tracking-widest text-slateink-100">MARKET EYE</span>
            <span class="rounded bg-graphite-800 border border-graphite-700 px-1.5 py-0.5 font-mono text-[10px] text-emerald-400">
              BH · me-south-1
            </span>
          </div>
          <p class="mt-1 text-[11px] text-slateink-400 truncate">{{ t.brandSub }}</p>
        </div>
        <button
          type="button"
          class="rounded p-1 text-slateink-400 hover:bg-graphite-800 hover:text-slateink-100"
          :class="mobileExecView ? '' : 'md:hidden'"
          :aria-label="t.closeNav"
          @click="toggleSidebar(false)"
        >
          <X class="h-4 w-4" />
        </button>
      </div>

      <!-- Scrollable Grouped Navigation -->
      <nav class="flex-1 overflow-y-auto px-3 py-3 space-y-4">
        <div v-for="group in navGroups" :key="group.title" class="space-y-1">
          <p class="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slateink-500">
            {{ group.title }}
          </p>
          <NuxtLink
            v-for="item in group.items"
            :key="item.to"
            :to="item.to"
            class="flex items-center gap-2.5 rounded-md px-2.5 py-2 text-xs text-slateink-300 transition-colors hover:bg-graphite-800/80 hover:text-slateink-100"
            active-class="!bg-graphite-800 !text-slateink-100 font-medium border-s-2 border-emerald-400"
            @click="toggleSidebar(false)"
          >
            <component :is="item.icon" class="h-4 w-4 shrink-0 text-slateink-400" />
            <span class="truncate">{{ item.label }}</span>
          </NuxtLink>
        </div>
      </nav>

      <!-- Sticky Footer Controls -->
      <div class="border-t border-graphite-800 p-3.5 space-y-2.5 text-xs shrink-0 bg-graphite-925/60">
        <div>
          <label class="block text-[10px] font-semibold uppercase tracking-wider text-slateink-400 mb-1.5">
            {{ t.modeLabel }}
          </label>
          <ModernSelect
            v-model="operatingMode"
            :options="modeOptions"
            :icon="SlidersHorizontal"
            size="sm"
            :min-menu-width="230"
          />
        </div>

        <div class="flex items-center gap-1.5">
          <button
            type="button"
            class="btn-secondary flex-1 !h-8 !text-[11px]"
            @click="lang = lang === 'en' ? 'ar' : 'en'"
          >
            <Languages class="h-3.5 w-3.5 text-emerald-400" />
            <span>{{ lang === "en" ? "العربية (RTL)" : "English (LTR)" }}</span>
          </button>
          <button
            type="button"
            class="btn-secondary !h-8 !px-2.5"
            :class="mobileExecView ? '!border-emerald-600/80 !text-emerald-300' : ''"
            :title="t.mobileToggle"
            @click="toggleMobileBrief"
          >
            <Smartphone class="h-3.5 w-3.5" />
          </button>
        </div>

        <!-- Compact RBAC Session Pill (opens AuthModal instead of crowding sidebar) -->
        <div class="pt-1 border-t border-graphite-800">
          <div v-if="authUser" class="surface-sub p-2 flex items-center justify-between gap-2">
            <div class="min-w-0">
              <div class="flex items-center gap-1.5">
                <span class="h-1.5 w-1.5 rounded-full bg-emerald-400 shrink-0" />
                <span class="font-mono text-[10px] font-semibold text-emerald-300 truncate">{{ authUser.role }}</span>
              </div>
              <p class="truncate font-mono text-[10px] text-slateink-400 mt-0.5">{{ authUser.email }}</p>
            </div>
            <button
              type="button"
              class="rounded border border-graphite-700 bg-graphite-850 p-1.5 text-slateink-300 hover:bg-graphite-800 hover:text-rose-300 shrink-0"
              :title="t.signOutBtn"
              @click="handleSignOut"
            >
              <LogOut class="h-3.5 w-3.5" />
            </button>
          </div>
          <button
            v-else
            type="button"
            class="w-full btn-sky !h-8 !text-[11px] justify-between"
            @click="openAuthModal()"
          >
            <span class="inline-flex items-center gap-1.5">
              <ShieldCheck class="h-3.5 w-3.5" />
              <span>{{ t.signInRbac }}</span>
            </span>
            <span class="font-mono text-[10px] opacity-75">JWT</span>
          </button>
        </div>
      </div>
    </aside>
  </div>
</template>

<script setup lang="ts">
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Building2,
  Calculator,
  Cpu,
  Database,
  Languages,
  Layers,
  LogOut,
  MapPin,
  Network,
  Share2,
  ShieldCheck,
  ShoppingBasket,
  SlidersHorizontal,
  Smartphone,
  X,
} from "lucide-vue-next";

const route = useRoute();
const { operatingMode, lang, mobileExecView, sidebarOpen, toggleSidebar, authUser, clearAuth, openAuthModal } = useWorkspace();
const { t } = useI18nBilingual();
const { notify } = useToast();

const modeOptions = computed(() => [
  {
    value: "MODE_C",
    label: t.value.modeC,
    badge: "C",
    badgeTone: "emerald" as const,
    description: lang.value === "ar" ? "أعلى معايير الدقة والأمان القانوني" : "Strictest intelligence baseline",
  },
  {
    value: "MODE_A",
    label: t.value.modeA,
    badge: "A",
    badgeTone: "sky" as const,
    description: lang.value === "ar" ? "تشغيل لمنصة توصيل" : "Delivery platform operator view",
  },
  {
    value: "MODE_B",
    label: t.value.modeB,
    badge: "B",
    badgeTone: "amber" as const,
    description: lang.value === "ar" ? "تشغيل لمجموعة مطاعم" : "Restaurant group operator view",
  },
]);

watch(
  () => route.fullPath,
  () => {
    toggleSidebar(false);
  }
);

function toggleMobileBrief() {
  mobileExecView.value = !mobileExecView.value;
  toggleSidebar(false);
}

function handleSignOut() {
  clearAuth();
  notify(lang.value === "ar" ? "تم تسجيل الخروج" : "Signed out of RBAC session", "info");
}

const navGroups = computed(() => [
  {
    title: t.value.navGroupIntel,
    items: [
      { to: "/", label: t.value.navOverview, icon: Activity },
      { to: "/baskets", label: t.value.navBaskets, icon: ShoppingBasket },
      { to: "/alerts", label: t.value.navAlerts, icon: AlertTriangle },
      { to: "/intelligence", label: t.value.navIntelligence, icon: Cpu },
    ],
  },
  {
    title: t.value.navGroupSupply,
    items: [
      { to: "/coverage", label: t.value.navCoverage, icon: Layers },
      { to: "/map", label: t.value.navMap, icon: MapPin },
      { to: "/graph", label: t.value.navGraph, icon: Network },
      { to: "/promotions", label: t.value.navPromotions, icon: BarChart3 },
      { to: "/social", label: t.value.navSocial, icon: Share2 },
    ],
  },
  {
    title: t.value.navGroupGov,
    items: [
      { to: "/strategy", label: t.value.navStrategy, icon: Building2 },
      { to: "/order-estimation", label: t.value.navOrderEst, icon: Calculator },
      { to: "/evidence", label: t.value.navEvidence, icon: Database },
    ],
  },
]);
</script>
