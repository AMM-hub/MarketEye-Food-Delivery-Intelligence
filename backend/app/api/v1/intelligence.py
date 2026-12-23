"""M10 Cross-Source Correlation, M16 Bilingual Sentiment, M11 Temporal Gate & M12 Weak Signals."""

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.enums import OperatingMode
from app.core.database import get_db
from app.core.security import require_authenticated_claims, resolve_operating_mode
from app.engines.analyst_qa import answer_analyst_question
from app.engines.correlation import correlate_cross_source_events
from app.engines.opportunity_and_prediction import (
    evaluate_prediction_gate,
    find_market_opportunities,
    run_walk_forward_backtest,
)
from app.engines.sentiment import analyze_customer_feedback
from app.engines.temporal_and_signals import (
    detect_weak_signals,
    evaluate_temporal_baseline_readiness,
)
from app.models.governance import DetectedChange, EvidenceSource
from app.schemas.api import AnalystQARequest, BacktestSeriesRequest

router = APIRouter(prefix="/intelligence", tags=["Expansion & Advanced Intelligence (M10-M16)"])


class SentimentAnalyzeRequest(BaseModel):
    text: str = Field(min_length=2)


@router.get("/correlations")
def get_cross_source_correlations(window_days: int = 7, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return cross-source co-occurrence hypotheses (never causation)."""
    return correlate_cross_source_events(db, window_days=window_days)


@router.post("/sentiment/analyze")
def analyze_feedback(
    body: SentimentAnalyzeRequest,
    claims: dict[str, Any] = Depends(require_authenticated_claims),
) -> dict[str, Any]:
    """Analyze bilingual Gulf Arabic / English customer feedback across 10 topics."""
    return analyze_customer_feedback(body.text)


@router.get("/temporal/status")
def get_temporal_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Report M11 180-day temporal baseline readiness (Unavailable until >=6m history accrues)."""
    return evaluate_temporal_baseline_readiness(db)


@router.get("/weak-signals")
def get_weak_signals(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Evaluate detected changes for >=2 independent source tiers before firing weak signals."""
    changes = db.execute(
        select(DetectedChange).order_by(desc(DetectedChange.detected_at)).limit(200)
    ).scalars().all()
    sources = {s.source_id: s.tier for s in db.execute(select(EvidenceSource)).scalars().all()}
    obs = [
        {
            "entity_key": c.entity_id,
            "signal_type": c.change_category,
            "source_tier": sources.get(c.source_id, 2),
            "observed_at": c.detected_at.isoformat(),
            "evidence_id": c.evidence_id,
        }
        for c in changes
    ]
    return detect_weak_signals(obs)


@router.get("/opportunities")
def get_market_opportunities(
    radius_km: float = Query(default=2.5, ge=0.5, le=10.0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """M17 Opportunity Finder: thin area x category gaps strictly labeled Hypothesis (demand_proven=False)."""
    return find_market_opportunities(db, radius_km=radius_km)


@router.get("/predictions")
def get_competitor_predictions(db: Session = Depends(get_db)) -> dict[str, Any]:
    """M18 Competitor Behavior Prediction: withheld as Unavailable until >=180d & back-test pass."""
    return evaluate_prediction_gate(db)


@router.post("/predictions/backtest")
def run_prediction_backtest(
    body: BacktestSeriesRequest,
    claims: dict[str, Any] = Depends(require_authenticated_claims),
) -> dict[str, Any]:
    """Execute expanding-window walk-forward Brier back-test before unlocking M18 predictions."""
    res = run_walk_forward_backtest(
        [pt.model_dump() for pt in body.series],
        horizon_days=body.horizon_days,
    )
    res["platform_id"] = body.platform_id
    res["event_type"] = body.event_type
    return res


@router.post("/qa")
def query_ai_analyst(
    body: AnalystQARequest,
    mode: OperatingMode = Depends(resolve_operating_mode),
    claims: dict[str, Any] = Depends(require_authenticated_claims),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Answer bilingual competitive-intelligence questions with mandatory evidence citations."""
    return answer_analyst_question(
        db,
        question=body.question,
        mode=mode.value,
        use_llm_if_configured=body.use_llm_if_configured,
    )
