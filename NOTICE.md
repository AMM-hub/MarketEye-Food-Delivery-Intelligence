# Third-Party Data, Map Tile & Software Notices

This project's original source code is licensed separately (see [`LICENSE`](./LICENSE)).
All third-party datasets, map tiles, and open-source software libraries referenced or consumed by
MARKET EYE remain subject to their respective upstream licences and terms:

## Third-Party Datasets

### 1. Bahrain Open Data Portal — `SRC-007`
- **Publisher:** Information & eGovernment Authority (iGA), Kingdom of Bahrain
- **Portal:** https://data.gov.bh
- **Dataset:** Geographical Locations of Restaurants & Cafes
- **API Endpoint:** https://data.gov.bh/api/explore/v2.1/catalog/datasets/geographical-locations-of-restaurants-cafes/records
- **Licence / Terms:** Subject to the Bahrain Open Data Portal terms at https://data.gov.bh (`TODO(counsel): confirm exact Bahrain Open Government Data licence and terms`).

### 2. Foursquare Open Source Places — `SRC-009`
- **Copyright:** © Foursquare Labs, Inc.
- **Licence:** Apache License, Version 2.0 (Apache-2.0)
- **Source:** https://opensource.foursquare.com/os-places/
- **Licence Text:** https://www.apache.org/licenses/LICENSE-2.0

### 3. Overture Maps Foundation Places — `SRC-010`
- **Copyright:** © Overture Maps Foundation
- **Licence:** Community Data License Agreement — Permissive, Version 2.0 (CDLA-Permissive-2.0)
- **Source:** https://overturemaps.org
- **Licence Text:** https://cdla.dev/permissive-2-0/

## Map Tile Provider

### 4. OpenStreetMap Standard Tile Layer (Default Map Tiles)
- **Attribution:** © OpenStreetMap contributors (`https://www.openstreetmap.org/copyright`)
- **Default Tile Endpoint:** `https://tile.openstreetmap.org/{z}/{x}/{y}.png`
- **Usage Policy:** Subject to the OpenStreetMap Foundation (OSMF) Tile Usage Policy (`https://operations.osmfoundation.org/policies/tiles/`) on a best-effort basis.
- **Configuration:** Configurable at runtime via `NUXT_PUBLIC_MAP_TILE_URL` and `NUXT_PUBLIC_MAP_ATTRIBUTION` (see [`docs/MAP_TILES.md`](./docs/MAP_TILES.md)). When overridden with a third-party provider (e.g., MapTiler, CARTO, or a licensed commercial tile host), that provider's terms and attribution requirements apply.

## Third-Party Software Libraries

### 5. Backend & Frontend Open-Source Dependencies
- **Backend Python dependencies:** Declared in [`backend/pyproject.toml`](./backend/pyproject.toml) (including FastAPI, Uvicorn, SQLAlchemy, Alembic, Pydantic, RapidFuzz, httpx, Pillow, ReportLab, PyJWT, and optional ML/OCR/Postgres packages). Each library remains licensed under its respective upstream open-source licence.
- **Frontend JavaScript/TypeScript dependencies:** Declared in [`frontend/package.json`](./frontend/package.json) and locked in [`frontend/package-lock.json`](./frontend/package-lock.json) (including Nuxt, Vue, Tailwind CSS, ECharts, Leaflet, Lucide, and TypeScript). Each package remains licensed under its respective upstream open-source licence.

## Fictional Showcase Entities Notice
All delivery platforms, restaurant groups, brands, banks, securities exchanges, trade digests, and
regulatory scenarios bundled in the showcase seed data and regression fixtures (`SwiftBite`,
`DuneDash`, `PearlDrop`, `BayExpress`, `CoralRunner`, `OasisEdge`, `GulfCart`, `Crescent Hospitality Group`,
`Harbor Burger Co.`, `Marina Retail Dining`, `Pearl QSR Holdings`, `CloudFork Kitchens`,
`Crescent Gulf Bank`, and related `.demo.example` URLs) are **100% fictional synthetic fixtures**
created solely for portfolio demonstration and software regression testing. Any resemblance to real
entities is coincidental.
