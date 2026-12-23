"""M15 Geographic Market Intelligence Engine for Bahrain Governorates, Blocks & Probes."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engines.entity_resolution import haversine_meters
from app.models.measurement import Probe
from app.models.restaurants import Restaurant, RestaurantBranch, RestaurantBrand


def compute_bahrain_geo_coverage(
    db: Session,
    radius_km: float = 2.5,
) -> dict[str, Any]:
    """Compute spatial restaurant density around probes & across Bahrain without conflating density with demand."""
    probes = db.execute(select(Probe).order_by(Probe.probe_id)).scalars().all()
    rows = db.execute(
        select(RestaurantBranch, Restaurant, RestaurantBrand)
        .join(Restaurant, RestaurantBranch.restaurant_id == Restaurant.restaurant_id)
        .join(RestaurantBrand, Restaurant.brand_id == RestaurantBrand.brand_id)
    ).all()

    radius_m = radius_km * 1000.0
    markers: list[dict[str, Any]] = []
    gov_counts: dict[str, int] = {}

    for branch, _rest, brand in rows:
        gov_counts[branch.governorate] = gov_counts.get(branch.governorate, 0) + 1
        if branch.latitude is not None and branch.longitude is not None:
            markers.append({
                "branch_id": branch.branch_id,
                "name_en": brand.name_en,
                "name_ar": brand.name_ar,
                "category": brand.primary_category,
                "governorate": branch.governorate,
                "block_no": branch.block_no,
                "latitude": branch.latitude,
                "longitude": branch.longitude,
                "evidence_id": branch.evidence_id,
            })

    probe_coverage: list[dict[str, Any]] = []
    thin_gaps: list[dict[str, Any]] = []

    for p in probes:
        nearby = []
        cats: dict[str, int] = {}
        for m in markers:
            dist = haversine_meters(p.latitude, p.longitude, m["latitude"], m["longitude"])
            if dist is not None and dist <= radius_m:
                nearby.append(m)
                cats[m["category"]] = cats.get(m["category"], 0) + 1

        is_thin = len(nearby) < 3
        probe_coverage.append({
            "probe_id": p.probe_id,
            "area_name_en": p.area_name_en,
            "area_name_ar": p.area_name_ar,
            "governorate": p.governorate,
            "block_no": p.block_no,
            "density_tier": p.density_tier,
            "latitude": p.latitude,
            "longitude": p.longitude,
            "radius_km": radius_km,
            "outlets_within_radius": len(nearby),
            "top_categories": sorted(cats.items(), key=lambda kv: kv[1], reverse=True)[:5],
            "is_thin_supply": is_thin,
        })
        if is_thin:
            thin_gaps.append({
                "probe_id": p.probe_id,
                "area_name_en": p.area_name_en,
                "governorate": p.governorate,
                "observed_outlets": len(nearby),
                "demand_proven": False,
                "note": "Low observed supply within radius; requires independent demand evidence before commercial expansion.",
            })

    return {
        "radius_km": radius_km,
        "demand_proven": False,
        "disclaimer": "Restaurant supply density is never equated with proven consumer demand.",
        "total_mapped_outlets": len(markers),
        "by_governorate": [
            {"governorate": g, "branches": c}
            for g, c in sorted(gov_counts.items(), key=lambda kv: kv[1], reverse=True)
        ],
        "probes": probe_coverage,
        "thin_coverage_candidates": thin_gaps,
        "outlet_markers": markers[:200],
    }
