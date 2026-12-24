# Through the Eye: a quick tour of MarketEye

*A guided walkthrough of a competitive-intelligence dashboard that is built to say "I don't know" —
and why that is harder than it sounds.*

A printable PDF version of this tour is at [`Through-the-Eye.pdf`](./Through-the-Eye.pdf).

> **Fictional data — prototype only.** The platforms, restaurant groups, banks, exchanges and regulatory
> events shown throughout (`SwiftBite`, `DuneDash`, `PearlDrop`, `BayExpress`, `CoralRunner`, `OasisEdge`,
> `GulfCart`) are synthetic fixtures created for this demo. Nothing here is scraped or real.
> See [`LEGAL_AND_GOVERNANCE.md`](./LEGAL_AND_GOVERNANCE.md) and [`../NOTICE.md`](../NOTICE.md).

---

## 1. A dashboard that refuses to answer

Open most market-intelligence tools and every tile has a number. It is only later, when someone asks
*"where did that come from?"*, that the trouble starts — a scraped screen, a screenshot of a screenshot,
a figure nobody can trace.

MarketEye was built around the opposite instinct. **Every figure is a claim, every claim has to point at
evidence, and every piece of evidence has to come from a source that was cleared to collect it.** When
any link in that chain is missing, the screen says `Unavailable` — in plain sight, with the reason
attached.

That single decision changes what the product looks like, how it behaves when you click things, and
what a "0 / 22" on the home page actually means. This tour walks through the running application to show
it in practice.

---

## 2. The one rule: nothing enters without a clearance slip

Before any data can appear, a source needs a **Source Approval Record (SAR)** — a written decision that
says what may be collected, from where, on what legal basis. In this prototype the register has 22
entries and **none** is cleared for production use. Seven have passed a preliminary technical review and
wait on legal sign-off; the rest sit at contract, custodian or DPIA stages.

Here is the chain behind a single row you can see on screen:

```
  a claim on the dashboard
      │  "PearlDrop launched in Bahrain …"        badge: Verified · High
      ▼
  an evidence record
      │  EVID-VER-PRD-LAUNCH   Admiralty A1   captured 2026-12-19
      │  collection method: SYNTHETIC_DEMO_VERIFIED_FIXTURE
      ▼
  a registered source  (SRC-013 — a demo press page)
      ▼
  a Source Approval Record  →  PENDING_LEGAL_COUNSEL
```

The last line is the interesting one. The showcase ships **labelled synthetic fixtures** so the interface
can be demonstrated without touching a live platform; any *live* collection through that source would
still be stopped by its SAR. You can see the label in the Evidence Drawer: collection method
`SYNTHETIC_DEMO_VERIFIED_FIXTURE`.

---

## 3. How to read the badges

Every statement in the product carries one of seven **epistemic classes**. They are the grammar of the UI:

| Badge | What it means |
|---|---|
| **Verified** | Confirmed against a primary record (e.g. an official filing or registry entry). |
| **Observed** | Seen directly by a cleared collector — "it was on the page at this moment". |
| **Panel-reported** | Submitted by a consented consumer-panel member. |
| **Estimated** | Modelled from data, published only with an interval. |
| **Hypothesis** | An analyst lead, not yet evidence. |
| **Prediction** | A forward-looking call with a horizon and probability. |
| **Unavailable** | The system declines to answer and tells you why. |

Next to many claims is an **Admiralty code** — a two-part grade borrowed from intelligence practice.
The letter rates the source, the number rates the information:

| Letter | Source reliability | | Number | Credibility |
|---|---|---|---|---|
| **A** | Authoritative | | **1** | Confirmed by an independent source |
| **B** | Usually reliable | | **2** | Probably true |
| **C** | Fairly reliable | | **3** | Possibly true |
| **D** | Not usually reliable | | **4** | Doubtful |
| **E** | Unreliable | | **5** | Improbable |
| **F** | Cannot be judged | | **6** | Cannot be judged |

So `A1` means *authoritative source, independently confirmed*; `C3` means *fairly reliable source,
possibly true*. The badge you saw above — **Verified · High** — is backed by `A1`.

**Evidence also expires.** Fee and price observations carry a 7-day decay clock; ownership edges last
365 days. Once the clock runs out the record is marked stale and must be re-verified — a market move from
last month is not evidence about today.

---

## 4. The tour, in six stops

### Stop 1 — The cover page

![Executive overview dashboard](./assets/dashboard.png)

Start at the Executive Overview. The first thing to read is not the headline count but the **0 / 22**
card: *Approved sources (SAR) — Strict Legal SAR Gate.* In this demo nobody has been cleared, and the
dashboard says so on the front page instead of burying it.

- Four developments are ranked at the top, each with a class badge and an evidence ID.
- The **Alert usefulness** KPI reads `Unavailable` with `Votes: 0` — no decisions have been recorded,
  so there is nothing honest to compute.
- The **point-in-time** control on the right replays what was known on a chosen date, from an
  append-only history.

### Stop 2 — Follow a claim into the Evidence Drawer

![Evidence drawer open over the dashboard](./assets/evidence-drawer.png)

Click any development's evidence chip. A drawer slides in from the right with the record behind the claim:

- **Evidence ID** (`EVID-VER-PRD-LAUNCH`) with a *Copy ID* button.
- **Badge + grade** — `Verified · A1 · High`, aligned with the Admiralty table above.
- **Source** — `SRC-013`, the registered feed the record belongs to.
- **Original observation** — the raw sentence that was captured, unedited.
- **Collection method** — here `SYNTHETIC_DEMO_VERIFIED_FIXTURE`: this record is a labelled showcase
  fixture, not a live capture.
- **Captured at (UTC)** and an **authoritative reference URL** — so a reviewer can go and check.
- **Structured payload** — the machine-readable fields extracted from the observation.

If a record is past its decay date the drawer shows a **Stale / Re-verify** warning. This is the
"provenance second" half of the rule: you can always get from a sentence on screen back to the sentence
that produced it.

### Stop 3 — Watch the gate say no (twice)

![Baskets and Fees — synthetic demo preview](./assets/baskets-demo.png)

Open **Baskets & Fees**. With the *Synthetic Demo Preview* toggle selected, the screen is badged
`Observed · SYNTHETIC DEMO · NOT LIVE` and every figure is explicitly fictional: a fixed probe
(Seef District), a fixed time slot, a fixed basket and one isolated customer state, feeding a relative
index and a fee breakdown per fictional platform.

Now press **Live SAR Gate View**:

![Baskets and Fees — live SAR gate view showing Unavailable](./assets/baskets-gate.png)

The card flips to `Unavailable · Pending Legal Counsel`:

> *"Live Basket Observations Currently Unavailable for Selected Cell. Tier 4 Manual Protocol (SRC-021)
> status: Pending Legal Counsel. No fabricated basket metrics shown."*

with the reasons listed as chips — `Reason: no_observations`, `SRC-021 (Tier 4): Pending Legal Counsel`,
`SRC-020 (Tier 3 Panel): Pending DPIA & Agency`. **This is the product working**: the same cell that
showed illustrative numbers a second ago refuses to show a real one, and tells you which clearance it is
waiting for. The same pattern repeats on the Evidence screen when you press **Run Tier-2 Sync
(SAR-gated)**: the gate refuses the attempt and records it in the audit log.

### Stop 4 — The map, and the thing maps usually get wrong

![Market map of Bahrain probes](./assets/map.png)

Ten fixed probes across Bahrain's governorates carry a 2.5 km catchment ring coloured by restaurant
supply density. The page carries its own caveat: *restaurant supply density is never equated with proven
consumer demand.* Areas with few outlets are labelled **Thin Supply** and their demand is explicitly
*unproven* — an empty-looking area is an opportunity only if demand evidence exists, and here it does
not.

Click a row to recentre the map. Map tiles default to OpenStreetMap and can be swapped at runtime.

### Stop 5 — The ledger: sources, benchmarks, custody

![Source and evidence screen](./assets/evidence.png)

The **Source & Evidence** page is the system's paperwork made visible:

- The **SAR ledger** — all 22 records with their gate states, searchable and filterable by tier.
- **Five Gold Datasets (1,400 records)** with a caption worth reading twice: *Regression tests on
  self-generated data — not a market-accuracy metric.* They exist to catch software regressions.
- **Custodian aggregates** — coarse ranges only, released under suppression rules (at least five
  contributor groups per cell, a dominance cap, a 30-day lag), designed for a separate custodian
  database.
- **Kill Criteria** and a **cryptographic audit chain** that verifies on load, plus the PDPL 72-hour
  incident register.
- The **Collection Run Audit Log**, where blocked sync attempts appear as failed runs.

### Stop 6 — Turn the page around

![Arabic RTL executive overview](./assets/arabic-rtl.png)

Click **العربية (RTL)** in the sidebar. The whole application mirrors: the navigation rail moves to the
right, cards flip, and every label and notice switches to Arabic. What does *not* change is the
substance — the same evidence IDs, the same numbers, the same badges. Arabic is a first-class view, not
a translated sticker, and the backend normalises Gulf Arabic variants before matching or classifying.

---

## 5. A short glossary

| Term | Meaning in this project |
|---|---|
| **KIQ** | Key Intelligence Question — the decision question a screen is built to answer. |
| **SAR** | Source Approval Record — the clearance a connector must hold before it may run. |
| **Evidence record** | The provenance object behind a claim: observation, source, grade, timestamps, decay. |
| **Admiralty code** | Two-part source/information reliability grade (`A`–`F` × `1`–`6`). |
| **Epistemic class** | One of the seven labels in §3 describing what kind of statement a figure is. |
| **Decay / stale** | Evidence past its freshness window; must be re-verified before reuse. |
| **Custodian enclave** | A separate database designed to release only coarse, suppressed aggregates. |
| **M14 / M20** | Internal module codes: order-volume estimation (gated) and the consented consumer panel. |

---

## 6. What this demo is not

- Not a live feed. The default state has **0** production-authorised sources; nothing is scraped.
- Not a custodian. The enclave is a design with working guards, not a running independent entity.
- Not a finished security product. MFA is not implemented and login throttling is in-memory per process.
- Not a market forecast. Benchmark scores are regression tests on generated data — ignore them as
  accuracy.

---

## 7. Take it for a spin (five minutes)

1. Sign in as `analyst@marketeye.bh` / `MarketEye!Analyst2026` and open the **Executive Overview**.
2. Click the first evidence chip (`EVID-VER-PRD-LAUNCH`) and read the drawer top to bottom.
3. Go to **Baskets & Fees**, look at the Synthetic Demo Preview, then press **Live SAR Gate View** and
   read the refusal card.
4. Open **Source & Evidence** and press **Run Tier-2 Sync (SAR-gated)** — expect a clean refusal.
5. Click **العربية (RTL)**, then switch back.
6. Open **Market Map** and click a probe row to move the map.

Running the app yourself takes about a minute: see the Quickstart in [`../README.md`](../README.md).

---

*Further reading: [`ARCHITECTURE.md`](./ARCHITECTURE.md) ·
[`LEGAL_AND_GOVERNANCE.md`](./LEGAL_AND_GOVERNANCE.md) · [`EVIDENCE_AUDIT.md`](./EVIDENCE_AUDIT.md) ·
[`MAP_TILES.md`](./MAP_TILES.md) · [`../README.md`](../README.md)*
