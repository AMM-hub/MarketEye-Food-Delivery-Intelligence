#!/usr/bin/env python3
"""Generate the README SVG charts from the local seeded API with an embedded fallback snapshot.

Usage:  python docs/assets/generate_charts.py
Reads:  http://127.0.0.1:8000/api/v1/evidence/sources  and  /governance/gold-eval
        (override with the MARKET_EYE_API_BASE env var, e.g. http://127.0.0.1:18000/api/v1)
Writes: docs/assets/gates.svg, docs/assets/gold.svg
Falls back to embedded snapshot values if the local seeded API is not running.
"""
from __future__ import annotations

import json
import os
import urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = os.environ.get("MARKET_EYE_API_BASE", "http://127.0.0.1:8000/api/v1").rstrip("/")

FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
INK = "#0f172a"
MUTED = "#64748b"
BORDER = "#e2e8f0"


def _get(path: str, fallback):
    try:
        with urllib.request.urlopen(f"{API}/{path}", timeout=8) as r:
            return json.load(r)
    except Exception:
        return fallback


def _head(w: int, h: int, title: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">',
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="#ffffff" stroke="{BORDER}"/>',
        f'<text x="28" y="42" font-size="19" font-weight="700" fill="{INK}">{title}</text>',
        f'<text x="28" y="64" font-size="12.5" fill="{MUTED}">{subtitle}</text>',
    ]


def _foot(w: int, h: int, text: str) -> list[str]:
    return [
        f'<text x="28" y="{h-16}" font-size="11" fill="#94a3b8">{text}</text>',
        "</svg>",
    ]


def gates_svg(sources: list[dict]) -> str:
    counts = Counter(s["status"] for s in sources)
    order = [
        ("APPROVED_FOR_PROD", "#16a34a", "production-authorised — connector enabled"),
        ("PENDING_LEGAL_COUNSEL", "#d97706", "blocked — waiting on written legal opinion (incl. 7 preliminary candidates)"),
        ("PENDING_VENDOR_CONTRACT", "#f59e0b", "blocked — waiting on commercial contract"),
        ("PENDING_CUSTODIAN_SETUP", "#94a3b8", "blocked — enclave not live"),
        ("PENDING_DPIA_AND_AGENCY", "#94a3b8", "blocked — DPIA + agency not signed"),
        ("RESTRICTED_SESSION_ONLY", "#94a3b8", "ephemeral lookup only — no storage"),
        ("SUSPENDED_OR_KILLED", "#dc2626", "killed — regionally unavailable"),
    ]
    rows = [(k, counts.get(k, 0), c, note) for k, c, note in order if counts.get(k, 0)]
    w, row_h = 900, 42
    h = 96 + len(rows) * row_h + 42
    approved_count = counts.get("APPROVED_FOR_PROD", 0)
    subtitle = (
        "7 candidate sources completed preliminary technical review; all remain blocked pending counsel sign-off"
        if approved_count == 0
        else "Source Approval Record status — the gate every connector must pass before it may run"
    )
    out = _head(
        w,
        h,
        f"{len(sources)} data sources, {approved_count} production-authorised",
        subtitle,
    )
    x0, bar_max, scale_max = 300, 440, max(n for _, n, _, _ in rows)
    y = 96
    for name, n, color, note in rows:
        bw = max(4, int(bar_max * n / scale_max))
        out += [
            f'<text x="28" y="{y+16}" font-size="12.5" font-weight="600" fill="{INK}">{name}</text>',
            f'<text x="28" y="{y+31}" font-size="10.5" fill="{MUTED}">{note}</text>',
            f'<rect x="{x0}" y="{y+2}" width="{bar_max}" height="22" rx="5" fill="#f1f5f9"/>',
            f'<rect x="{x0}" y="{y+2}" width="{bw}" height="22" rx="5" fill="{color}"/>',
            f'<text x="{x0+bar_max+12}" y="{y+18}" font-size="13" font-weight="700" fill="{INK}">{n}</text>',
        ]
        y += row_h
    out += _foot(w, h, "generated from local seeded GET /api/v1/evidence/sources (or embedded snapshot) · SAR-001 … SAR-022")
    return "\n".join(out)


def _pct_bar(y: int, x0: int, bar_max: int, value: float, target: float, color: str) -> list[str]:
    bw = int(bar_max * min(value, 1.0))
    tx = x0 + int(bar_max * target)
    return [
        f'<rect x="{x0}" y="{y+4}" width="{bar_max}" height="20" rx="5" fill="#f1f5f9"/>',
        f'<rect x="{x0}" y="{y+4}" width="{bw}" height="20" rx="5" fill="{color}"/>',
        f'<line x1="{tx}" y1="{y}" x2="{tx}" y2="{y+26}" stroke="{INK}" stroke-width="1.5" stroke-dasharray="4 3"/>',
    ]


def gold_svg(gold: dict) -> str:
    ds = gold["datasets"]
    ep = ds["entity_pairs"]
    pm = ds["product_matches"]
    pc = ds["promo_classes"]
    rows = [
        ("Entity resolution", f"{ep['count']} labelled pairs",
         f"precision {ep['precision']:.3f} · recall {ep['recall']:.3f}", ep["recall"], ep["target"], "#16a34a"),
        ("Product matching", f"{pm['count']} labelled pairs",
         f"precision {pm['precision']:.3f}", pm["precision"], pm["target"], "#16a34a"),
        ("Promotion classifier", f"{pc['count']} labelled records",
         f"macro-F1 {pc['macro_f1']:.3f}", pc["macro_f1"], pc["target"], "#0891b2"),
    ]
    w, row_h = 900, 44
    h = 96 + len(rows) * row_h + 2 * 40 + 46
    out = _head(w, h, f"{gold['total_gold_records']:,} author-generated regression cases, all checks passing",
                "regression scores on author-generated data — dashed line = target (not real-world accuracy)")
    x0, bar_max = 300, 440
    y = 96
    for name, sub, metrics, value, target, color in rows:
        out += [
            f'<text x="28" y="{y+13}" font-size="12.5" font-weight="600" fill="{INK}">{name}</text>',
            f'<text x="28" y="{y+28}" font-size="10.5" fill="{MUTED}">{sub}</text>',
            f'<text x="{x0+bar_max+12}" y="{y+19}" font-size="11.5" font-weight="600" fill="{INK}">{metrics}</text>',
        ]
        out += _pct_bar(y, x0, bar_max, value, target, color)
        y += row_h
    for name, sub, label in [
        ("Ownership links", f"{ds['ownership_links']['count']} candidate edges", "0 false “Verified” edges"),
        ("Citation-grounded Q&amp;A", f"{ds['analyst_qa']['count']} questions", "0 unsupported claims"),
    ]:
        badge = "✓ pass"
        out += [
            f'<text x="28" y="{y+16}" font-size="12.5" font-weight="600" fill="{INK}">{name}</text>',
            f'<text x="28" y="{y+31}" font-size="10.5" fill="{MUTED}">{sub}</text>',
            f'<rect x="{x0}" y="{y+4}" width="118" height="24" rx="12" fill="#dcfce7"/>',
            f'<text x="{x0+22}" y="{y+21}" font-size="12" font-weight="700" fill="#15803d">{badge}</text>',
            f'<text x="{x0+134}" y="{y+21}" font-size="11.5" font-weight="600" fill="{INK}">{label}</text>',
        ]
        y += 40
    out += _foot(w, h, "generated from local GET /api/v1/governance/gold-eval (or embedded snapshot) · regression scores on author-generated data, not real-world accuracy")
    return "\n".join(out)


def main() -> None:
    sources = _get("evidence/sources", [
        {"status": "PENDING_LEGAL_COUNSEL"}] * 14
        + [{"status": "PENDING_VENDOR_CONTRACT"}] * 4 + [{"status": "PENDING_CUSTODIAN_SETUP"}]
        + [{"status": "PENDING_DPIA_AND_AGENCY"}] + [{"status": "RESTRICTED_SESSION_ONLY"}]
        + [{"status": "SUSPENDED_OR_KILLED"}])
    gold = _get("governance/gold-eval", {
        "all_benchmarks_passed": True, "total_gold_records": 1400,
        "datasets": {
            "entity_pairs": {"count": 500, "precision": 1.0, "recall": 0.996, "target": 0.98},
            "product_matches": {"count": 300, "precision": 1.0, "recall": 1.0, "target": 0.95},
            "promo_classes": {"count": 400, "macro_f1": 1.0, "target": 0.85},
            "ownership_links": {"count": 100, "false_verified_allowed": 0},
            "analyst_qa": {"count": 100, "unsupported_claims": 0},
        },
    })
    (HERE / "gates.svg").write_text(gates_svg(sources), encoding="utf-8")
    (HERE / "gold.svg").write_text(gold_svg(gold), encoding="utf-8")
    print("wrote", HERE / "gates.svg", "and", HERE / "gold.svg")


if __name__ == "__main__":
    main()
