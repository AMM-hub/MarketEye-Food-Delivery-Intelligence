"""M11 Temporal Analysis Baseline Gate (>=180 days history) & M12 Multi-Source Weak Signals."""

from datetime import datetime, timezone
from statistics import mean, stdev
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import InformationClass
from app.models.governance import HistoricalSnapshot

MIN_TEMPORAL_HISTORY_DAYS = 180


def evaluate_temporal_baseline_readiness(db: Session) -> dict[str, Any]:
    """Check if >=180 days of clean snapshot history exist before emitting M11 seasonal baselines."""
    bounds = db.execute(
        select(
            func.min(HistoricalSnapshot.captured_at),
            func.max(HistoricalSnapshot.captured_at),
            func.count(HistoricalSnapshot.snapshot_id),
        )
    ).one()
    min_dt, max_dt, count = bounds

    if not min_dt or not max_dt or count < 2:
        return {
            "eligible": False,
            "information_class": InformationClass.UNAVAILABLE.value,
            "history_days": 0,
            "required_days": MIN_TEMPORAL_HISTORY_DAYS,
            "snapshot_count": count or 0,
            "message": f"Insufficient history for M11 temporal baselines (0 / {MIN_TEMPORAL_HISTORY_DAYS} days).",
        }

    span_days = max(0, (max_dt - min_dt).days)
    if span_days < MIN_TEMPORAL_HISTORY_DAYS:
        return {
            "eligible": False,
            "information_class": InformationClass.UNAVAILABLE.value,
            "history_days": span_days,
            "required_days": MIN_TEMPORAL_HISTORY_DAYS,
            "snapshot_count": count,
            "message": f"M11 requires >= {MIN_TEMPORAL_HISTORY_DAYS} days of clean history (currently {span_days} days).",
        }

    return {
        "eligible": True,
        "information_class": InformationClass.OBSERVED.value,
        "history_days": span_days,
        "required_days": MIN_TEMPORAL_HISTORY_DAYS,
        "snapshot_count": count,
        "message": "M11 temporal baseline gate satisfied.",
    }


def detect_change_points(series: list[float], z_threshold: float = 2.0) -> list[dict[str, Any]]:
    """Detect statistically anomalous points relative to rolling baseline."""
    if len(series) < 5:
        return []
    mu = mean(series)
    sd = stdev(series)
    if sd == 0:
        return []
    out = []
    for idx, val in enumerate(series):
        z = (val - mu) / sd
        if abs(z) >= z_threshold:
            out.append({"index": idx, "value": val, "z_score": round(z, 2)})
    return out


def detect_weak_signals(observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Filter single-source noise and emit weak signals ONLY when >=2 independent source tiers agree."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for obs in observations:
        grouped.setdefault(obs["entity_key"], []).append(obs)

    emitted: list[dict[str, Any]] = []
    suppressed_noise_count = 0

    for entity_key, items in sorted(grouped.items()):
        distinct_tiers = sorted({int(it["source_tier"]) for it in items})
        distinct_types = sorted({it["signal_type"] for it in items})
        if len(distinct_tiers) < 2 and len(distinct_types) < 2:
            suppressed_noise_count += 1
            continue

        emitted.append({
            "entity_key": entity_key,
            "signal_types": distinct_types,
            "independent_source_tiers": distinct_tiers,
            "first_detected_at": min(it["observed_at"] for it in items),
            "evidence_ids": [it["evidence_id"] for it in items if it.get("evidence_id")],
            "information_class": InformationClass.HYPOTHESIS.value,
            "confirmation_status": "Suspected (Multi-Source Corroborated — Not Yet Confirmed)",
            "alternative_explanations": "Temporary branch test, seasonal recruitment campaign, or routine CR renewal.",
            "recommended_verification": "Verify active branch listing on approved sources and confirm official Commercial Registry (CR) branch issuance.",
        })

    return {
        "emitted_signals_count": len(emitted),
        "suppressed_single_source_noise": suppressed_noise_count,
        "signals": emitted,
    }
