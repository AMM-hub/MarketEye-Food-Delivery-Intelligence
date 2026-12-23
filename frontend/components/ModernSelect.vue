<template>
  <div class="relative w-full min-w-0">
    <button
      ref="triggerRef"
      type="button"
      :disabled="disabled"
      role="combobox"
      :aria-expanded="isOpen"
      aria-haspopup="listbox"
      class="group w-full flex items-center justify-between gap-2 rounded-lg border text-start transition-all duration-150 shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] disabled:cursor-not-allowed disabled:opacity-50"
      :class="[
        size === 'sm' ? 'h-8 px-2.5 text-[11px]' : 'h-10 px-3 text-xs',
        isOpen
          ? 'border-emerald-500/75 ring-2 ring-emerald-500/15 bg-graphite-850 text-slateink-100'
          : 'border-graphite-700/80 bg-graphite-850/90 text-slateink-100 hover:bg-graphite-800/80 hover:border-graphite-600',
      ]"
      @click="toggleOpen"
      @keydown="onTriggerKeydown"
    >
      <div class="flex items-center gap-2 min-w-0 flex-1">
        <component
          :is="icon"
          v-if="icon"
          class="shrink-0 transition-colors"
          :class="[
            size === 'sm' ? 'h-3.5 w-3.5' : 'h-4 w-4',
            isOpen ? 'text-emerald-400' : 'text-slateink-400 group-hover:text-slateink-200',
          ]"
        />
        <span
          v-if="selectedOption?.badge"
          class="shrink-0 rounded-md px-1.5 py-0.5 font-mono text-[10px] font-medium border leading-none"
          :class="badgeToneClass(selectedOption.badgeTone)"
        >
          {{ selectedOption.badge }}
        </span>
        <span
          class="truncate"
          :class="selectedOption ? 'font-medium text-slateink-100' : 'text-slateink-400'"
        >
          {{ selectedOption ? selectedOption.label : placeholder || (lang === "ar" ? "اختر..." : "Select...") }}
        </span>
      </div>

      <ChevronDown
        class="h-3.5 w-3.5 shrink-0 transition-transform duration-150"
        :class="[
          isOpen ? 'rotate-180 text-emerald-400' : 'text-slateink-400 group-hover:text-slateink-200',
        ]"
      />
    </button>

    <Teleport v-if="isMounted" to="body">
      <Transition name="modern-menu">
        <div
          v-if="isOpen"
          ref="menuRef"
          :dir="isRtl ? 'rtl' : 'ltr'"
          role="listbox"
          :style="menuStyle"
          class="fixed z-[70] rounded-xl border border-graphite-700/90 bg-graphite-900/95 backdrop-blur-xl shadow-[0_18px_44px_-8px_rgba(0,0,0,0.78),0_0_0_1px_rgba(255,255,255,0.04)] overflow-hidden flex flex-col"
          @keydown="onMenuKeydown"
        >
          <!-- Optional Search Input -->
          <div v-if="showSearch" class="p-2 border-b border-graphite-800/90 bg-graphite-925/70">
            <div class="relative">
              <Search class="h-3.5 w-3.5 text-slateink-400 absolute top-1/2 -translate-y-1/2 start-2.5 pointer-events-none" />
              <input
                ref="searchInputRef"
                v-model="query"
                type="text"
                :placeholder="searchPlaceholder || (lang === 'ar' ? 'ابحث ضمن الخيارات...' : 'Search options...')"
                class="w-full h-8 rounded-lg border border-graphite-700/80 bg-graphite-850/90 ps-8 pe-7 text-xs text-slateink-100 placeholder:text-slateink-500 focus:outline-none focus:border-emerald-500/75"
              />
              <button
                v-if="query"
                type="button"
                class="absolute top-1/2 -translate-y-1/2 end-2 text-slateink-400 hover:text-slateink-100"
                @click="query = ''"
              >
                <X class="h-3 w-3" />
              </button>
            </div>
          </div>

          <!-- Options List -->
          <div ref="listRef" class="max-h-64 overflow-y-auto p-1.5 space-y-0.5">
            <div v-if="!filteredOptions.length" class="px-3 py-4 text-center text-xs text-slateink-400">
              {{ lang === "ar" ? "لا توجد نتائج مطابقة" : "No matching options" }}
            </div>
            <button
              v-for="(opt, idx) in filteredOptions"
              :key="String(opt.value)"
              type="button"
              role="option"
              :aria-selected="isSelected(opt.value)"
              class="w-full flex items-center justify-between gap-2.5 rounded-lg px-2.5 py-2 text-start transition-colors"
              :class="[
                isSelected(opt.value)
                  ? 'bg-emerald-500/15 text-emerald-200 border border-emerald-500/30'
                  : idx === activeIndex
                    ? 'bg-graphite-800/85 text-slateink-100 border border-transparent'
                    : 'text-slateink-200 border border-transparent hover:bg-graphite-800/85 hover:text-slateink-100',
              ]"
              @mouseenter="activeIndex = idx"
              @click="selectOption(opt)"
            >
              <div class="min-w-0 flex-1">
                <div class="flex items-center gap-2 min-w-0">
                  <span
                    v-if="opt.badge"
                    class="shrink-0 rounded-md px-1.5 py-0.5 font-mono text-[10px] font-medium border leading-none"
                    :class="badgeToneClass(opt.badgeTone)"
                  >
                    {{ opt.badge }}
                  </span>
                  <span class="font-medium text-xs truncate">{{ opt.label }}</span>
                </div>
                <p v-if="opt.description" class="text-[11px] text-slateink-400 mt-0.5 truncate">
                  {{ opt.description }}
                </p>
              </div>
              <Check
                v-if="isSelected(opt.value)"
                class="h-3.5 w-3.5 shrink-0 text-emerald-400"
              />
            </button>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { Check, ChevronDown, Search, X } from "lucide-vue-next";

export type SelectBadgeTone = "emerald" | "sky" | "amber" | "violet" | "neutral";

export interface ModernSelectOption {
  value: string | number;
  label: string;
  description?: string;
  badge?: string;
  badgeTone?: SelectBadgeTone;
}

const props = withDefaults(
  defineProps<{
    modelValue: string | number;
    options: ModernSelectOption[];
    placeholder?: string;
    searchable?: boolean;
    searchPlaceholder?: string;
    size?: "sm" | "md";
    icon?: any;
    minMenuWidth?: number;
    disabled?: boolean;
  }>(),
  {
    placeholder: "",
    searchable: false,
    searchPlaceholder: "",
    size: "md",
    icon: null,
    minMenuWidth: 220,
    disabled: false,
  }
);

const emit = defineEmits<{
  (e: "update:modelValue", val: string | number): void;
  (e: "change", val: string | number): void;
}>();

const { lang, isRtl } = useI18nBilingual();

const isMounted = ref(false);
const isOpen = ref(false);
const query = ref("");
const activeIndex = ref(0);
const triggerRef = ref<HTMLElement | null>(null);
const menuRef = ref<HTMLElement | null>(null);
const listRef = ref<HTMLElement | null>(null);
const searchInputRef = ref<HTMLInputElement | null>(null);
const menuStyle = ref<Record<string, string>>({});

const showSearch = computed(() => props.searchable || props.options.length >= 8);

const selectedOption = computed(() =>
  props.options.find((opt) => opt.value === props.modelValue) || null
);

const filteredOptions = computed(() => {
  const q = query.value.trim().toLowerCase();
  if (!q) return props.options;
  return props.options.filter((opt) =>
    `${opt.label} ${opt.badge || ""} ${opt.description || ""}`.toLowerCase().includes(q)
  );
});

function isSelected(val: string | number) {
  return val === props.modelValue;
}

function badgeToneClass(tone?: SelectBadgeTone): string {
  switch (tone) {
    case "emerald":
      return "bg-emerald-950/80 border-emerald-700/70 text-emerald-300";
    case "sky":
      return "bg-sky-950/80 border-sky-700/70 text-sky-300";
    case "amber":
      return "bg-amber-950/80 border-amber-700/70 text-amber-300";
    case "violet":
      return "bg-violet-950/80 border-violet-700/70 text-violet-300";
    default:
      return "bg-graphite-800 border-graphite-700 text-slateink-300";
  }
}

function updateMenuPosition() {
  if (!triggerRef.value || !import.meta.client) return;
  const rect = triggerRef.value.getBoundingClientRect();
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const pad = 8;
  const gap = 6;

  const desiredWidth = Math.min(vw - pad * 2, Math.max(rect.width, props.minMenuWidth));
  let left = isRtl.value ? rect.right - desiredWidth : rect.left;
  left = Math.max(pad, Math.min(left, vw - desiredWidth - pad));

  const spaceBelow = vh - rect.bottom - pad;
  const spaceAbove = rect.top - pad;
  const estimatedMenuHeight = showSearch.value ? 310 : 265;
  const flipUp = spaceBelow < estimatedMenuHeight && spaceAbove > spaceBelow;

  if (flipUp) {
    menuStyle.value = {
      left: `${Math.round(left)}px`,
      width: `${Math.round(desiredWidth)}px`,
      bottom: `${Math.round(vh - rect.top + gap)}px`,
      maxHeight: `${Math.max(140, Math.round(spaceAbove - gap))}px`,
    };
  } else {
    menuStyle.value = {
      left: `${Math.round(left)}px`,
      width: `${Math.round(desiredWidth)}px`,
      top: `${Math.round(rect.bottom + gap)}px`,
      maxHeight: `${Math.max(140, Math.round(spaceBelow - gap))}px`,
    };
  }
}

async function openMenu() {
  if (props.disabled) return;
  query.value = "";
  const curIdx = props.options.findIndex((o) => o.value === props.modelValue);
  activeIndex.value = curIdx >= 0 ? curIdx : 0;
  isOpen.value = true;
  await nextTick();
  updateMenuPosition();
  if (showSearch.value) {
    searchInputRef.value?.focus();
  }
  scrollActiveIntoView();
}

function closeMenu(restoreFocus = false) {
  isOpen.value = false;
  query.value = "";
  if (restoreFocus) {
    triggerRef.value?.focus();
  }
}

function toggleOpen() {
  if (isOpen.value) closeMenu();
  else openMenu();
}

function selectOption(opt: ModernSelectOption) {
  emit("update:modelValue", opt.value);
  emit("change", opt.value);
  closeMenu(true);
}

function scrollActiveIntoView() {
  nextTick(() => {
    const list = listRef.value;
    if (!list) return;
    const item = list.querySelectorAll<HTMLElement>('[role="option"]')[activeIndex.value];
    item?.scrollIntoView({ block: "nearest" });
  });
}

function onTriggerKeydown(ev: KeyboardEvent) {
  if (props.disabled) return;
  if (ev.key === "ArrowDown" || ev.key === "ArrowUp" || ev.key === "Enter" || ev.key === " ") {
    if (!isOpen.value) {
      ev.preventDefault();
      openMenu();
      return;
    }
  }
  if (isOpen.value) onMenuKeydown(ev);
}

function onMenuKeydown(ev: KeyboardEvent) {
  const len = filteredOptions.value.length;
  if (ev.key === "Escape") {
    ev.preventDefault();
    closeMenu(true);
  } else if (ev.key === "ArrowDown" && len) {
    ev.preventDefault();
    activeIndex.value = (activeIndex.value + 1) % len;
    scrollActiveIntoView();
  } else if (ev.key === "ArrowUp" && len) {
    ev.preventDefault();
    activeIndex.value = (activeIndex.value - 1 + len) % len;
    scrollActiveIntoView();
  } else if (ev.key === "Home" && len) {
    ev.preventDefault();
    activeIndex.value = 0;
    scrollActiveIntoView();
  } else if (ev.key === "End" && len) {
    ev.preventDefault();
    activeIndex.value = len - 1;
    scrollActiveIntoView();
  } else if (ev.key === "Enter" && len) {
    ev.preventDefault();
    const opt = filteredOptions.value[activeIndex.value];
    if (opt) selectOption(opt);
  }
}

watch(filteredOptions, (list) => {
  if (activeIndex.value >= list.length) activeIndex.value = 0;
});

function onPointerDown(ev: PointerEvent) {
  if (!isOpen.value) return;
  const target = ev.target as Node | null;
  if (!target) return;
  if (triggerRef.value?.contains(target) || menuRef.value?.contains(target)) return;
  closeMenu();
}

function onWindowScroll(ev: Event) {
  if (!isOpen.value) return;
  const target = ev.target as Node | null;
  if (target && menuRef.value?.contains(target)) return;
  closeMenu();
}

function onWindowResize() {
  if (isOpen.value) updateMenuPosition();
}

onMounted(() => {
  isMounted.value = true;
  window.addEventListener("pointerdown", onPointerDown);
  window.addEventListener("scroll", onWindowScroll, true);
  window.addEventListener("resize", onWindowResize);
});

onBeforeUnmount(() => {
  window.removeEventListener("pointerdown", onPointerDown);
  window.removeEventListener("scroll", onWindowScroll, true);
  window.removeEventListener("resize", onWindowResize);
});
</script>
