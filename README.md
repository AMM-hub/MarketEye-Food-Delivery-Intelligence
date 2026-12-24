# MARKET EYE — Evidence-Gated Competitive Intelligence (Fictionalized Showcase Edition)

**Bilingual (EN/AR) market-intelligence prototype — 100% fictional synthetic showcase data.**

[![status](https://img.shields.io/badge/status-portfolio%20%2F%20R%26D%20prototype-334155?style=flat-square)](#what-this-is-in-plain-english)
[![tests](https://img.shields.io/badge/verification-pytest%20suite-16a34a?style=flat-square)](#automated-verification)
[![licence](https://img.shields.io/badge/licence-all%20rights%20reserved-1e293b?style=flat-square)](./LICENSE)
[![data](https://img.shields.io/badge/data-fictional%20synthetic%20showcase-0e7490?style=flat-square)](./NOTICE.md)

> **Fictional data — prototype only.** Everything in this repository is a personal portfolio / R&D
> prototype. All delivery platforms (`SwiftBite`, `DuneDash`, `PearlDrop`, `BayExpress`, `CoralRunner`,
> `OasisEdge`, `GulfCart`), restaurant groups, brands, banks, exchanges and regulatory timelines are
> **100% fictional synthetic fixtures**. No live delivery platform is scraped or contacted, and no real
> company data is published. This is **not a certified compliance product** and not a legal
> determination (`TODO(counsel)`).
>
> Source code licence: [`LICENSE`](./LICENSE) · Third-party notices: [`NOTICE.md`](./NOTICE.md) ·
> Security policy: [`SECURITY.md`](./SECURITY.md) · Legal detail: [`docs/LEGAL_AND_GOVERNANCE.md`](./docs/LEGAL_AND_GOVERNANCE.md)

---

> **New here?** Take the five-minute visual tour: **[Through the Eye: a quick tour of MarketEye](./docs/THROUGH_THE_EYE.md)** —
> what it is, how it works, and a stop-by-stop walkthrough with screenshots
> (shareable PDF: [`docs/Through-the-Eye.pdf`](./docs/Through-the-Eye.pdf)).

## What this is, in plain English

**The problem.** Ask most market dashboards "where does this number come from?" and you get a scraped
screen, a guess, or silence. For food-delivery intelligence, the numbers that matter most — all-in
checkout cost, merchant net payout, fee structure — are exactly the ones that are hardest to obtain
without crossing legal or technical boundaries.

**What I built.** MARKET EYE is a full-stack prototype that flips the order of operations: **source
approval gates first, provenance second, and explicit `Unavailable` states wherever clearance does not
exist.** Every figure carries an evidence record graded on Admiralty reliability × credibility; every
connector is blocked by a Source Approval Record until it is cleared; and the UI shows refusal states
instead of inventing live numbers. It also includes a bilingual English / Arabic (RTL) interface, an
interactive Bahrain map, an evidence drawer with a hash-chained audit trail, and a small custodian-enclave
aggregation design for merchant payout data.

**Tech stack.** FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 · PostgreSQL 16 / SQLite (dev) · pytest ·
Nuxt 3 (Vue 3 + TypeScript) · Tailwind CSS (RTL) · ECharts · Leaflet (OpenStreetMap) · Docker Compose ·
Nginx · GitHub Actions CI.

**How to run it.** Requires Python 3.12, Node 24 LTS and [uv](https://docs.astral.sh/uv/) (used for the backend virtualenv and install).

```bash
# 1) Backend — http://localhost:8000  (Windows Git Bash: source .venv/Scripts/activate)
cd backend
uv venv --python 3.12 .venv && source .venv/bin/activate
uv pip install -e ".[dev]"
alembic upgrade head && python -m app.seed.bootstrap
uvicorn app.main:app --port 8000

# 2) Frontend — http://localhost:3000  (new terminal)
cd frontend && npm ci && npm run dev
```

Open `http://localhost:3000`, click **RBAC Sign In**, and use `analyst@marketeye.bh` /
`MarketEye!Analyst2026`. The full walkthrough — including the local `.env` step and Docker Compose —
is in [Quickstart](#quickstart).

---

## Screenshots (seeded demo data)

All four screens are rendered from the bundled synthetic seed. The **SYNTHETIC SHOWCASE EDITION** banner
and **NO LIVE PLATFORM SCRAPING** badge stay visible on every page.

| Executive overview | Market map |
|---|---|
| ![Executive overview dashboard](docs/assets/dashboard.png) | ![Market map of Bahrain probes](docs/assets/map.png) |

| Source & evidence | Arabic RTL |
|---|---|
| ![Source and evidence screen with regression benchmark card](docs/assets/evidence.png) | ![Arabic RTL executive overview](docs/assets/arabic-rtl.png) |

---

## What the prototype demonstrates

![Source approval gates](docs/assets/gates.svg)

*22 registered sources total. Seven candidate sources have undergone preliminary technical review, and
none is production-authorised pending counsel sign-off. Every connector stays gated behind its own
Source Approval Record — and the UI surfaces refusal states instead of fabricating live numbers.*

1. **All-in basket index (menu price + fees, strictly unpooled):**
   10 fixed Bahrain commercial probes × 7 time slots (`STANDARD` + projected `RAMADAN`) × 7 baskets ×
   3 isolated customer states (`new_user`, `existing_non_subscriber`, `subscriber`). The backend defaults
   to `include_sandbox=false` (returning `Unavailable` while the manual sampling source is
   `PENDING_LEGAL_COUNSEL`). The `/baskets` screen has an explicit toggle between **Synthetic Demo
   Preview** (clearly badged `is_sandbox=true` fixtures) and **Live SAR Gate View**.
2. **Provenance-linked evidence records & ORM integrity guards:**
   Every record links to an `EvidenceRecord` graded on Admiralty reliability × credibility (`A–F × 1–6`)
   with syndication de-duplication and decay deadlines (`7d` prices/fees, `365d` ownership). SQLAlchemy
   listeners reject placeholder-CR `Verified` companies and bare-homepage or non-`A` `Verified` ownership
   edges.
3. **Custodian-enclave aggregation architecture (design only, `TODO(counsel)`):**
   Separate `custodian_db` session/schema, `Custodian_Operator` / `Admin` RBAC, `≥ 5` distinct parent CR
   groups per cell, `≥ 10` groups before releasing coarse volume bands (`<100` … `2,500+`) and rounded
   payout percentages, `≤ 35%` dominance cap, `≥ 30-day` lag, and overlapping-period / cohort-churn
   differencing guards. Legacy exact columns remain unused and unserialized.
4. **Consented consumer panel lifecycle prototype (design only, `TODO(counsel)`):**
   Pre-storage EXIF stripping and PII redaction, SHA-256 / dHash deduplication, daily raw-image purge
   (`RAW_PANEL_RETENTION_DAYS=30`), and UUID-accessible export/erasure endpoints.
5. **Bilingual EN / AR RTL UI & Gulf Arabic NLP:**
   One-click `dir="rtl"` switching across all 13 routes, ECharts visualizations, Leaflet map
   (runtime-configurable OpenStreetMap default tiles), and an Evidence Drawer. Backend normalizes Gulf
   Arabic variants before fuzzy matching and classification.

See [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) for the full 7-layer diagram and
[`docs/MAP_TILES.md`](./docs/MAP_TILES.md) for map-tile configuration and OSMF policy compliance.

---

## Capability status

| Subsystem / Capability | Status | Notes |
|---|---|---|
| SAR runtime gate (`enforce_sar_approved`), JWT + RBAC, `SHOWCASE_READONLY`, PBKDF2 `600k` hashing, login limiter | **Implemented & tested** | Blocks all 7 preliminary candidate connectors (`PENDING_LEGAL_COUNSEL`) with zero network/socket calls |
| Epistemic separation, Admiralty grading, audit hash chain, PDPL 72h incident register & 30d raw purge | **Implemented & tested** | Verified by unit and API regression tests |
| Bilingual EN/AR RTL UI, Leaflet map (configurable OSM default tiles), Evidence Drawer | **Implemented & tested** | Builds cleanly on Node 24 LTS; see [`docs/MAP_TILES.md`](./docs/MAP_TILES.md) |
| Tier-2 connectors (`data.gov.bh`, Foursquare OS, Overture, exchange filings, press, gazettes), basket index & reporting APIs | **Prototype** | Implemented and exercised in isolated tests; blocked by default SAR (`PENDING_LEGAL_COUNSEL`) until counsel sign-off |
| Independent Custodian Enclave (Law 31/2018), consented consumer panel lifecycle, Tier 4 manual sampling | **Design only** | Schema, suppression/differencing guards, and PII redaction helpers exist in code; no live enclave, agency, or counsel sign-off (`TODO(counsel)`) |
| 1,400-record Gold evaluation suite (`gold_datasets/`), LMO-CV & walk-forward Brier harnesses | **Synthetic demonstration** | **Regression scores on author-generated data** used strictly as a software regression harness — no real-world market-accuracy claim |
| Live order-volume estimation, 180-day temporal baseline, forecasts, MFA | **Planned** | Gated (`Unavailable`) or unimplemented (`mfa_enabled=False`) |

---

## Known limitations

- **No live platform collection:** Delivery platforms are never scraped or queried. All candidate
  connectors stay blocked (`PENDING_LEGAL_COUNSEL`), and the default seeded state has **0**
  production-authorised sources.
- **No real merchant contribution data:** No POS or middleware provider (`SRC-004` is
  `PENDING_CUSTODIAN_SETUP`) is connected, and no real merchant order or payout records exist in the
  repository.
- **Custodian is design-only:** Separate DB wiring, RBAC, and disclosure/differencing guards exist in
  code, but there is no live independent custodian organisation, operational enclave, or counsel-verified
  Law 31/2018 safe harbor (`TODO(counsel)`).
- **Author-generated synthetic regression fixtures (no market-accuracy claim):** The 1,400-record
  `gold_datasets/` suite reports **regression scores on author-generated data** to catch software
  regressions; it is not real-world market validation or accuracy.
- **MFA is not implemented:** `User.mfa_enabled` is set to `False`; multi-factor authentication is not
  implemented.
- **Per-process in-memory login rate limiter:** Login throttling in `backend/app/core/security.py` uses
  an in-memory per-process sliding window and is not shared across multiple worker processes or replicas.

---

## Automated verification

![Gold benchmark scorecard](docs/assets/gold.svg)

```bash
cd backend && pytest -q
python scripts/backup_and_restore.py --verify   # atomic hot backup + isolated restore check
```

- **1,400 author-generated fictional regression cases** across five suites (**regression scores on
  author-generated data**, not real-world accuracy): 500 entity pairs, 300 product matches, 400 promotion
  classes, 100 ownership edges, and 100 citation-grounded Q&A items.
- Automated checks cover: zero real company/vendor names in tracked files, SAR zero-socket isolation, ORM
  evidence integrity, custodian bands/differencing/churn, PDPL redaction + 30d purge, PBKDF2 `600k` +
  independent IP/email rate limiting, `SHOWCASE_READONLY`, empty SQLite + PostgreSQL 16 migrations,
  `docs/evidence_audit.json` parity, and SHA-pinned CI.

Regenerate the two SVG charts from the local seeded API (falling back to the embedded snapshot when the
API is not running):

```bash
python docs/assets/generate_charts.py
# API on another port: MARKET_EYE_API_BASE=http://127.0.0.1:18000/api/v1 python docs/assets/generate_charts.py
```

---

## Quickstart

### Backend — Python 3.12 · FastAPI · Alembic
```bash
cd backend
uv venv --python 3.12 .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
                                   # Windows Git Bash:   source .venv/Scripts/activate
uv pip install -e ".[dev]"

# Local .env (optional for SQLite dev — built-in defaults work — required before Docker/staging):
cp ../.env.example .env
# IMPORTANT: JWT_SECRET must be non-empty once .env exists, or POST /auth/login fails with a 500
# (empty HMAC key). Generate one and paste it after JWT_SECRET= :
python -c "import secrets; print(secrets.token_urlsafe(48))"
# Git Bash shortcut that does it for you:
# sed -i "s|^JWT_SECRET=.*|JWT_SECRET=$(python -c 'import secrets; print(secrets.token_urlsafe(48))')|" .env

alembic upgrade head
python -m app.seed.bootstrap
uvicorn app.main:app --reload --port 8000
```

**Local development users** (seeded only when `APP_ENV=development`; refused in staging/production):
`admin@marketeye.bh` / `MarketEye!Admin2026` · `analyst@marketeye.bh` / `MarketEye!Analyst2026` · `custodian@marketeye.bh` / `MarketEye!Custodian2026`

### Frontend — Nuxt 3 · TypeScript · Tailwind RTL · ECharts · Leaflet
```bash
cd frontend
npm ci
npm run dev            # or: npm run build
```
Open `http://localhost:3000` — 13 routes (`/`, `/baskets`, `/coverage`, `/restaurants/[id]`, `/promotions`, `/strategy`, `/alerts`, `/evidence`, `/graph`, `/map`, `/social`, `/order-estimation`, `/intelligence`), full Arabic RTL, `MODE_A / MODE_B / MODE_C` switching, and phone executive brief.

**Demo login:** click **RBAC Sign In** in the sidebar and sign in as `analyst@marketeye.bh` / `MarketEye!Analyst2026` (the dialog pre-fills the analyst email; the password field is empty by design). If the backend is not on `http://localhost:8000`, set `NUXT_PUBLIC_API_BASE` in `frontend/.env` (for example `NUXT_PUBLIC_API_BASE=http://localhost:18000/api/v1`).

Map tiles default to OpenStreetMap Standard Tile Layer via `NUXT_PUBLIC_MAP_TILE_URL` and `NUXT_PUBLIC_MAP_ATTRIBUTION` — see [`docs/MAP_TILES.md`](./docs/MAP_TILES.md).

### Containers — Docker Compose
```bash
cp .env.example .env    # set strong random secrets (>= 32 chars)
docker compose up -d --build
```
Only Nginx is published on host port `80`; PostgreSQL, Custodian PostgreSQL, Prefect, and FastAPI stay on private internal Compose networks.

### Security switches
- **`SHOWCASE_READONLY=true`** — blocks every `POST/PUT/PATCH/DELETE` except `POST /api/v1/auth/login` with `403 {"detail":"read-only showcase mode"}`.
- **`JWT_SECRET`** — must be non-empty, non-default, and `>= 32` characters whenever `APP_ENV != "development"`.
- **`LLM_ENABLED=false`** (default) — optional LLM phrasing is disabled; questions are PII-scrubbed with `detect_and_redact_text()` before any outbound call (`TODO(counsel)` for cross-border transfers).

---

## Governance, legal & internal codes

The prototype is designed around Bahrain PDPL (Law No. 30/2018) and Competition Law (Law No. 31/2018)
principles; it is not a certified compliance product and every legal determination is `TODO(counsel)`.
Details moved out of this README — the full Source Approval Record inventory (`SRC-001` … `SRC-022`,
including the seven preliminary candidates `SRC-007`, `SRC-009`, `SRC-010`, `SRC-012`, `SRC-013`,
`SRC-019`, `SRC-022`), suppressed-custodian guards, PDPL lifecycle controls, internal module codes (`Mxx`),
and the `me-south-1` hosting/residency note — live in
[`docs/LEGAL_AND_GOVERNANCE.md`](./docs/LEGAL_AND_GOVERNANCE.md).

**Geographic modeling template:** Kingdom of Bahrain (`BH`, currency `BHD`, `Asia/Bahrain` UTC+03:00) ·
**Operating posture:** Multi-Mode Master (`MODE_C` baseline + configurable `MODE_A`, `MODE_B`, `MODE_C`) ·
**Planned deployment target:** AWS Middle East (Bahrain) `me-south-1` (`TODO(counsel)`)

---

## Repository map

```
backend/
  app/connectors/        SAR-gated connector stubs (PENDING_LEGAL_COUNSEL by default)
  app/engines/           entity resolution · basket index · admiralty · redaction · ownership graph
                         geo intelligence · order estimation · promo classifier · custodian gate
  app/api/v1/            16 routers · JWT + RBAC + SHOWCASE_READONLY
  app/models/            SQLAlchemy models (governance, measurement, panel, custodian, platforms, restaurants)
  app/seed/bootstrap.py  100% fictionalized baseline + idempotent showcase demo seeder
  tests/                 pytest suite (SAR/network isolation, hygiene, custodian, auth, E2E)
  gold_datasets/         1,400 author-generated fictional regression records
  scripts/               hermetic backup/restore verifier · gold dataset generator
frontend/                Nuxt 3 SPA · 13 routes · Arabic RTL · ECharts · Leaflet (OSM default)
docs/ARCHITECTURE.md     7-layer compliance-by-design & system topology overview
docs/THROUGH_THE_EYE.md  5-minute visual tour: what the project is, how it works, screenshots
docs/LEGAL_AND_GOVERNANCE.md  legal notes, SAR inventory & internal module codes
docs/EVIDENCE_AUDIT.md   fictional showcase evidence manifest (+ evidence_audit.json)
docs/MAP_TILES.md        map tile provider setup & OSMF usage policy
docs/assets/             README screenshots, SVG charts + generator script
nginx/                   reverse proxy (Nginx-only host exposure)
.github/workflows/ci.yml SHA-pinned CI (Python 3.12, Node 24 LTS, SQLite/PG16, gitleaks, audits)
```

---

## What this is, and what it is not

**Is:** a working full-stack portfolio / R&D prototype demonstrating evidence-gated architecture, SAR
enforcement, provenance-linked records, custodian-enclave suppression/differencing prototypes, PDPL
lifecycle controls, bilingual RTL UI, and a fictional regression harness.

**Is not:** a commercial data broker, a scraping tool, a certified compliance product, a live custodian
enclave, or a source of real-world market data.

**Licence & maintainer:** Copyright (c) 2026 [`AMM-hub`](https://github.com/AMM-hub) — see
[`LICENSE`](./LICENSE). Third-party datasets, map tiles, and libraries retain their upstream licences —
see [`NOTICE.md`](./NOTICE.md). Vulnerability reports: [`SECURITY.md`](./SECURITY.md). Legal
determinations remain `TODO(counsel)`.
