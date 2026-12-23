"""Full 5-Gold-Dataset Benchmarks validating Directive v2 precision, Macro F1 & compliance gates."""

import json
from pathlib import Path

from app.engines.gold_eval import GOLD_DIR, run_all_gold_evaluations
from app.engines.ownership_graph import validate_ownership_edge


def test_ownership_links_gold_zero_false_verified():
    rows = json.loads((GOLD_DIR / "ownership_links_gold.json").read_text(encoding="utf-8"))
    assert len(rows) >= 25
    for item in rows:
        try:
            validate_ownership_edge(item["verification_status"], item["evidence_reliability"])
            ok = True
        except ValueError:
            ok = False
        assert ok is item["expected_valid"], f"Ownership link failure on {item['id']}: {item['note']}"


def test_unified_all_five_gold_datasets_pass(db_sessions):
    mdb, _ = db_sessions
    res = run_all_gold_evaluations(mdb)
    assert res["all_benchmarks_passed"] is True
    ds = res["datasets"]
    assert ds["entity_pairs"]["count"] >= 30
    assert ds["entity_pairs"]["auto_merge_fp"] == 0
    assert ds["entity_pairs"]["precision"] >= 0.98
    assert ds["product_matches"]["count"] >= 20
    assert ds["product_matches"]["auto_match_fp"] == 0
    assert ds["product_matches"]["precision"] >= 0.95
    assert ds["promo_classes"]["count"] >= 32
    assert ds["promo_classes"]["macro_f1"] >= 0.85
    assert ds["promo_classes"]["funding_mismatches"] == 0
    assert ds["ownership_links"]["false_verified_allowed"] == 0
    assert ds["analyst_qa"]["count"] >= 15
    assert ds["analyst_qa"]["unsupported_claims"] == 0
