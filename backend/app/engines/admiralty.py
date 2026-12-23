"""Admiralty reliability/credibility grading, propagation & automated age decay."""

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import (
    AdmiraltyCredibility,
    AdmiraltyReliability,
    ConfidenceLabel,
    InformationClass,
)
from app.models.governance import EvidenceRecord

_CONFIDENCE_ORDER = {
    ConfidenceLabel.UNVERIFIED.value: 0,
    ConfidenceLabel.LOW.value: 1,
    ConfidenceLabel.MEDIUM.value: 2,
    ConfidenceLabel.HIGH.value: 3,
}


def calculate_confidence(
    information_class: InformationClass,
    source_assessments: list[dict],
) -> ConfidenceLabel:
    """Compute reproducible confidence from Admiralty ratings, deduplicating syndication.

    Each item in source_assessments expects:
        {"reliability": "A".."F", "credibility": 1..6, "syndication_group_id": str | None}
    """
    if information_class == InformationClass.VERIFIED:
        return ConfidenceLabel.HIGH

    if not source_assessments:
        return ConfidenceLabel.UNVERIFIED

    # Collapse syndicated reprints of a single press release into 1 independent source
    independent: list[tuple[str, int]] = []
    seen_syndication: set[str] = set()
    for item in source_assessments:
        syn_id = item.get("syndication_group_id")
        if syn_id:
            if syn_id in seen_syndication:
                continue
            seen_syndication.add(syn_id)
        rel = str(item.get("reliability", "F")).upper()
        cred = int(item.get("credibility", 6))
        independent.append((rel, cred))

    # Any F reliability or 5/6 credibility or conflicting severe rating flags Unverified
    if any(rel == AdmiraltyReliability.F.value or cred >= AdmiraltyCredibility.FIVE.value for rel, cred in independent):
        return ConfidenceLabel.UNVERIFIED

    ab_high = [
        (r, c) for r, c in independent
        if r in (AdmiraltyReliability.A.value, AdmiraltyReliability.B.value) and c <= 2
    ]
    if len(ab_high) >= 2:
        return ConfidenceLabel.HIGH

    ab_med = [
        (r, c) for r, c in independent
        if r in (AdmiraltyReliability.A.value, AdmiraltyReliability.B.value) and c <= 3
    ]
    c_agree = [
        (r, c) for r, c in independent
        if r == AdmiraltyReliability.C.value and c <= 3
    ]
    if ab_med or len(c_agree) >= 2:
        return ConfidenceLabel.MEDIUM

    return ConfidenceLabel.LOW


def propagate_confidence(input_confidences: list[str], corroborated: bool = False) -> ConfidenceLabel:
    """Derived finding takes lowest input confidence unless corroborated independently."""
    if not input_confidences:
        return ConfidenceLabel.UNVERIFIED
    lowest_score = min(_CONFIDENCE_ORDER.get(c, 0) for c in input_confidences)
    if corroborated and lowest_score == 1:
        lowest_score = 2
    for label, rank in _CONFIDENCE_ORDER.items():
        if rank == lowest_score:
            return ConfidenceLabel(label)
    return ConfidenceLabel.UNVERIFIED


def compute_decay_deadline(
    evidence_domain: str,
    captured_at: datetime,
    promo_end_date: date | None = None,
) -> datetime | None:
    """Compute Directive v2 decay timestamps (prices/fees 7d, promos end_date, ownership 12m)."""
    base = captured_at if captured_at.tzinfo else captured_at.replace(tzinfo=timezone.utc)
    domain = evidence_domain.lower()
    if domain in ("price", "fee", "basket"):
        return base + timedelta(days=7)
    if domain == "promotion":
        if promo_end_date:
            return datetime(
                promo_end_date.year, promo_end_date.month, promo_end_date.day,
                23, 59, 59, tzinfo=timezone.utc,
            )
        return base + timedelta(days=14)
    if domain == "ownership":
        return base + timedelta(days=365)
    return None


def scan_decayed_evidence(db: Session, as_of: datetime | None = None) -> int:
    """Mark stale evidence records past decays_at for re-verification."""
    now = as_of or datetime.now(timezone.utc)
    stale_rows = db.execute(
        select(EvidenceRecord).where(
            EvidenceRecord.decays_at.is_not(None),
            EvidenceRecord.decays_at <= now,
            EvidenceRecord.is_stale.is_(False),
        )
    ).scalars().all()
    for row in stale_rows:
        row.is_stale = True
    db.flush()
    return len(stale_rows)
