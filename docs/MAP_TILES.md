# Map Tile Provider & Usage Policy

MARKET EYE uses Leaflet (`frontend/components/MarketMapBox.vue`) with runtime-configurable map tile settings defined in `frontend/nuxt.config.ts`.

## Default Provider: OpenStreetMap Standard Tile Layer

By default, the frontend loads tiles directly in the browser from the OpenStreetMap Standard Tile Layer:

- **Tile URL (`NUXT_PUBLIC_MAP_TILE_URL`):** `https://tile.openstreetmap.org/{z}/{x}/{y}.png`
- **Visible Attribution (`NUXT_PUBLIC_MAP_ATTRIBUTION`):** `&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap contributors</a>` (renders as `© OpenStreetMap contributors`)
- **Zoom Range:** Configured with `maxZoom: 19` in `MarketMapBox.vue`.

### OSMF Tile Usage Policy & Best-Effort Service

The OpenStreetMap Standard Tile Layer is a shared, community-operated service provided on a best-effort basis without SLA guarantees. Deployments using the default OSM tile server must follow the [OSMF Tile Usage Policy](https://operations.osmfoundation.org/policies/tiles/):

1. **Visible Attribution:** Keep the Leaflet attribution control visible with `© OpenStreetMap contributors` linking to `https://www.openstreetmap.org/copyright`.
2. **Referer Header Preservation:** `frontend/nuxt.config.ts` sets `<meta name="referrer" content="strict-origin-when-cross-origin" />` so the browser sends the origin `Referer` header on cross-origin tile requests, enabling tile servers to identify referring deployments.
3. **Standard Caching Only:** Allow standard browser and upstream CDN/provider HTTP caching (`Cache-Control` / `ETag`). Do **not** inject `Cache-Control: no-cache`, `Pragma: no-cache`, cache-busting query strings, or tile proxies.
4. **No Bulk Downloading, Prefetching, or Offline Archiving:** Do **not** pre-download, bulk-fetch, scrape, mirror, archive, or build offline tile caches from `tile.openstreetmap.org`. Tiles may only be requested interactively by the end-user's browser viewport as the map is viewed.

## Configuring a Keyed or Alternative Tile Provider

For commercial, high-traffic, dark-theme, or SLA-backed deployments, configure an alternative tile provider (such as MapTiler, CARTO, or Esri) under that provider's own licence, API key, and attribution terms by setting the Nuxt public runtime environment variables:

```bash
NUXT_PUBLIC_MAP_TILE_URL="https://example-provider.invalid/styles/dark/{z}/{x}/{y}.png?key=YOUR_API_KEY"
NUXT_PUBLIC_MAP_ATTRIBUTION="&copy; Provider Name &copy; OpenStreetMap contributors"
```

### Provider Examples (Configuration Pattern)

- **MapTiler:** Obtain an API key from MapTiler and set `NUXT_PUBLIC_MAP_TILE_URL` to your chosen style URL (e.g. `https://api.maptiler.com/maps/dataviz-dark/{z}/{x}/{y}.png?key=YOUR_KEY`) and `NUXT_PUBLIC_MAP_ATTRIBUTION` to MapTiler's required attribution (`&copy; MapTiler &copy; OpenStreetMap contributors`).
- **CARTO:** Use a CARTO Basemaps endpoint permitted under your CARTO plan/terms and supply CARTO's required attribution in `NUXT_PUBLIC_MAP_ATTRIBUTION`.
- **Esri / ArcGIS:** If you hold an ArcGIS Location Platform / Esri subscription permitting basemap usage, set `NUXT_PUBLIC_MAP_TILE_URL` with your authenticated endpoint/token and set `NUXT_PUBLIC_MAP_ATTRIBUTION` to Esri's required attribution.

> Note: Keep API keys out of version control. Set `NUXT_PUBLIC_MAP_TILE_URL` and `NUXT_PUBLIC_MAP_ATTRIBUTION` in your local `.env` (gitignored) or deployment environment variables. Remember that `NUXT_PUBLIC_*` values are embedded in client-side runtime configuration sent to browsers; use domain/referrer restrictions on your tile provider key accordingly.
