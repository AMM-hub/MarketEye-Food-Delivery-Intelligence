#!/usr/bin/env python3
"""Build a self-contained HTML brochure for the Through the Eye tour.

Usage:  python docs/assets/build_tour_pdf.py   (writes HTML into a temp dir and prints its path)
Then:   brave.exe --headless=new --no-pdf-header-footer --print-to-pdf=docs/Through-the-Eye.pdf \
                  file:///<temp html>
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
  background: #0b1220; color: #e2e8f0; font-size: 10.5px; line-height: 1.5;
  -webkit-print-color-adjust: exact; print-color-adjust: exact;
}
.page {
  width: 210mm; height: 297mm; padding: 13mm 14mm 15mm; page-break-after: always;
  position: relative; overflow: hidden; background: #0b1220;
}
.page:last-child { page-break-after: auto; }
.page-header {
  display: flex; justify-content: space-between; align-items: center;
  border-bottom: 1px solid #1e293b; padding-bottom: 6px; margin-bottom: 12px;
  font-family: 'Consolas', 'SFMono-Regular', monospace; font-size: 8.5px; letter-spacing: .08em;
}
.brand { color: #38bdf8; font-weight: 700; }
.kicker { color: #64748b; }
h1 { font-size: 30px; line-height: 1.12; margin: 0 0 10px; color: #f8fafc; letter-spacing: -0.01em; }
h2 { font-size: 17px; margin: 0 0 9px; color: #f8fafc; }
h3 { font-size: 11px; margin: 12px 0 5px; color: #7dd3fc; text-transform: uppercase; letter-spacing: .06em; }
p { margin: 0 0 7px; color: #cbd5e1; }
ul { margin: 0 0 7px; padding-left: 15px; }
li { margin-bottom: 3.5px; color: #cbd5e1; }
code { font-family: 'Consolas', monospace; font-size: 9px; background: #111c2e; color: #7dd3fc;
  padding: 1px 4px; border-radius: 3px; }
pre { background: #0f172a; border: 1px solid #1e293b; border-radius: 8px; padding: 9px 11px;
  font-family: 'Consolas', monospace; font-size: 8.5px; color: #a5f3fc; white-space: pre-wrap; margin: 0 0 9px; line-height: 1.4; }
.notice { border: 1px solid #0e7490; background: #082f49; color: #a5f3fc; border-radius: 8px;
  padding: 7px 10px; margin: 0 0 10px; font-size: 9.5px; }
.notice b { color: #e0f2fe; }
.tagline { color: #94a3b8; font-size: 12px; margin-bottom: 12px; }
.shot { width: 90%; border: 1px solid #1e293b; border-radius: 8px; display: block; margin: 3px auto 6px; }
.caption { color: #64748b; font-size: 8.5px; margin: -2px 0 8px; text-align: center; }
.cols { display: flex; gap: 12px; }
.cols > div { flex: 1; }
.card { background: #0f172a; border: 1px solid #1e293b; border-radius: 8px; padding: 8px 10px; margin-bottom: 7px; }
.card h4 { margin: 0 0 3px; font-size: 10.5px; color: #e2e8f0; }
.card p { margin: 0; font-size: 9.5px; color: #94a3b8; }
.cover-mark { font-family: 'Consolas', monospace; font-size: 9px; color: #38bdf8; letter-spacing: .18em; }
.cover-meta { position: absolute; bottom: 12mm; left: 14mm; right: 14mm; border-top: 1px solid #1e293b;
  padding-top: 8px; font-family: 'Consolas', monospace; font-size: 8.5px; color: #64748b;
  display: flex; justify-content: space-between; }
.big { font-size: 12.5px; color: #e2e8f0; }
.mono { font-family: 'Consolas', monospace; }
table { width: 100%; border-collapse: collapse; margin: 0 0 9px; font-size: 9.5px; }
th { text-align: left; color: #7dd3fc; font-weight: 600; border-bottom: 1px solid #1e293b; padding: 4px 6px 4px 0; }
td { border-bottom: 1px solid #131f33; padding: 4px 6px 4px 0; color: #cbd5e1; vertical-align: top; }
td b { color: #f1f5f9; }
.footer-note { position: absolute; bottom: 8mm; left: 14mm; right: 14mm; font-size: 8px; color: #475569;
  border-top: 1px solid #1e293b; padding-top: 5px; display: flex; justify-content: space-between; }
"""

EPI_ROWS = [
    ("Verified", "Confirmed against a primary record (filing, registry entry)."),
    ("Observed", "Seen directly by a cleared collector at a point in time."),
    ("Panel-reported", "Submitted by a consented consumer-panel member."),
    ("Estimated", "Modelled from data; published only with an interval."),
    ("Hypothesis", "An analyst lead, not yet evidence."),
    ("Prediction", "Forward-looking call with horizon and probability."),
    ("Unavailable", "The system declines to answer and says why."),
]

ADMIRALTY_L = [
    ("A", "Authoritative"), ("B", "Usually reliable"), ("C", "Fairly reliable"),
    ("D", "Not usually reliable"), ("E", "Unreliable"), ("F", "Cannot be judged"),
]
ADMIRALTY_C = [
    ("1", "Confirmed by an independent source"), ("2", "Probably true"), ("3", "Possibly true"),
    ("4", "Doubtful"), ("5", "Improbable"), ("6", "Cannot be judged"),
]

EPI_TABLE = "<table><tr><th>Badge</th><th>What it means</th></tr>" + "".join(
    f"<tr><td><b>{a}</b></td><td>{b}</td></tr>" for a, b in EPI_ROWS
) + "</table>"

ADM_TABLE = "<div class='cols'><div><table><tr><th>Rel.</th><th>Source</th></tr>" + "".join(
    f"<tr><td><b>{a}</b></td><td>{b}</td></tr>" for a, b in ADMIRALTY_L
) + "</table></div><div><table><tr><th>Cred.</th><th>Information</th></tr>" + "".join(
    f"<tr><td><b>{a}</b></td><td>{b}</td></tr>" for a, b in ADMIRALTY_C
) + "</table></div></div>"

PAGES = []

PAGES.append("""
<section class="page">
  <div class="page-header"><span class="brand">MARKET EYE</span><span class="kicker">Fictionalized Showcase Edition</span></div>
  <div style="margin-top:44mm">
    <div class="cover-mark">THROUGH THE EYE</div>
    <h1 style="font-size:42px; margin-top:8px;">Through the Eye:<br/>a quick tour of MarketEye</h1>
    <p class="tagline">A guided walkthrough of a competitive-intelligence dashboard that is built to say
    "I don't know" — and why that is harder than it sounds.</p>
    <div class="notice">
      <b>Fictional data — prototype only.</b> The platforms, restaurant groups, banks, exchanges and
      regulatory events shown throughout (<code>SwiftBite</code>, <code>DuneDash</code>, <code>PearlDrop</code>,
      <code>BayExpress</code>, <code>CoralRunner</code>, <code>OasisEdge</code>, <code>GulfCart</code>) are
      synthetic fixtures created for this demo. Nothing here is scraped or real. Portfolio / R&amp;D
      prototype — not a certified compliance product.
    </div>
    <div class="cols" style="margin-top:12px;">
      <div class="card"><h4>What this is</h4><p>Six stops through the running app, a badge-reading guide,
      the one rule behind the design, a glossary and an honest list of the demo's edges.</p></div>
      <div class="card"><h4>How to read it</h4><p>Start anywhere. Every screenshot is from the seeded
      fictional demo with the synthetic-data banner visible.</p></div>
    </div>
  </div>
  <div class="cover-meta"><span>github.com/AMM-hub/MarketEye-Food-Delivery-Intelligence</span><span>docs/THROUGH_THE_EYE.md</span></div>
</section>
""")

PAGES.append(page("1 · A dashboard that refuses to answer", """
<p>Open most market-intelligence tools and every tile has a number. It is only later, when someone asks
<i>"where did that come from?"</i>, that the trouble starts — a scraped screen, a screenshot of a
screenshot, a figure nobody can trace.</p>
<p class="big"><b>MarketEye was built around the opposite instinct.</b> Every figure is a claim, every
claim has to point at evidence, and every piece of evidence has to come from a source that was cleared
to collect it. When any link in that chain is missing, the screen says
<span class="mono">Unavailable</span> — with the reason attached.</p>
<h3>The one rule: nothing enters without a clearance slip</h3>
<p>Before any data can appear, a source needs a <b>Source Approval Record (SAR)</b>. The register has 22
entries and <b>none</b> is cleared for production use: seven passed preliminary technical review and wait
on legal sign-off; the rest sit at contract, custodian or DPIA stages.</p>
<pre>  a claim on the dashboard
      │  "PearlDrop launched in Bahrain …"      badge: Verified · High
      ▼
  an evidence record
      │  EVID-VER-PRD-LAUNCH   Admiralty A1   captured 2026-12-19
      │  collection method: SYNTHETIC_DEMO_VERIFIED_FIXTURE
      ▼
  a registered source  (SRC-013 — a demo press page)
      ▼
  a Source Approval Record  →  PENDING_LEGAL_COUNSEL</pre>
<p>The last line is the interesting one: the showcase ships <b>labelled synthetic fixtures</b> so the
interface can be demonstrated without touching a live platform; any <i>live</i> collection through that
source would still be stopped by its SAR. The label is visible in the Evidence Drawer.</p>
""", 2))

PAGES.append(page("2 · How to read the badges", f"""
<p>Every statement carries one of seven <b>epistemic classes</b> — the grammar of the UI:</p>
{EPI_TABLE}
<p>Next to many claims is an <b>Admiralty code</b>: the letter rates the source, the number rates the
information. <span class="mono">A1</span> = authoritative source, independently confirmed.</p>
{ADM_TABLE}
<p><b>Evidence also expires.</b> Fee and price observations carry a 7-day decay clock; ownership edges
last 365 days. Past the deadline a record is marked stale and must be re-verified — a market move from
last month is not evidence about today.</p>
""", 3))

PAGES.append(page("Stop 1 · The cover page", f"""
<img class="shot" src="{img('dashboard.png')}" alt="Executive overview dashboard"/>
<p class="caption">The synthetic-data banner and NO LIVE PLATFORM SCRAPING badge stay on every screen.</p>
<ul>
  <li>The first thing to read is not the headline count but <b>0 / 22</b>: <i>Approved sources (SAR) —
      Strict Legal SAR Gate</i>. Nobody has been cleared, and the front page says so.</li>
  <li>Four developments are ranked at the top, each with a class badge and an evidence ID.</li>
  <li><b>Alert usefulness</b> reads <span class="mono">Unavailable</span> with <span class="mono">Votes: 0</span> —
      no decisions recorded, so nothing honest to compute.</li>
  <li>The <b>point-in-time</b> control replays what was known on a chosen date, from an append-only history.</li>
</ul>
""", 4))

PAGES.append(page("Stop 2 · Follow a claim into the Evidence Drawer", f"""
<img class="shot" src="{img('evidence-drawer.png')}" alt="Evidence drawer open over the dashboard"/>
<ul>
  <li><b>Evidence ID</b> (<span class="mono">EVID-VER-PRD-LAUNCH</span>) with a <i>Copy ID</i> button.</li>
  <li><b>Badge + grade</b> — <span class="mono">Verified · A1 · High</span>, matching the Admiralty table.</li>
  <li><b>Source</b> — <span class="mono">SRC-013</span>, the registered feed the record belongs to.</li>
  <li><b>Original observation</b> — the raw sentence captured, unedited.</li>
  <li><b>Collection method</b> — <span class="mono">SYNTHETIC_DEMO_VERIFIED_FIXTURE</span>: a labelled
      showcase fixture, not a live capture.</li>
  <li><b>Captured at (UTC)</b> + <b>authoritative reference URL</b> so a reviewer can go and check; a
      <b>structured payload</b> with the extracted fields.</li>
  <li>Past its decay date, a record shows a <b>Stale / Re-verify</b> warning.</li>
</ul>
""", 5))

PAGES.append(page("Stop 3 · Watch the gate say no", f"""
<img class="shot" src="{img('baskets-demo.png')}" alt="Baskets and Fees — synthetic demo preview"/>
<p class="caption">Synthetic Demo Preview: badged Observed · SYNTHETIC DEMO · NOT LIVE.</p>
<ul>
  <li>A fixed probe (Seef District), time slot, basket and one isolated customer state feed a relative
      index and a per-platform fee breakdown — all explicitly fictional.</li>
  <li>Now press <b>Live SAR Gate View</b> …</li>
</ul>
""", 6))

PAGES.append(page("Stop 3 (continued) · The refusal is the feature", f"""
<img class="shot" src="{img('baskets-gate.png')}" alt="Baskets and Fees — live SAR gate view showing Unavailable"/>
<p>The same cell flips to <span class="mono">Unavailable · Pending Legal Counsel</span>:</p>
<div class="notice"><b>"Live Basket Observations Currently Unavailable for Selected Cell.</b> Tier 4
Manual Protocol (SRC-021) status: Pending Legal Counsel. No fabricated basket metrics shown." — with
reason chips: <span class="mono">Reason: no_observations</span> · <span class="mono">SRC-021 (Tier 4):
Pending Legal Counsel</span> · <span class="mono">SRC-020 (Tier 3 Panel): Pending DPIA &amp; Agency</span>.</div>
<p>The same pattern repeats on the Evidence screen: <b>Run Tier-2 Sync (SAR-gated)</b> refuses the
attempt, records it in the audit log, and nothing reaches the network.</p>
""", 7))

PAGES.append(page("Stop 4 · The map, and what maps usually get wrong", f"""
<img class="shot" src="{img('map.png')}" alt="Market map of Bahrain probes"/>
<ul>
  <li>Ten fixed probes across Bahrain's governorates carry a 2.5 km catchment ring coloured by restaurant
      supply density.</li>
  <li>The page carries its own caveat: <i>restaurant supply density is never equated with proven consumer
      demand.</i> Sparse areas are labelled <b>Thin Supply</b> and their demand is explicitly
      <b>unproven</b>.</li>
  <li>Click a row to recentre the map. Map tiles default to OpenStreetMap and can be swapped at runtime.</li>
</ul>
""", 8))

PAGES.append(page("Stop 5 · The ledger: sources, benchmarks, custody", f"""
<img class="shot" src="{img('evidence.png')}" alt="Source and evidence screen"/>
<ul>
  <li>The <b>SAR ledger</b> — all 22 records with gate states, searchable and filterable by tier.</li>
  <li><b>Five Gold Datasets (1,400 records)</b> with a caption worth reading twice: <i>Regression tests on
      self-generated data — not a market-accuracy metric.</i></li>
  <li><b>Custodian aggregates</b> — coarse ranges only under suppression rules (≥ 5 contributor groups
      per cell, dominance cap, 30-day lag), designed for a separate custodian database.</li>
  <li><b>Kill Criteria</b>, a <b>cryptographic audit chain</b> that verifies on load, the PDPL 72-hour
      incident register, and the <b>Collection Run Audit Log</b> where blocked sync attempts appear.</li>
</ul>
""", 9))

PAGES.append(page("Stop 6 · Turn the page around (العربية)", f"""
<img class="shot" src="{img('arabic-rtl.png')}" alt="Arabic RTL executive overview"/>
<ul>
  <li>Click <b>العربية (RTL)</b> and the whole application mirrors: navigation rail moves right, cards
      flip, labels and notices switch to Arabic.</li>
  <li>What does <i>not</i> change is the substance — the same evidence IDs, numbers and badges.</li>
  <li>Arabic is a first-class view, not a translated sticker: the backend normalises Gulf Arabic variants
      before matching or classifying.</li>
</ul>
<h3>A short glossary</h3>
<table>
<tr><th>Term</th><th>Meaning in this project</th></tr>
<tr><td><b>KIQ</b></td><td>Key Intelligence Question — the decision question a screen answers.</td></tr>
<tr><td><b>SAR</b></td><td>Source Approval Record — the clearance a connector must hold before running.</td></tr>
<tr><td><b>Evidence record</b></td><td>Provenance object behind a claim: observation, source, grade, timestamps, decay.</td></tr>
<tr><td><b>Admiralty code</b></td><td>Two-part source/information reliability grade (A–F × 1–6).</td></tr>
<tr><td><b>Decay / stale</b></td><td>Evidence past its freshness window; must be re-verified before reuse.</td></tr>
<tr><td><b>Custodian enclave</b></td><td>Separate database designed to release only coarse, suppressed aggregates.</td></tr>
</table>
""", 10))

PAGES.append(page("What this demo is not · Take it for a spin", """
<h3>Be honest about the edges</h3>
<div class="card"><h4>Not a live feed</h4><p>Default state has <b>0</b> production-authorised sources;
nothing is scraped.</p></div>
<div class="card"><h4>Not a custodian</h4><p>The enclave is a design with working guards, not a running
independent entity.</p></div>
<div class="card"><h4>Not a finished security product</h4><p>MFA is not implemented and login throttling is
in-memory per process.</p></div>
<div class="card"><h4>Not a market forecast</h4><p>Benchmark scores are regression tests on generated
data — ignore them as accuracy.</p></div>
<h3>Take it for a spin (five minutes)</h3>
<ul>
  <li>Sign in as <code>analyst@marketeye.bh</code> / <code>MarketEye!Analyst2026</code> and open the
      <b>Executive Overview</b>.</li>
  <li>Click the first evidence chip (<span class="mono">EVID-VER-PRD-LAUNCH</span>) and read the drawer.</li>
  <li>Go to <b>Baskets &amp; Fees</b>, view the Synthetic Demo Preview, then press <b>Live SAR Gate View</b>.</li>
  <li>Open <b>Source &amp; Evidence</b> and press <b>Run Tier-2 Sync (SAR-gated)</b> — expect a clean refusal.</li>
  <li>Click <b>العربية (RTL)</b>, switch back; open <b>Market Map</b> and click a probe row.</li>
</ul>
<p>Running the app yourself takes about a minute — see the Quickstart in
<span class="mono">README.md</span>. Further reading: <span class="mono">ARCHITECTURE.md</span> ·
<span class="mono">LEGAL_AND_GOVERNANCE.md</span> · <span class="mono">EVIDENCE_AUDIT.md</span> ·
<span class="mono">MAP_TILES.md</span>.</p>
<div class="notice">Fictional data, prototype only. Not a commercial data broker, not a scraping tool, not
a certified compliance product, not a live custodian enclave, and not a source of real-world market data.
Copyright (c) 2026 AMM-hub — see LICENSE.</div>
""", 11))

html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"/>
<title>Through the Eye: a quick tour of MarketEye</title>
<style>{CSS}</style></head>
<body>{''.join(PAGES)}</body></html>"""

tmp = Path(tempfile.gettempdir()) / "marketeye_tour_print.html"
tmp.write_text(html, encoding="utf-8")
print(tmp)
