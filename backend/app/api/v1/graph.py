"""M13 Knowledge Graph & M04 Historical Reconstruction API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.engines.ownership_graph import build_knowledge_graph
from app.models.governance import HistoricalSnapshot

router = APIRouter(prefix="/graph", tags=["Graph Intelligence (M13) & History"])


@router.get("/network")
def get_network_graph(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return full entity-relationship graph (Verified vs Inferred edges) + group rankings."""
    return build_knowledge_graph(db)


@router.get("/history/{entity_key}")
def get_entity_history(entity_key: str, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """Reconstruct append-only historical snapshots for a given entity key."""
    rows = db.execute(
        select(HistoricalSnapshot)
        .where(HistoricalSnapshot.entity_key == entity_key)
        .order_by(desc(HistoricalSnapshot.captured_at))
    ).scalars().all()
    return [
        {
            "snapshot_id": r.snapshot_id,
            "entity_type": r.entity_type,
            "entity_key": r.entity_key,
            "content_sha256": r.content_sha256,
            "payload": r.payload_json,
            "evidence_id": r.evidence_id,
            "captured_at": r.captured_at,
        }
        for r in rows
    ]
