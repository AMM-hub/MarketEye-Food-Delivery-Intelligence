"""Gold dataset verification asserting Directive v2 precision & F1 quality targets."""

import json
from pathlib import Path

from app.engines.entity_resolution import score_product_pair, score_restaurant_pair
from app.engines.promo_classifier import classify_promotion

GOLD_DIR = Path(__file__).resolve().parent.parent / "gold_datasets"


def test_entity_resolution_gold_precision():
    pairs = json.loads((GOLD_DIR / "entity_pairs_gold.json").read_text(encoding="utf-8"))
    auto_merged_tp = 0
    auto_merged_fp = 0
    for item in pairs:
        res = score_restaurant_pair(item["left"], item["right"])
        if res["band"] == "AUTO_MERGE":
            if item["expected_match"]:
                auto_merged_tp += 1
            else:
                auto_merged_fp += 1

    precision = auto_merged_tp / (auto_merged_tp + auto_merged_fp)
    assert auto_merged_tp >= 4
    assert auto_merged_fp == 0, "False merge detected (e.g. cloud kitchen or distinct branch)!"
    assert precision >= 0.98


def test_product_matching_gold_precision():
    pairs = json.loads((GOLD_DIR / "product_matches_gold.json").read_text(encoding="utf-8"))
    tp = 0
    fp = 0
    for item in pairs:
        res = score_product_pair(item["left"], item["right"])
        if res["band"] == "AUTO_MATCH":
            if item["expected_match"]:
                tp += 1
            else:
                fp += 1

    precision = tp / (tp + fp)
    assert tp >= 2
    assert fp == 0, "Product trap failed (Double Beef vs Double Cheese or Meal vs Single)!"
    assert precision >= 0.95


def test_promo_classifier_gold_macro_f1():
    items = json.loads((GOLD_DIR / "promo_classes_gold.json").read_text(encoding="utf-8"))
    y_true: list[str] = []
    y_pred: list[str] = []
    for row in items:
        pred = classify_promotion(row["text"])
        y_true.append(row["expected_type"])
        y_pred.append(pred["promo_type"])
        # Verify funding attribution rule: NEVER infer funding unless explicitly disclosed
        assert pred["funding_source"] == row["expected_funding"]

    labels = sorted(set(y_true))
    f1_scores = []
    for lbl in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == lbl and p == lbl)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != lbl and p == lbl)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == lbl and p != lbl)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        f1_scores.append(f1)

    macro_f1 = sum(f1_scores) / len(f1_scores)
    assert macro_f1 >= 0.85, f"Promo classifier Macro F1={macro_f1:.3f} below 0.85 target"
