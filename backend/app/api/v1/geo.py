"""M15 Geographic Market Intelligence & Bahrain Probe Coverage API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.engines.geo_intelligence import compute_bahrain_geo_coverage

router = APIRouter(prefix="/geo", tags=["Geographic Intelligence (M15)"])


@router.get("/map")
def get_bahrain_market_map(
    radius_km: float = Query(default=2.5, ge=0.5, le=10.0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return Bahrain restaurant geospatial markers, probe density & thin-coverage flags."""
    return compute_bahrain_geo_coverage(db, radius_km=radius_km)
