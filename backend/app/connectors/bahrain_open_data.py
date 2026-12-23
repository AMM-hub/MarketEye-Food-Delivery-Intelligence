"""REAL Tier 2 Connector for Bahrain Open Data Portal (data.gov.bh Explore API v2.1)."""

from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.base import GatedConnector
from app.core.enums import (
    AdmiraltyCredibility,
    AdmiraltyReliability,
    ConfidenceLabel,
    InformationClass,
    RunStatus,
)
from app.engines.arabic_norm import normalize_arabic, normalize_english
from app.engines.change_detection import canonical_payload_hash, detect_field_changes
from app.models.governance import DetectedChange, EvidenceRecord, HistoricalSnapshot
from app.models.restaurants import Restaurant, RestaurantBranch, RestaurantBrand

DATA_GOV_BH_URL = (
    "https://data.gov.bh/api/explore/v2.1/catalog/datasets/"
    "geographical-locations-of-restaurants-cafes/records"
)


class BahrainOpenDataConnector(GatedConnector):
    """Ingest real Bahrain restaurant & café GIS census records from data.gov.bh."""

    source_id = "SRC-007"
    job_name = "tier2_bahrain_open_data_restaurants"

    def execute(
        self,
        db: Session,
        limit: int = 100,
        where_clause: str | None = None,
        timeout_seconds: float = 15.0,
    ) -> dict[str, Any]:
        """Fetch live Opendatasoft Explore v2.1 records and update canonical Bahrain POIs."""
        params: dict[str, Any] = {"limit": min(limit, 100)}
        if where_clause:
            params["where"] = where_clause

        try:
            with httpx.Client(timeout=timeout_seconds) as client:
                resp = client.get(DATA_GOV_BH_URL, params=params)
                if resp.status_code in (401, 403, 429):
                    return {
                        "run_status": RunStatus.ACCESS_DENIED.value,
                        "error_class": f"HTTP_{resp.status_code}",
                        "error_message": f"Upstream returned status {resp.status_code}.",
                    }
                resp.raise_for_status()
                body = resp.json()
        except httpx.HTTPError as exc:
            return {
                "run_status": RunStatus.SOURCE_UNAVAILABLE.value,
                "error_class": type(exc).__name__,
                "error_message": str(exc),
            }

        results = body.get("results", [])
        if not results:
            return {
                "run_status": RunStatus.DATA_INCOMPLETE.value,
                "error_class": "EmptyResults",
                "error_message": "API returned zero restaurant records.",
            }

        now = datetime.now(timezone.utc)
        ev_id = f"EVID-DGOVBH-{now.strftime('%Y%m%d%H%M%S')}"
        ev = EvidenceRecord(
            evidence_id=ev_id,
            source_id=self.source_id,
            country_code="BH",
            source_url_or_ref=f"{DATA_GOV_BH_URL}?limit={params['limit']}",
            original_observation=f"Fetched {len(results)} official Bahrain restaurant/cafe GIS records from iGA Open Data Portal.",
            captured_at=now,
            collection_method="OPENDATASOFT_EXPLORE_API_V2_1",
            extracted_content_json={"total_count": body.get("total_count"), "fetched": len(results)},
            reliability=AdmiraltyReliability.A.value,
            credibility=AdmiraltyCredibility.ONE.value,
            admiralty_code="A1",
            confidence=ConfidenceLabel.HIGH.value,
            information_class=InformationClass.VERIFIED.value,
            verification_status="Verified",
        )
        db.add(ev)
        db.flush()

        ingested = 0
        changes = 0
        for rec in results:
            ext_key = f"DGOV-{rec.get('n')}"
            name_en = (rec.get("name") or "").strip() or "Unnamed Outlet"
            name_ar = (rec.get("l_sm") or "").strip()
            subtype = (rec.get("subtype") or rec.get("type") or "RESTAURANT").strip()
            gov = (rec.get("governorate") or "UNKNOWN").strip()
            block_no = rec.get("block")
            loc = rec.get("location") or {}
            lat = rec.get("y_latitude") or loc.get("lat")
            lon = rec.get("x_longitude") or loc.get("lon")

            norm_en = normalize_english(name_en, strip_stopwords=False)
            norm_ar = normalize_arabic(name_ar, strip_stopwords=False)

            payload = {
                "external_key": ext_key,
                "name_en": name_en,
                "name_ar": name_ar,
                "subtype": subtype,
                "governorate": gov,
                "block_no": block_no,
                "latitude": lat,
                "longitude": lon,
            }
            prev_snap = db.execute(
                select(HistoricalSnapshot)
                .where(HistoricalSnapshot.entity_key == ext_key)
                .order_by(HistoricalSnapshot.captured_at.desc())
                .limit(1)
            ).scalar_one_or_none()

            diff = detect_field_changes(
                prev_snap.payload_json if prev_snap else None,
                payload,
                RunStatus.SUCCEEDED_WITH_CHANGES.value,
                tracked_fields=["name_en", "subtype", "governorate", "block_no"],
            )
            if diff["changes"]:
                db.add(HistoricalSnapshot(
                    source_id=self.source_id,
                    entity_type="RestaurantBranch",
                    entity_key=ext_key,
                    content_sha256=diff["new_hash"],
                    payload_json=payload,
                    evidence_id=ev_id,
                    captured_at=now,
                ))
                for ch in diff["changes"]:
                    db.add(DetectedChange(
                        entity_type="RestaurantBranch",
                        entity_id=ext_key,
                        change_category=ch["change_category"],
                        field_name=ch["field_name"],
                        previous_value=ch["previous_value"],
                        new_value=ch["new_value"],
                        source_id=self.source_id,
                        evidence_id=ev_id,
                        confidence=ConfidenceLabel.HIGH.value,
                    ))
                    changes += 1

            # Upsert canonical Brand -> Restaurant -> Branch
            brand = db.execute(
                select(RestaurantBrand).where(RestaurantBrand.normalized_en == norm_en)
            ).scalar_one_or_none()
            if brand is None:
                brand = RestaurantBrand(
                    name_en=name_en,
                    name_ar=name_ar,
                    normalized_en=norm_en or ext_key.lower(),
                    normalized_ar=norm_ar,
                    primary_category=subtype,
                )
                db.add(brand)
                db.flush()

            rest = db.execute(
                select(Restaurant).where(Restaurant.brand_id == brand.brand_id)
            ).scalar_one_or_none()
            if rest is None:
                rest = Restaurant(
                    brand_id=brand.brand_id,
                    country_code="BH",
                    source_id=self.source_id,
                    evidence_id=ev_id,
                )
                db.add(rest)
                db.flush()

            branch = db.execute(
                select(RestaurantBranch).where(RestaurantBranch.external_source_key == ext_key)
            ).scalar_one_or_none()
            if branch is None:
                branch = RestaurantBranch(
                    restaurant_id=rest.restaurant_id,
                    branch_name_en=name_en,
                    branch_name_ar=name_ar,
                    governorate=gov,
                    block_no=block_no,
                    latitude=lat,
                    longitude=lon,
                    external_source_key=ext_key,
                    evidence_id=ev_id,
                )
                db.add(branch)

            ingested += 1

        db.flush()
        return {
            "run_status": (
                RunStatus.SUCCEEDED_WITH_CHANGES.value if changes > 0 else RunStatus.SUCCEEDED_NO_CHANGE.value
            ),
            "records_ingested": ingested,
            "changes_detected": changes,
        }
