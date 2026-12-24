# Through the Eye: a quick tour of MarketEye

*A five-minute visual guide to MARKET EYE — the evidence-gated, bilingual competitive-intelligence
prototype for Bahrain's food-delivery market. A printable PDF version is at
[`Through-the-Eye.pdf`](./Through-the-Eye.pdf).*

> **Fictional data, prototype only.** Every platform, restaurant group, bank, exchange and regulatory
> timeline shown below (`SwiftBite`, `DuneDash`, `PearlDrop`, `BayExpress`, `CoralRunner`, `OasisEdge`,
> `GulfCart`) is a **100% fictional synthetic fixture**. Nothing is scraped, nothing real is published.
> See [`LEGAL_AND_GOVERNANCE.md`](./LEGAL_AND_GOVERNANCE.md) and [`../NOTICE.md`](../NOTICE.md).

---

## What is this project?

Ask most market dashboards "where does this number come from?" and you get a scraped screen, a guess,
or silence. For food-delivery intelligence the figures that matter — all-in checkout cost, merchant net
payout, fee structure — are the hardest to get without crossing legal or technical boundaries.

**MarketEye flips the order of operations: source-approval gates first, provenance second, and an
explicit `Unavailable` wherever clearance does not exist.**

It is a working full-stack prototype that demonstrates:

- a **Source Approval Record (SAR) gate** every data connector must pass before it may run;
- **provenance-linked evidence records** graded on Admiralty reliability × credibility, with decay
  deadlines and a hash-chained audit trail;
- a **bilingual EN / AR (RTL)** dashboard with an interactive Bahrain map and evidence drawer;
- **refusal states instead of invented numbers** when a source is not cleared.

It is **not** a commercial data broker, a scraping tool, a certified compliance product, or a source of
real market data. Legal analysis is intentionally marked `TODO(counsel)`.

---

## Run it in 30 seconds

Needs Python 3.12, Node 24 LTS and [uv](https://docs.astral.sh/uv/).

```bash
# Terminal 1 — backend on http://localhost:8000
cd backend
uv venv --python 3.12 .venv && source .venv/bin/activate   # Windows Git Bash: source .venv/Scripts/activate
uv pip install -e ".[dev]"
alembic upgrade head && python -m app.seed.bootstrap
uvicorn app.main:app --port 8000

# Terminal 2 — frontend on http://localhost:3000
cd frontend && npm ci && npm run dev
```

Open **http://localhost:3000**, click **RBAC Sign In** in the sidebar and use
`analyst@marketeye.bh` / `MarketEye!Analyst2026`.

> If you create a local `backend/.env` from `.env.example`, set a non-empty `JWT_SECRET` first — an
> empty value makes login fail with a 500. The full quickstart (Docker, `.env`, troubleshooting) is in
> [`../README.md`](../README.md#quickstart).

---

## The tour

### Stop 1 — Executive Overview (`/`)

![Executive overview dashboard](./assets/dashboard.png)

*The synthetic-data banner and `NO LIVE PLATFORM SCRAPING` badge stay on every screen.*

**What to notice**

- **0 / 22 approved sources.** The KPI card reports the Source Approval Record state honestly — the
  default seed authorises nothing, so every connector is blocked.
- **Alert usefulness: `Unavailable` (Votes: 0).** When there is not enough evidence to compute a
  metric, the UI says so rather than showing a placeholder number.
- **Epistemic badges** on each development — `Verified · High`, `Observed · Medium` — each with an
  evidence ID (`EVID-VER-PRD-LAUNCH`). Click to open the Evidence Drawer with provenance, Admiralty
  grade, captured timestamp and decay deadline.
- **Point-in-time reconstruction** — pick an as-of date and the append-only history replays what was
  known then.
- **Active KIQs** — the Key Intelligence Questions the workspace is organised around, by operating mode
  (`MODE_A` platform, `MODE_B` restaurant, `MODE_C` market intelligence).

### Stop 2 — Market Map (`/map`)

![Market map of Bahrain probes](./assets/map.png)

**What to notice**

- **10 fixed Bahrain probes × 24 canonical outlets** on a 2.5 km catchment radius, coloured by supply
  density (dense vs. thin supply).
- The page states its own limit: *"Restaurant supply density is never equated with proven consumer
  demand."* Thin-coverage candidates are labelled **Demand Unproven**.
- Map tiles default to OpenStreetMap and are runtime-configurable — see
  [`MAP_TILES.md`](./MAP_TILES.md).

### Stop 3 — Source & Evidence (`/evidence`)

![Source and evidence screen with regression benchmark card](./assets/evidence.png)

**What to notice**

- **Source Approval Records (SAR-001 … SAR-022)** with explicit gate statuses —
  `PENDING_LEGAL_COUNSEL`, `PENDING_VENDOR_CONTRACT`, `PENDING_CUSTODIAN_SETUP`,
  `RESTRICTED_SESSION_ONLY`, `SUSPENDED_OR_KILLED`. Zero are cleared.
- **Run Tier-2 Sync (SAR-gated)** — press it and the gate refuses cleanly with a readable message
  (`Source 'SRC-012' blocked by Source Approval Gate …`). The blocked attempt is still written to the
  Collection Run Audit Log; nothing reaches the network.
- **5 Gold Datasets (1,400 records)** — captioned *"Regression tests on self-generated data — not a
  market-accuracy metric."* These scores catch software regressions; they say nothing about the real
  market.
- **Independent Merchant Custodian (Law 31/2018)** — released coarse bands only, guarded by
  ≥ 5 CR groups per cell, ≤ 35% single-share cap and ≥ 30-day lag.
- **Cryptographic audit chain** and the **PDPL 72-hour incident register**, both live.

### Stop 4 — Arabic RTL (`العربية` toggle)

![Arabic RTL executive overview](./assets/arabic-rtl.png)

**What to notice**

- One click flips `dir="rtl"` for the whole app: sidebar moves right, layouts mirror, every label and
  the synthetic-data banner switch to Arabic.
- The backend normalises Gulf Arabic variants before fuzzy matching and classification, so Arabic
  receipts/titles resolve against the same catalogue as English.

---

## How it works under the hood

```
Nuxt 3 (EN/AR RTL · ECharts · Leaflet)
        │  JWT · RBAC · X-Tenant-Mode
        ▼
FastAPI  ──►  Source Approval Record gate ──► blocked?  → 403 / "Unavailable"
        │                                        │
        │                                        ▼ cleared
        ├──►  EvidenceRecord (Admiralty A–F × 1–6, decay, hash-chained audit)
        ├──►  Main DB (SQLite dev / PostgreSQL 16)
        └──►  Custodian enclave DB (design only · separate session & RBAC)
```

- **Every claim has a parent evidence record** with a reliability × credibility grade and a decay
  deadline (7 days for prices/fees, 365 days for ownership).
- **Connectors cannot execute without clearance** — `GatedConnector` calls the SAR gate before any
  fetch, and regression tests assert zero outbound sockets for unapproved sources.
- **ORM integrity guards** reject `Verified` ownership edges backed by bare homepages or non-`A`
  evidence.
- **173 backend tests** (`cd backend && pytest -q`), plus a SHA-pinned CI pipeline (SQLite and
  PostgreSQL 16 migrations, frontend build on Node 24, secret scan, dependency audits).

---

## Be honest about the edges

- No live platform is collected; default seed has **0** production-authorised sources.
- No real merchant contribution data; the custodian enclave is **design only**.
- MFA is **not implemented**; login throttling is **per-process in-memory**.
- Benchmark scores are **regression tests on self-generated data** — not accuracy.

Full detail: [`../README.md`](../README.md) · [`ARCHITECTURE.md`](./ARCHITECTURE.md) ·
[`LEGAL_AND_GOVERNANCE.md`](./LEGAL_AND_GOVERNANCE.md) · [`EVIDENCE_AUDIT.md`](./EVIDENCE_AUDIT.md) ·
[`MAP_TILES.md`](./MAP_TILES.md).
