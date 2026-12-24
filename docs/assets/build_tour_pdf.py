#!/usr/bin/env python3
"""Build a self-contained HTML brochure for the Through the Eye tour.

Usage:  python docs/assets/build_tour_pdf.py   (writes HTML into a temp dir and prints its path)
Then:   brave.exe --headless --print-to-pdf=docs/Through-the-Eye.pdf file:///<temp html>
"""
import base64
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE


def img(name: str) -> str:
    data = base64.b64encode((ASSETS / name).read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"


def page(title: str, content: str, number: int) -> str:
    return f"""
<section class="page">
  <div class="page-header">
    <span class="brand">MARKET EYE</span>
    <span class="kicker">Through the Eye · a quick tour of MarketEye</span>
  </div>
  <h2>{title}</h2>
  {content}
  <div class="footer-note"><span>Through the Eye — a quick tour of MarketEye</span><span>{number}</span></div>
</section>
"""


CSS = """
@page { size: 210mm 297mm; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif;
  background: #0b1220; color: #e2e8f0; font-size: 11px; line-height: 1.55;
  -webkit-print-color-adjust: exact; print-color-adjust: exact;
}
.page {
  width: 210mm; height: 297mm; padding: 14mm 14mm 16mm; page-break-after: always;
  position: relative; overflow: hidden; background: #0b1220;
}
.page:last-child { page-break-after: auto; }
.page-header {
  display: flex; justify-content: space-between; align-items: center;
  border-bottom: 1px solid #1e293b; padding-bottom: 6px; margin-bottom: 14px;
  font-family: 'Consolas', 'SFMono-Regular', monospace; font-size: 8.5px; letter-spacing: .08em;
}
.brand { color: #38bdf8; font-weight: 700; }
.kicker { color: #64748b; }
h1 { font-size: 30px; line-height: 1.15; margin: 0 0 10px; color: #f8fafc; letter-spacing: -0.01em; }
h2 { font-size: 18px; margin: 0 0 10px; color: #f8fafc; }
h3 { font-size: 12px; margin: 14px 0 6px; color: #7dd3fc; text-transform: uppercase; letter-spacing: .06em; }
p { margin: 0 0 8px; color: #cbd5e1; }
ul { margin: 0 0 8px; padding-left: 16px; }
li { margin-bottom: 4px; color: #cbd5e1; }
code { font-family: 'Consolas', monospace; font-size: 9.5px; background: #111c2e; color: #7dd3fc;
  padding: 1px 4px; border-radius: 3px; }
pre { background: #0f172a; border: 1px solid #1e293b; border-radius: 8px; padding: 10px 12px;
  font-family: 'Consolas', monospace; font-size: 9px; color: #a5f3fc; white-space: pre-wrap; margin: 0 0 10px; }
.notice { border: 1px solid #0e7490; background: #082f49; color: #a5f3fc; border-radius: 8px;
  padding: 8px 11px; margin: 0 0 12px; font-size: 10px; }
.notice b { color: #e0f2fe; }
.tagline { color: #94a3b8; font-size: 12px; margin-bottom: 14px; }
.shot { width: 93%; border: 1px solid #1e293b; border-radius: 8px; display: block; margin: 4px auto 6px; }
.caption { color: #64748b; font-size: 9px; margin: -2px 0 10px; text-align: center; }
.cols { display: flex; gap: 12px; }
.cols > div { flex: 1; }
.card { background: #0f172a; border: 1px solid #1e293b; border-radius: 8px; padding: 9px 11px; margin-bottom: 8px; }
.card h4 { margin: 0 0 4px; font-size: 11px; color: #e2e8f0; }
.card p { margin: 0; font-size: 10px; color: #94a3b8; }
.cover-mark { font-family: 'Consolas', monospace; font-size: 9px; color: #38bdf8; letter-spacing: .18em; }
.cover-meta { position: absolute; bottom: 12mm; left: 14mm; right: 14mm; border-top: 1px solid #1e293b;
  padding-top: 8px; font-family: 'Consolas', monospace; font-size: 8.5px; color: #64748b;
  display: flex; justify-content: space-between; }
.big { font-size: 13px; color: #e2e8f0; }
.mono { font-family: 'Consolas', monospace; }
.footer-note { position: absolute; bottom: 8mm; left: 14mm; right: 14mm; font-size: 8px; color: #475569;
  border-top: 1px solid #1e293b; padding-top: 5px; display: flex; justify-content: space-between; }
"""

PAGES = []

PAGES.append("""
<section class="page">
  <div class="page-header"><span class="brand">MARKET EYE</span><span class="kicker">Fictionalized Showcase Edition</span></div>
  <div style="margin-top:48mm">
    <div class="cover-mark">THROUGH THE EYE</div>
    <h1 style="font-size:42px; margin-top:8px;">Through the Eye:<br/>a quick tour of MarketEye</h1>
    <p class="tagline">An evidence-gated, bilingual (EN/AR) competitive-intelligence prototype for
    Bahrain's food-delivery market — and a five-minute walkthrough of what makes it different.</p>
    <div class="notice">
      <b>Fictional data — prototype only.</b> Every platform, restaurant group, brand, bank, exchange and
      regulatory timeline in this demo (<code>SwiftBite</code>, <code>DuneDash</code>, <code>PearlDrop</code>,
      <code>BayExpress</code>, <code>CoralRunner</code>, <code>OasisEdge</code>, <code>GulfCart</code>) is a
      <b>100% fictional synthetic fixture</b>. Nothing is scraped; no real company data is published.
      Portfolio / R&amp;D prototype — not a certified compliance product.
    </div>
    <div class="cols" style="margin-top:14px;">
      <div class="card"><h4>The problem</h4><p>Market dashboards rarely say where a number comes from —
      and the food-delivery numbers that matter are the hardest to obtain lawfully.</p></div>
      <div class="card"><h4>The idea</h4><p>Source-approval gates first, provenance second, and an
      explicit <span class="mono">Unavailable</span> wherever clearance does not exist.</p></div>
    </div>
    <div class="cols">
      <div class="card"><h4>What you get</h4><p>FastAPI + Nuxt 3 prototype: SAR gate, evidence records,
      Bahrain map, bilingual RTL UI, custodian-enclave design.</p></div>
      <div class="card"><h4>How to read this</h4><p>Four screenshot stops, then "how it works" and an
      honest list of the prototype's edges.</p></div>
    </div>
  </div>
  <div class="cover-meta"><span>github.com/AMM-hub/MarketEye-Food-Delivery-Intelligence</span><span>docs/THROUGH_THE_EYE.md</span></div>
</section>
""")

PAGES.append(page("What is this project?", """
<p>Ask most dashboards "where does this number come from?" and you get a scraped screen, a guess, or
silence. For food-delivery intelligence the figures that matter — all-in checkout cost, merchant net
payout, fee structure — are the hardest to get without crossing legal or technical boundaries.</p>
<p class="big"><b>MarketEye flips the order of operations: source-approval gates first, provenance
second, and an explicit <span class="mono">Unavailable</span> wherever clearance does not exist.</b></p>
<h3>What the prototype demonstrates</h3>
<ul>
  <li><b>Source Approval Record (SAR) gate</b> — every connector must pass it before it may run.</li>
  <li><b>Provenance-linked evidence records</b> — Admiralty reliability × credibility, decay deadlines,
      hash-chained audit trail.</li>
  <li><b>Bilingual EN / AR (RTL) dashboard</b> — Bahrain map, evidence drawer, mode switching.</li>
  <li><b>Refusal states instead of invented numbers</b> — the UI shows why data is unavailable.</li>
</ul>
<h3>Run it in 30 seconds</h3>
<pre># Terminal 1 — backend on http://localhost:8000
cd backend
uv venv --python 3.12 .venv &amp;&amp; source .venv/bin/activate   # Windows Git Bash: source .venv/Scripts/activate
uv pip install -e ".[dev]"
alembic upgrade head &amp;&amp; python -m app.seed.bootstrap
uvicorn app.main:app --port 8000

# Terminal 2 — frontend on http://localhost:3000
cd frontend &amp;&amp; npm ci &amp;&amp; npm run dev</pre>
<p>Open <b>http://localhost:3000</b>, click <b>RBAC Sign In</b>, and use
<code>analyst@marketeye.bh</code> / <code>MarketEye!Analyst2026</code>. Needs Python 3.12, Node 24 LTS and uv.</p>
<div class="notice">If you create a local <code>backend/.env</code> from <code>.env.example</code>, set a non-empty
<code>JWT_SECRET</code> first — an empty value makes login fail with a 500.</div>
""", 2))

PAGES.append(page("Stop 1 — Executive Overview (/)", f"""
<img class="shot" src="{img('dashboard.png')}" alt="Executive overview dashboard"/>
<p class="caption">The synthetic-data banner and NO LIVE PLATFORM SCRAPING badge stay on every screen.</p>
<ul>
  <li><b>0 / 22 approved sources.</b> The KPI card reports the SAR state honestly — the default seed
      authorises nothing, so every connector is blocked.</li>
  <li><b>Alert usefulness: Unavailable (Votes: 0).</b> When there is not enough evidence to compute a
      metric, the UI says so rather than showing a placeholder number.</li>
  <li><b>Epistemic badges</b> — Verified · High, Observed · Medium — each with an evidence ID; click
      to open the Evidence Drawer with provenance, Admiralty grade and decay deadline.</li>
  <li><b>Point-in-time reconstruction</b> replays what was known on a chosen date.</li>
  <li><b>Active KIQs</b> — the Key Intelligence Questions the workspace is organised around, per mode.</li>
</ul>
""", 3))

PAGES.append(page("Stop 2 — Market Map (/map)", f"""
<img class="shot" src="{img('map.png')}" alt="Market map of Bahrain probes"/>
<ul>
  <li><b>10 fixed Bahrain probes × 24 canonical outlets</b> on a 2.5 km catchment radius, coloured by
      supply density (dense vs. thin supply).</li>
  <li>The page states its own limit: <i>"Restaurant supply density is never equated with proven
      consumer demand."</i> Thin-coverage candidates are labelled <b>Demand Unproven</b>.</li>
  <li>Map tiles default to OpenStreetMap and are runtime-configurable.</li>
</ul>
""", 4))

PAGES.append(page("Stop 3 — Source &amp; Evidence (/evidence)", f"""
<img class="shot" src="{img('evidence.png')}" alt="Source and evidence screen"/>
<ul>
  <li><b>SAR-001 … SAR-022</b> with explicit gate statuses — PENDING_LEGAL_COUNSEL, PENDING_VENDOR_CONTRACT,
      PENDING_CUSTODIAN_SETUP, RESTRICTED_SESSION_ONLY, SUSPENDED_OR_KILLED. Zero cleared.</li>
  <li><b>Run Tier-2 Sync (SAR-gated)</b> refuses cleanly with a readable gate message; the blocked
      attempt is logged, nothing reaches the network.</li>
  <li><b>5 Gold Datasets (1,400 records)</b> — captioned "Regression tests on self-generated data —
      not a market-accuracy metric."</li>
  <li><b>Custodian (Law 31/2018)</b> — coarse bands only: ≥ 5 CR groups/cell, ≤ 35% share cap, ≥ 30-day
      lag. Plus a cryptographic audit chain and PDPL 72-hour incident register.</li>
</ul>
""", 5))

PAGES.append(page("Stop 4 — Arabic RTL (العربية toggle)", f"""
<img class="shot" src="{img('arabic-rtl.png')}" alt="Arabic RTL executive overview"/>
<ul>
  <li>One click flips <span class="mono">dir="rtl"</span> for the whole app: sidebar moves right,
      layouts mirror, every label and the synthetic-data banner switch to Arabic.</li>
  <li>The backend normalises Gulf Arabic variants before fuzzy matching and classification, so Arabic
      receipts and titles resolve against the same catalogue as English.</li>
  <li>The same 13 routes work in both directions; language switching is per-session and reversible
      from the sidebar toggle.</li>
</ul>
""", 6))

PAGES.append(page("How it works under the hood", """
<pre>Nuxt 3 (EN/AR RTL · ECharts · Leaflet)
      │  JWT · RBAC · X-Tenant-Mode
      ▼
FastAPI  ──►  Source Approval Record gate ──► blocked?  → 403 / "Unavailable"
      │                                        │
      │                                        ▼ cleared
      ├──►  EvidenceRecord (Admiralty A–F × 1–6, decay, hash-chained audit)
      ├──►  Main DB (SQLite dev / PostgreSQL 16)
      └──►  Custodian enclave DB (design only · separate session &amp; RBAC)</pre>
<ul>
  <li><b>Every claim has a parent evidence record</b> with a reliability × credibility grade and a decay
      deadline (7 days for prices/fees, 365 days for ownership).</li>
  <li><b>Connectors cannot execute without clearance</b> — the SAR gate runs before any fetch, and tests
      assert zero outbound sockets for unapproved sources; ORM guards reject bare-homepage "Verified" edges.</li>
  <li><b>173 backend tests</b> plus SHA-pinned CI (SQLite + PostgreSQL 16 migrations, Node 24 frontend
      build, Gitleaks secret scan, pip-audit and npm audit).</li>
</ul>
<h3>Be honest about the edges</h3>
<div class="card"><h4>No live platform collection</h4><p>Default seed has <b>0</b> production-authorised
sources; the seven preliminary candidates await counsel sign-off. Nothing is scraped.</p></div>
<div class="card"><h4>No real merchant data</h4><p>No POS or middleware provider is connected; the
custodian enclave is <b>design only</b>.</p></div>
<div class="card"><h4>Not everything is built</h4><p>MFA is <b>not implemented</b>; login throttling is
<b>per-process in-memory</b>; forecasts and long-horizon baselines are gated <span class="mono">Unavailable</span>.</p></div>
<div class="card"><h4>No market-accuracy claim</h4><p>Benchmark scores are <b>regression tests on
self-generated data</b> — they catch software regressions, nothing about the real market.</p></div>
<div class="card"><h4>Not legal advice</h4><p>Designed around Bahrain PDPL (Law 30/2018) and Competition
Law (Law 31/2018) principles; every determination is marked <span class="mono">TODO(counsel)</span>.</p></div>
""", 7))

PAGES.append(page("Where to read more", """
<h3>Repository documents</h3>
<ul>
  <li><b>README.md</b> — overview, quickstart, capability status, known limitations</li>
  <li><b>docs/THROUGH_THE_EYE.md</b> — this tour (markdown source)</li>
  <li><b>docs/ARCHITECTURE.md</b> — 7-layer architecture &amp; system topology</li>
  <li><b>docs/LEGAL_AND_GOVERNANCE.md</b> — legal notes, SAR inventory, internal module codes</li>
  <li><b>docs/EVIDENCE_AUDIT.md</b> — fictional seeded evidence manifest</li>
  <li><b>docs/MAP_TILES.md</b> — map tile provider setup &amp; OpenStreetMap policy compliance</li>
  <li><b>SECURITY.md</b> · <b>NOTICE.md</b> · <b>LICENSE</b></li>
</ul>
<h3>Try it yourself — a five-minute hands-on checklist</h3>
<ul>
  <li>Sign in with <code>analyst@marketeye.bh</code> / <code>MarketEye!Analyst2026</code>.</li>
  <li>Click a development card to open its Evidence Drawer.</li>
  <li>Toggle <b>العربية (RTL)</b> and back.</li>
  <li>Open <b>Baskets &amp; Fees</b> and switch between Synthetic Demo Preview and Live SAR Gate View.</li>
  <li>Open <b>Source &amp; Evidence</b>, press <b>Run Tier-2 Sync (SAR-gated)</b> and read the refusal.</li>
  <li>Try <b>Market Map</b> — click a probe row to center the map.</li>
</ul>
<div class="notice"><b>Fictional data, prototype only.</b> Not a commercial data broker, not a scraping tool,
not a certified compliance product, not a live custodian enclave, and not a source of real-world
market data. Copyright (c) 2026 AMM-hub — see LICENSE.</div>
""", 8))

html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"/>
<title>Through the Eye: a quick tour of MarketEye</title>
<style>{CSS}</style></head>
<body>{''.join(PAGES)}</body></html>"""

tmp = Path(tempfile.gettempdir()) / "marketeye_tour_print.html"
tmp.write_text(html, encoding="utf-8")
print(tmp)
