# Evidence Audit Manifest (Fictional Showcase Edition)

All seeded evidence records in the **MARKET EYE Fictionalized Showcase Edition** are **100% synthetic demo fixtures** referencing `.demo.example` URLs. No real company disclosure, news claim, or third-party trademark is asserted.

The machine-readable companion manifest is [`evidence_audit.json`](./evidence_audit.json), enforced deterministically by `backend/tests/test_evidence_audit.py`.

> **Epistemic reminder:** `Verified` entries inside the showcase fixtures illustrate the **schema and verification workflow** (non-homepage source ref, atomic claim, separate issue/publication/effective dates, appeal status, audit date, and reviewer). They are **not** real-world factual assertions. Legal questions remain `TODO(counsel)`.

| Evidence ID | Status | Confirmed | Pub Date | Event / Effective | Source (Fictional Fixture) |
|---|---|---|---|---|---|
| `EVID-VER-SWB-Q2-2026` | Verified | yes | 2026-08-12 | Q2 2026 | `https://filings.demo.example/gdx/swiftbite-q2-2026-results` |
| `EVID-VER-SWB-Q3-2026` | Verified | yes | 2026-11-13 | Q3 2026 | `https://filings.demo.example/gdx/swiftbite-q3-2026-results` |
| `EVID-OBS-SWB-PLUS-AD` | Observed | no | 2026-11-13 | Q3 2026 | `https://filings.demo.example/gdx/swiftbite-plus-summary` |
| `EVID-VER-DND-BH-2022` | Verified | yes | 2022-06-26 | 2022-06-26 | `https://news.demo.example/reports/dunedash-bahrain-launch-2022` |
| `EVID-VER-DND-CRL-ACQ` | Verified | yes | 2026-02-15 | 2026-02-15 | `https://filings.demo.example/rdx/dunedash-coralrunner-acquisition-2026` |
| `EVID-VER-CRL-BH-ANN` | Verified | yes | 2026-02-15 | 2026-02 | `https://filings.demo.example/rdx/dunedash-coralrunner-bahrain-expansion` |
| `EVID-VER-PRD-LAUNCH` | Verified | yes | 2026-01-05 | 2026-01-05 | `https://news.demo.example/reports/pearldrop-bahrain-launch-2026` |
| `EVID-VER-PRD-CRESCENT` | Verified | yes | 2026-01-05 | 2026-01-05..2026-02-28 | `https://crescent-bank.demo.example/offers/pearldrop-visa` |
| `EVID-OBS-PRD-SME` | Observed | no | 2026-04-06 | 2026-04-06..2026-05-05 | `https://news.demo.example/reports/pearldrop-sme-relief` |
| `EVID-OBS-BAY-HOME` | Observed | no | 2026-12-19 | 2026-12-19 | `https://bayexpress.demo.example` |
| `EVID-VER-OAS-REG-EXIT` | Verified | yes | 2026-02-25 | 2026-03-04 | `https://news.demo.example/reports/globalfetch-oasisedge-regional-exit` |
| `EVID-OBS-OAS-BH-SCOPE` | Observed | no | 2026-12-19 | 2026-12-19 | `https://oasisedge.demo.example` |
| `EVID-VER-REG-DEMO-109` | Verified | yes | 2026-07-13 | 2026-09-01 | `https://gazette.demo.example/decisions/109-2026` |
| `EVID-VER-REG-DEMO-ART15` | Verified | yes | 2026-09-27 | 2026-09-27 | `https://news.demo.example/legal/decision-109-art15-ruling` |
| `EVID-VER-REG-DEMO-APPEAL` | Verified | yes | 2026-11-13 | 2026-11-13 | `https://filings.demo.example/gdx/swiftbite-q3-2026-appeal-note` |
| `EVID-UNV-REG-BH-CAP` | Unverified | no | 2026-12-19 | N/A | `https://gazette.demo.example/bahrain/isic-4791-pending` |
| `EVID-OBS-GRP-CRESCENT` | Observed | no | 2026-12-12 | 2026-12-12 | `https://crescentgroup.demo.example` |
| `EVID-OBS-GRP-HARBOR` | Observed | no | 2026-12-12 | 2026-12-12 | `https://harborburger.demo.example` |
| `EVID-OBS-GRP-MARINA` | Observed | no | 2026-12-12 | 2026-12-12 | `https://marinadining.demo.example` |
| `EVID-OBS-GRP-PEARLQSR` | Observed | no | 2026-12-12 | 2026-12-12 | `https://pearlqsr.demo.example` |
| `EVID-OBS-GRP-CLOUDFORK` | Observed | no | 2026-12-12 | 2026-12-12 | `https://cloudfork.demo.example` |
| `EVID-OBS-DEMO-BRANCHES` | Observed | no | 2026-12-19 | 2026-12-19 | `demo://showcase/branches` |

## Audit Date & Reviewer
- **Date checked:** `2026-12-23`
- **Reviewer:** `AMM-hub` (Fictional Showcase Fixture Review)
- **Legal review items:** `TODO(counsel)` for Bahrain PDPL (Law No. 30/2018), Competition Law (Law No. 31/2018), ISIC 4791 regulatory status, and open-data portal terms.
