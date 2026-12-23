"""M04 Append-Only Snapshot Diff & Failure-Safe Change Detection Engine."""

import hashlib
import json
from typing import Any

from app.core.enums import RunStatus


def canonical_payload_hash(payload: dict[str, Any]) -> str:
    """Compute deterministic SHA-256 hash over normalized observation payload."""
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def detect_field_changes(
    prev_payload: dict[str, Any] | None,
    new_payload: dict[str, Any],
    run_status: str,
    tracked_fields: list[str] | None = None,
) -> dict[str, Any]:
    """Compare snapshot payloads while guaranteeing collection failures never emit 'no change'."""
    if run_status in (
        RunStatus.SOURCE_UNAVAILABLE.value,
        RunStatus.COLLECTION_FAILED.value,
        RunStatus.ACCESS_DENIED.value,
        RunStatus.DATA_UNAVAILABLE.value,
    ):
        return {
            "effective_run_status": run_status,
            "changes": [],
            "pipeline_alert": f"Collection halted cleanly with explicit failure state {run_status}; prior state preserved.",
        }

    new_hash = canonical_payload_hash(new_payload)
    if prev_payload is None:
        return {
            "effective_run_status": RunStatus.SUCCEEDED_WITH_CHANGES.value,
            "new_hash": new_hash,
            "changes": [
                {
                    "change_category": "NEW_OBSERVATION",
                    "field_name": "__record__",
                    "previous_value": None,
                    "new_value": new_hash,
                }
            ],
        }

    prev_hash = canonical_payload_hash(prev_payload)
    if prev_hash == new_hash:
        return {
            "effective_run_status": RunStatus.SUCCEEDED_NO_CHANGE.value,
            "new_hash": new_hash,
            "changes": [],
        }

    fields = tracked_fields or sorted(set(prev_payload.keys()) | set(new_payload.keys()))
    changes: list[dict[str, Any]] = []
    for key in fields:
        old_val = prev_payload.get(key)
        new_val = new_payload.get(key)
        if old_val != new_val:
            cat = _classify_change(key, old_val, new_val)
            changes.append({
                "change_category": cat,
                "field_name": key,
                "previous_value": None if old_val is None else str(old_val),
                "new_value": None if new_val is None else str(new_val),
            })

    return {
        "effective_run_status": (
            RunStatus.SUCCEEDED_WITH_CHANGES.value if changes else RunStatus.SUCCEEDED_NO_CHANGE.value
        ),
        "new_hash": new_hash,
        "changes": changes,
    }


def _classify_change(field_name: str, old_val: Any, new_val: Any) -> str:
    """Assign semantic change category for downstream alerts."""
    fname = field_name.lower()
    if "fee" in fname or "minimum_order" in fname:
        return "FEE_CHANGED"
    if "price" in fname or "subtotal" in fname or "total_payable" in fname:
        try:
            return "PRICE_INCREASED" if float(new_val) > float(old_val) else "PRICE_DECREASED"
        except (TypeError, ValueError):
            return "PRICE_CHANGED"
    if "promo" in fname or "discount" in fname:
        return "PROMOTION_ADDED" if new_val and not old_val else "PROMOTION_CHANGED"
    if "available" in fname or "status" in fname:
        return "AVAILABILITY_CHANGED"
    return "CONTENT_CHANGED"
