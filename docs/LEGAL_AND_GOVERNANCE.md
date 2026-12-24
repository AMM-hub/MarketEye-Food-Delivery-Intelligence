# Legal, Governance & Internal Codes (Fictionalized Showcase Edition)

> **Fictional data, prototype only.** All delivery platforms (`SwiftBite`, `DuneDash`, `PearlDrop`,
> `BayExpress`, `CoralRunner`, `OasisEdge`, `GulfCart`), restaurant groups, brands, banks, exchanges and
> regulatory timelines in the showcase dataset are **100% fictional synthetic fixtures**. No live delivery
> platform is scraped or contacted, and no real company metric is published.

This document collects the legal/regulatory notes, Source Approval Record (`SAR`) inventory and internal
module codes that would otherwise clutter the README. **Nothing here is legal advice** — every legal
determination is marked `TODO(counsel)`.

---

## 1. Compliance posture (principles, not certification)

- Designed around **Bahrain PDPL (Law No. 30/2018)** and **Competition Law (Law No. 31/2018)** principles.
- **Not a certified compliance product and not a legal determination** (`TODO(counsel)`).
- **Planned deployment target:** AWS Middle East (Bahrain) `me-south-1` — hosting, residency and
  cross-border obligations remain `TODO(counsel)`.
- **Optional LLM phrasing** is disabled by default (`LLM_ENABLED=false`); questions are PII-scrubbed with
  `detect_and_redact_text()` before any outbound call. Enabling a non-Bahrain endpoint may constitute a
  cross-border data transfer under PDPL (`TODO(counsel)`).
- **Custodian enclave (Competition Law) — design only:** a separate `custodian_db` schema/session and
  `Custodian_Operator` / `Admin` RBAC exist in code, but there is no live independent custodian
  organisation, operational enclave or counsel-verified safe harbor (`TODO(counsel)`). Suppression guards:
  `>= 5` distinct parent CR groups per cell, `>= 10` groups before releasing coarse volume bands
  (`<100` … `2,500+`) and rounded payout percentages, `<= 35%` single-group dominance cap, `>= 30-day`
  historical lag, plus overlapping-period and cohort-churn differencing guards. Legacy exact columns remain
  unused and unserialized.
- **Consented consumer panel lifecycle prototype (`M20`, `TODO(counsel)`):** pre-storage EXIF stripping and
  PII redaction, SHA-256 / dHash deduplication, daily raw-image purge (`RAW_PANEL_RETENTION_DAYS=30`), and
  UUID-accessible export/erasure endpoints.
- **PDPL 72-hour incident register** and the **30-day raw purge** are implemented in code and covered by
  regression tests.

---

## 2. Source Approval Record (SAR) inventory

Every connector inherits from `GatedConnector` (`backend/app/connectors/base.py`) and calls
`enforce_sar_approved(db, source_id)` before executing or opening any outbound socket. Bootstrap seeds
**22 registered sources** (`SRC-001` … `SRC-022`) with **0 production-authorised** by default.

Seven candidate sources have completed a **preliminary technical review**, and **none is
production-authorised pending counsel sign-off**:

| Source | Description | Status |
|---|---|---|
| `SRC-007` | Bahrain Open Data Portal (`data.gov.bh`) | `PENDING_LEGAL_COUNSEL` |
| `SRC-009` | Foursquare Open Source Places | `PENDING_LEGAL_COUNSEL` |
| `SRC-010` | Overture Maps Foundation Places | `PENDING_LEGAL_COUNSEL` |
| `SRC-012` | Public Securities Exchange Filings (Demo) | `PENDING_LEGAL_COUNSEL` |
| `SRC-013` | Official Press, Partner Banks & Program Pages (Demo) | `PENDING_LEGAL_COUNSEL` |
| `SRC-019` | Official Gazettes & Legislation Notices (Demo) | `PENDING_LEGAL_COUNSEL` |
| `SRC-022` | External Shock & Event Calendar | `PENDING_LEGAL_COUNSEL` |

Other notable gates:

- `SRC-021` — Manual Basket Sampling Protocol (Tier 4): `PENDING_LEGAL_COUNSEL`. `GET /api/v1/baskets/index`
  defaults to `include_sandbox=false` and returns `Unavailable` until cleared; the `/baskets` screen offers an
  explicit **Synthetic Demo Preview** (`is_sandbox=true`, clearly badged) toggle.
- `SRC-004` — Merchant POS & Middleware Connectors: `PENDING_CUSTODIAN_SETUP` (requires 10+ LOIs and the
  Law 31/2018 custodian isolation).
- `SRC-011` — Commercial Places API (Ephemeral Demo): `RESTRICTED_SESSION_ONLY` (no caching).
- `SRC-018` — Short-Video Commercial Ad Archive (Demo): `SUSPENDED_OR_KILLED` (regionally unavailable).
- `SRC-020` — `M20` Consented Consumer Panel: `PENDING_DPIA_AND_AGENCY`.

Per-source detail lives in `backend/app/seed/bootstrap.py` and is exposed read-only at
`GET /api/v1/evidence/sources`.

---

## 3. Internal module codes

KIQs (Key Intelligence Questions) reference internal module codes seeded in `bootstrap.py` (`M01`–`M20`).
Codes that appear in the README or the UI:

- `M01`–`M05` — canonical restaurant profiles and the `M05` bilingual product matcher
- `M11` — 180-day temporal baseline (planned)
- `M14` — order-volume estimation (gated; returns `Unavailable` by default)
- `M15` — geographic market intelligence / Bahrain probe coverage (market map)
- `M18` — forecasts (planned)
- `M19` — platform strategy: registry, subscriptions, merchant programs, disclosures & regulatory watch
- `M20` — consented consumer panel lifecycle prototype (`TODO(counsel)`)

---

## 4. Known non-goals

This repository is a portfolio / R&D prototype. It is not a commercial data broker, not a scraping tool,
not a certified compliance product, not a live custodian enclave, and not a source of real-world market
data. See also [`NOTICE.md`](../NOTICE.md) (third-party datasets, map tiles, libraries) and
[`SECURITY.md`](../SECURITY.md).
