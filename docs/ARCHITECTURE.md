# MARKET EYE — Architecture Overview (Fictionalized Showcase Edition)

This document summarizes the technical and governance architecture of **MARKET EYE**, a bilingual (`EN` / `AR` RTL) evidence-gated competitive intelligence prototype built for portfolio and R&D evaluation.

> **Fictionalized Synthetic Data Notice:** All delivery platforms (`SwiftBite`, `DuneDash`, `PearlDrop`, `BayExpress`, `CoralRunner`, `OasisEdge`, `GulfCart`), restaurant groups, brands, banks, exchanges, and regulatory timelines used in the showcase dataset are **fictional synthetic fixtures**. No live delivery platform is scraped or contacted, and no commercial data broker activity is performed.

---

## Seven Architecture & Governance Layers

### 1. Source Approval Record (SAR) Gate
- Every connector inherits from `GatedConnector` (`backend/app/connectors/base.py`) and calls `enforce_sar_approved(db, source_id)` before executing or opening any outbound network socket.
- Default bootstrap state seeds 22 source records (`SRC-001`–`SRC-022`) with **0** sources set to `APPROVED_FOR_PROD`.
- Seven preliminary candidate sources (`SRC-007`, `SRC-009`, `SRC-010`, `SRC-012`, `SRC-013`, `SRC-019`, `SRC-022`) remain `PENDING_LEGAL_COUNSEL` until written counsel sign-off (`TODO(counsel)`).
- Regionally unavailable feeds (`SRC-018`, Short-Video Commercial Ad Archive Demo) stay `SUSPENDED_OR_KILLED`, and ephemeral APIs (`SRC-011`) stay `RESTRICTED_SESSION_ONLY`.
- Automated regression tests assert zero outbound HTTP/socket calls to any unapproved source or external delivery-platform domain.

### 2. Epistemic Separation & Admiralty Grading
- Every surfaced claim carries an explicit `InformationClass`: `Verified`, `Observed`, `Panel-reported`, `Estimated`, `Hypothesis`, `Prediction`, or `Unavailable`.
- Underlying `EvidenceRecord` rows store Admiralty reliability (`A`–`F`), credibility (`1`–`6`), syndication de-duplication, captured timestamp, and decay deadlines (`7 days` for prices/fees, `365 days` for ownership).
- SQLAlchemy ORM listeners in `backend/app/engines/ownership_graph.py` block placeholder commercial-registration numbers from carrying a `Verified` status and reject `Verified` ownership edges backed by bare homepages or non-`A` evidence.
- `docs/evidence_audit.json` and `docs/EVIDENCE_AUDIT.md` track every seeded evidence record deterministically via pytest.

### 3. Fixed Probe Grid & Unpooled Basket Index
- Standard measurement grid: 10 fixed Bahrain commercial probes × 7 time slots (`STANDARD` and projected `RAMADAN` regimes) × 7 baskets × 3 isolated customer states (`new_user`, `existing_non_subscriber`, `subscriber`).
- `compute_relative_basket_index()` raises `ValueError` if callers attempt to pool mixed customer states.
- `GET /api/v1/baskets/index` defaults to `include_sandbox=false` (surfacing the `Unavailable` gate when `SRC-021` is `PENDING_LEGAL_COUNSEL`). The UI provides an explicit toggle between **Synthetic Demo Preview** (`is_sandbox=true` fixtures) and **Live SAR Gate View**.

### 4. Custodian-Enclave Aggregation Design (`Design Only`, `TODO(counsel)`)
- Modeled after Competition Law (Law No. 31/2018) separation principles using a separate `custodian_db` database/session and `Custodian_Operator` / `Admin` RBAC (`TODO(counsel)` for legal adequacy).
- Enforces: `≥ 5` distinct parent CR groups per cell to emit metadata, `≥ 10` distinct parent CR groups before releasing coarse volume bands (`<100`, `100-249`, `250-499`, `500-999`, `1,000-2,499`, `2,500+`) and rounded payout percentages, `≤ 35%` single-group dominance cap, `≥ 30-day` historical lag, and overlapping-period / cohort-churn differencing guards.
- Legacy exact numeric columns remain nullable for Alembic compatibility and are never populated or serialized by the API.

### 5. Consented Consumer Panel Lifecycle & PDPL Principles (`TODO(counsel)`)
- Panel member rights endpoints (`POST /panel/members`, `GET /panel/members/{uuid}/export`, `DELETE /panel/members/{uuid}`) operate via opaque member UUIDs for data export and erasure.
- Pre-storage text and image redaction (`backend/app/engines/redaction.py`) strips EXIF metadata and masks phones, emails, IBANs, card digits, CPR patterns, and customer banners before storage.
- Daily pipeline task `task_decay_and_purge()` calls `purge_expired_raw_images()` to remove raw staging files older than `RAW_PANEL_RETENTION_DAYS` (default `30`).
- Optional LLM phrasing (`LLM_ENABLED=false` default) scrubs PII before sending; enabling an external endpoint may implicate cross-border transfer requirements (`TODO(counsel)`).

### 6. Bilingual EN/AR Intelligence Engines & Regression Suite
- Gulf Arabic & English normalization (`arabic_norm.py`), precision-first entity/product resolution (`entity_resolution.py`), bilingual promo classifier with explicit funding-source guard (`promo_classifier.py`), sentiment root-cause splitting (`sentiment.py`), spatial supply map (`geo_intelligence.py`, `demand_proven=False`), and deterministic citation validator (`analyst_qa.py`, `report_writer.py`).
- Author-generated regression harness (`backend/gold_datasets/`, 1,400 synthetic cases) verifies software regressions without claiming real-world market accuracy.

### 7. Security, Runtime Hardening & CI
- `Settings` refuses to boot outside `APP_ENV=development` if `JWT_SECRET` is empty, weak, default, or shorter than 32 characters.
- Demo user accounts are seeded strictly when `APP_ENV=development`.
- Passwords use PBKDF2-HMAC-SHA256 with `600,000` iterations and constant-time comparison (verifying and upgrading legacy 3-part hashes on login).
- Per-process bounded in-memory `LoginRateLimiter` enforces independent IP and email buckets (`429` with `Retry-After`).
- `SHOWCASE_READONLY=true` returns `403 {"detail":"read-only showcase mode"}` on all write routes except `POST /api/v1/auth/login`.
- `docker-compose.yml` requires non-empty secrets and exposes only Nginx on host port `80`.
- SHA-pinned `.github/workflows/ci.yml` runs Python 3.12 tests, empty SQLite + PostgreSQL 16 Alembic migrations, Node 24 LTS frontend build, Gitleaks secret scanning, `pip-audit`, and `npm audit`.

---

## System Topology

```mermaid
flowchart LR
    UI["Nuxt 3 Frontend<br/>EN/AR RTL · ECharts · Leaflet (OSM)"] --> NGX["Nginx Reverse Proxy<br/>(Only host-published port)"]
    NGX --> API["FastAPI Backend<br/>JWT · RBAC · SHOWCASE_READONLY"]
    API --> MAIN[("Main DB<br/>PostgreSQL 16 / SQLite dev")]
    API --> CUST[("Custodian DB (design only)<br/>separate session · RBAC")]
    API --> SAR{"SAR Gate<br/>0 APPROVED_FOR_PROD by default"}
    SAR -- "blocked" --> UNAV["Explicit Unavailable / 403"]
```

For map tile setup and OpenStreetMap usage policy details, see [`MAP_TILES.md`](./MAP_TILES.md). For the full audit trail of fictional seeded evidence records, see [`EVIDENCE_AUDIT.md`](./EVIDENCE_AUDIT.md).
