<template>
  <div class="relative w-full rounded-md overflow-hidden border border-graphite-800" style="height: 450px;">
    <div ref="mapContainer" class="w-full h-full" style="z-index: 1;" />

    <!-- Reset Bounds Button -->
    <button
      type="button"
      class="absolute top-3 end-3 z-[400] rounded-md border border-graphite-700 bg-graphite-900/95 px-2.5 py-1.5 text-[11px] font-medium text-slateink-200 shadow-lg hover:bg-graphite-800 hover:text-emerald-300 transition-colors"
      @click="fitToProbes"
    >
      {{ t.resetBounds }}
    </button>

    <!-- Floating Dark Legend -->
    <div
      class="absolute bottom-6 start-3 z-[400] rounded-md border border-graphite-700 bg-graphite-900/92 backdrop-blur px-3 py-2 text-[11px] text-slateink-200 shadow-lg space-y-1.5 pointer-events-none"
    >
      <div class="flex items-center gap-2">
        <span class="h-2.5 w-2.5 rounded-full bg-emerald-400 border border-emerald-200/70 inline-block" />
        <span>{{ lang === "ar" ? "نقطة مراقبة كثيفة العرض" : "Dense Supply Probe" }}</span>
      </div>
      <div class="flex items-center gap-2">
        <span class="h-2.5 w-2.5 rounded-full bg-amber-400 border border-amber-200/70 inline-block" />
        <span>{{ lang === "ar" ? "نقطة عرض منخفض (فجوة عرض)" : "Thin Supply Probe (< Threshold)" }}</span>
      </div>
      <div class="flex items-center gap-2">
        <span class="h-2 w-2 rounded-full bg-sky-400 inline-block ms-0.5" />
        <span>{{ lang === "ar" ? "فرع مطعم مرجعي" : "Canonical Restaurant Branch" }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import "leaflet/dist/leaflet.css";
import { formatGovernorate } from "~/composables/useFormatters";

const props = defineProps<{
  probes: any[];
  markers: any[];
  radiusKm: number;
  selectedProbeId?: string | null;
}>();

const emit = defineEmits<{
  (e: "select-probe", probeId: string): void;
}>();

const { lang, t } = useI18nBilingual();
const runtimeConfig = useRuntimeConfig();

const mapContainer = ref<HTMLElement | null>(null);
let mapInst: any = null;
let layerGroup: any = null;
let leafletMod: any = null;
let hasFittedInitial = false;
const probeCenters = new Map<string, any>();

function fitToProbes() {
  if (!mapInst || !leafletMod) return;
  const pts: [number, number][] = [];
  for (const p of props.probes || []) {
    if (p.latitude && p.longitude) pts.push([p.latitude, p.longitude]);
  }
  if (!pts.length) {
    mapInst.setView([26.15, 50.55], 11);
    return;
  }
  const bounds = leafletMod.latLngBounds(pts);
  mapInst.fitBounds(bounds, { padding: [36, 36], maxZoom: 12 });
}

function drawLayers() {
  if (!mapInst || !layerGroup || !leafletMod) return;
  const L = leafletMod;
  layerGroup.clearLayers();
  probeCenters.clear();

  for (const p of props.probes || []) {
    const isSelected = props.selectedProbeId === p.probe_id;
    const stroke = isSelected ? "#38BDF8" : p.is_thin_supply ? "#F59E0B" : "#34D399";
    const fill = p.is_thin_supply ? "#F59E0B" : "#34D399";

    L.circle([p.latitude, p.longitude], {
      radius: props.radiusKm * 1000,
      color: stroke,
      weight: isSelected ? 2.5 : 1.5,
      fillColor: fill,
      fillOpacity: isSelected ? 0.16 : 0.08,
    })
      .bindPopup(
        `<div style="min-width:170px">
          <div style="font-weight:600;color:#ECEFF4">${p.probe_id} · ${lang.value === "ar" ? p.area_name_ar || p.area_name_en : p.area_name_en}</div>
          <div style="font-size:11px;color:#8A96AA;margin-top:4px">${formatGovernorate(p.governorate, lang.value)} · Block ${p.block_no}</div>
          <div style="font-size:11px;color:${p.is_thin_supply ? "#FBBF24" : "#34D399"};margin-top:4px">Outlets (${props.radiusKm}km): ${p.outlets_within_radius}</div>
        </div>`
      )
      .addTo(layerGroup);

    const centerMarker = L.circleMarker([p.latitude, p.longitude], {
      radius: isSelected ? 8 : 6,
      color: isSelected ? "#E0F2FE" : fill,
      fillColor: fill,
      fillOpacity: 0.95,
      weight: isSelected ? 2.5 : 1.5,
    })
      .bindPopup(
        `<div style="min-width:170px">
          <div style="font-weight:600;color:#ECEFF4">${p.probe_id} · ${lang.value === "ar" ? p.area_name_ar || p.area_name_en : p.area_name_en}</div>
          <div style="font-size:11px;color:#8A96AA;margin-top:4px">${formatGovernorate(p.governorate, lang.value)} · Block ${p.block_no}</div>
          <div style="font-size:11px;color:${p.is_thin_supply ? "#FBBF24" : "#34D399"};margin-top:4px">Outlets (${props.radiusKm}km): ${p.outlets_within_radius}</div>
        </div>`
      )
      .on("click", () => emit("select-probe", p.probe_id))
      .addTo(layerGroup);

    probeCenters.set(p.probe_id, { marker: centerMarker, probe: p });
  }

  for (const m of props.markers || []) {
    if (m.latitude && m.longitude) {
      L.circleMarker([m.latitude, m.longitude], {
        radius: 4,
        color: "#0284C7",
        fillColor: "#38BDF8",
        fillOpacity: 0.8,
        weight: 1,
      })
        .bindPopup(
          `<div style="min-width:160px">
            <div style="font-weight:600;color:#ECEFF4">${m.name_en}</div>
            <div style="font-size:11px;color:#B8C1D1">${m.name_ar || ""}</div>
            <div style="font-size:11px;color:#8A96AA;margin-top:4px">${m.category} · ${formatGovernorate(m.governorate, lang.value)} Blk ${m.block_no ?? "—"}</div>
          </div>`
        )
        .addTo(layerGroup);
    }
  }

  if (!hasFittedInitial && (props.probes?.length || 0) > 0) {
    fitToProbes();
    hasFittedInitial = true;
  }
}

watch(
  () => props.selectedProbeId,
  (pid) => {
    if (!pid || !mapInst) return;
    const entry = probeCenters.get(pid);
    if (entry) {
      mapInst.flyTo([entry.probe.latitude, entry.probe.longitude], 13, { duration: 0.55 });
      entry.marker.openPopup();
    }
  }
);

onMounted(async () => {
  if (!mapContainer.value) return;
  const L = await import("leaflet");
  leafletMod = L.default || L;
  mapInst = leafletMod.map(mapContainer.value).setView([26.15, 50.55], 11);
  leafletMod
    .tileLayer(runtimeConfig.public.mapTileUrl, {
      attribution: runtimeConfig.public.mapAttribution,
      maxZoom: 19,
    })
    .addTo(mapInst);
  layerGroup = leafletMod.layerGroup().addTo(mapInst);
  drawLayers();
});

watch(() => [props.probes, props.markers, props.radiusKm, props.selectedProbeId, lang.value], drawLayers, { deep: true });

onBeforeUnmount(() => {
  mapInst?.remove();
  mapInst = null;
});
</script>
