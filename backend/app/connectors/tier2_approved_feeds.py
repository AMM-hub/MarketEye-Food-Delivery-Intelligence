"""SAR-Gated Approved Tier-2 Connectors for SRC-009, SRC-010, SRC-012, SRC-013 & SRC-019."""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.connectors.base import GatedConnector
from app.core.enums import (
    AdmiraltyCredibility,
    AdmiraltyReliability,
    ConfidenceLabel,
    InformationClass,
    RunStatus,
    ScopeLevel,
)
from app.engines.admiralty import calculate_confidence
from app.engines.arabic_norm import normalize_arabic, normalize_english
from app.engines.change_detection import canonical_payload_hash, detect_field_changes
from app.models.governance import DetectedChange, EvidenceRecord, HistoricalSnapshot
from app.models.platforms import CorporateDisclosure

_BH_LAT_MIN, _BH_LAT_MAX = 25.5, 26.4
_BH_LON_MIN, _BH_LON_MAX = 50.3, 50.9


def _in_bahrain_bbox(lat: float | None, lon: float | None) -> bool:
    if lat is None or lon is None:
        return True
    return _BH_LAT_MIN <= float(lat) <= _BH_LAT_MAX and _BH_LON_MIN <= float(lon) <= _BH_LON_MAX


def _ingest_snapshot_records(
    db: Session,
    *,
    source_id: str,
    entity_type: str,
    records: list[dict[str, Any]],
    source_url: str,
    collection_method: str,
    reliability: str,
    credibility: int,
    info_class: str,
) -> dict[str, Any]:
    """Shared idempotent snapshot-hash & field-diff ingestion helper across Tier-2 connectors."""
    if not records:
        return {
            "run_status": RunStatus.SUCCEEDED_NO_CHANGE.value,
            "records_ingested": 0,
            "changes_detected": 0,
        }

    now = datetime.now(timezone.utc)
    ev_id = f"EVID-{source_id}-{uuid4().hex[:12]}"
    syn_ids = [r.get("syndication_group_id") for r in records if r.get("syndication_group_id")]
    syn_group = syn_ids[0] if syn_ids else None

    conf = calculate_confidence(
        InformationClass(info_class),
        [{"reliability": reliability, "credibility": credibility, "syndication_group_id": syn_group}],
    )
    ev = EvidenceRecord(
        evidence_id=ev_id,
        source_id=source_id,
        country_code="BH",
        source_url_or_ref=source_url,
        original_observation=f"Ingested {len(records)} structured record(s) from approved source {source_id}.",
        captured_at=now,
        collection_method=collection_method,
        extracted_content_json={"count": len(records), "source_id": source_id},
        reliability=reliability,
        credibility=credibility,
        admiralty_code=f"{reliability}{credibility}",
        confidence=conf.value,
        information_class=info_class,
        verification_status="Verified" if info_class == InformationClass.VERIFIED.value else "Observed",
        syndication_group_id=syn_group,
    )
    db.add(ev)
    db.flush()

    ingested = 0
    changes_count = 0
    for rec in records:
        entity_key = str(rec["entity_key"])
        payload = {k: v for k, v in rec.items() if k != "entity_key"}
        content_hash = canonical_payload_hash(payload)

        prev = db.execute(
            select(HistoricalSnapshot)
            .where(HistoricalSnapshot.source_id == source_id, HistoricalSnapshot.entity_key == entity_key)
            .order_by(desc(HistoricalSnapshot.captured_at))
            .limit(1)
        ).scalar_one_or_none()

        db.add(HistoricalSnapshot(
            source_id=source_id,
            entity_type=entity_type,
            entity_key=entity_key,
            content_sha256=content_hash,
            payload_json=payload,
            evidence_id=ev_id,
            captured_at=now,
        ))
        ingested += 1

        if prev and prev.content_sha256 != content_hash:
            diff_res = detect_field_changes(
                prev.payload_json,
                payload,
                run_status=RunStatus.SUCCEEDED_WITH_CHANGES.value,
                tracked_fields=list(payload.keys())[:8],
            )
            for d in diff_res["changes"]:
                db.add(DetectedChange(
                    entity_type=entity_type,
                    entity_id=entity_key,
                    change_category=d["change_category"],
                    field_name=d["field_name"],
                    previous_value=d["previous_value"],
                    new_value=d["new_value"],
                    source_id=source_id,
                    evidence_id=ev_id,
                    confidence=conf.value,
                    detected_at=now,
                ))
                changes_count += 1

    return {
        "run_status": (
            RunStatus.SUCCEEDED_WITH_CHANGES.value if (changes_count > 0 or ingested > 0) else RunStatus.SUCCEEDED_NO_CHANGE.value
        ),
        "records_ingested": ingested,
        "changes_detected": changes_count,
    }


def _fetch_optional_json(url: str | None, timeout_seconds: float = 10.0) -> list[dict[str, Any]] | None:
    if not url:
        return None
    with httpx.Client(timeout=timeout_seconds) as client:
        resp = client.get(url)
        if resp.status_code in (401, 403, 429):
            raise PermissionError(f"HTTP {resp.status_code} accessing {url}")
        resp.raise_for_status()
        data = resp.json()
        return data.get("results", data) if isinstance(data, dict) else list(data)


class FoursquarePlacesConnector(GatedConnector):
    """SRC-009: Foursquare Open Source Places (Apache 2.0) Bahrain POI validator & snapshot connector."""

    source_id = "SRC-009"
    job_name = "tier2_foursquare_os_places"

    def execute(
        self,
        db: Session,
        records: list[dict[str, Any]] | None = None,
        endpoint_url: str | None = None,
    ) -> dict[str, Any]:
        raw = records if records is not None else (_fetch_optional_json(endpoint_url) or [])
        cleaned = []
        for idx, r in enumerate(raw):
            if not _in_bahrain_bbox(r.get("latitude"), r.get("longitude")):
                continue
            cleaned.append({
                "entity_key": r.get("fsq_place_id", f"FSQ-BH-{idx}"),
                "name_en": normalize_english(r.get("name", ""), strip_stopwords=False),
                "name_ar": normalize_arabic(r.get("name_ar", ""), strip_stopwords=False),
                "category": r.get("category", "Restaurant"),
                "latitude": r.get("latitude"),
                "longitude": r.get("longitude"),
            })
        return _ingest_snapshot_records(
            db,
            source_id=self.source_id,
            entity_type="RestaurantPOI",
            records=cleaned,
            source_url=endpoint_url or "https://opensource.foursquare.com/os-places/",
            collection_method="APACHE_2_OPEN_PLACES",
            reliability=AdmiraltyReliability.B.value,
            credibility=AdmiraltyCredibility.TWO.value,
            info_class=InformationClass.OBSERVED.value,
        )


class OverturePlacesConnector(GatedConnector):
    """SRC-010: Overture Maps Foundation Places (CDLA-Permissive-2.0) cloud-kitchen & POI snapshot connector."""

    source_id = "SRC-010"
    job_name = "tier2_overture_places"

    def execute(
        self,
        db: Session,
        records: list[dict[str, Any]] | None = None,
        endpoint_url: str | None = None,
    ) -> dict[str, Any]:
        raw = records if records is not None else (_fetch_optional_json(endpoint_url) or [])
        cleaned = []
        for idx, r in enumerate(raw):
            if not _in_bahrain_bbox(r.get("latitude"), r.get("longitude")):
                continue
            cleaned.append({
                "entity_key": r.get("id", f"OVT-BH-{idx}"),
                "name_en": normalize_english(r.get("name", ""), strip_stopwords=False),
                "category": r.get("category", "Cloud Kitchen"),
                "latitude": r.get("latitude"),
                "longitude": r.get("longitude"),
                "brand_confidence": r.get("confidence", 0.8),
            })
        return _ingest_snapshot_records(
            db,
            source_id=self.source_id,
            entity_type="RestaurantPOI",
            records=cleaned,
            source_url=endpoint_url or "https://overturemaps.org",
            collection_method="CDLA_PERMISSIVE_2_PLACES",
            reliability=AdmiraltyReliability.B.value,
            credibility=AdmiraltyCredibility.TWO.value,
            info_class=InformationClass.OBSERVED.value,
        )


class CorporateDisclosureFeedConnector(GatedConnector):
    """SRC-012: Public Securities Exchange Corporate Disclosures enforcing strictly tagged geographic scope."""

    source_id = "SRC-012"
    job_name = "tier2_exchange_filings"

    def execute(
        self,
        db: Session,
        filings: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        items = filings or [
            {
                "entity_key": d.disclosure_id,
                "platform_id": d.platform_id,
                "exchange": d.exchange,
                "period_label": d.period_label,
                "scope_level": d.scope_level,
                "bahrain_broken_out": d.bahrain_broken_out,
                "metric_name": d.metric_name,
                "metric_value": d.metric_value,
            }
            for d in db.execute(select(CorporateDisclosure)).scalars().all()
        ]
        for row in items:
            if row.get("scope_level") not in {s.value for s in ScopeLevel}:
                raise ValueError(f"Invalid CorporateDisclosure scope_level: {row.get('scope_level')}")
        return _ingest_snapshot_records(
            db,
            source_id=self.source_id,
            entity_type="CorporateDisclosure",
            records=items,
            source_url="https://filings.demo.example/disclosures",
            collection_method="EXCHANGE_DISCLOSURE_SYNC",
            reliability=AdmiraltyReliability.A.value,
            credibility=AdmiraltyCredibility.ONE.value,
            info_class=InformationClass.VERIFIED.value,
        )


class OfficialAnnouncementsConnector(GatedConnector):
    """SRC-013: Official Press, Partner Bank & Program Announcements with syndication grouping."""

    source_id = "SRC-013"
    job_name = "tier2_official_announcements"

    def execute(
        self,
        db: Session,
        announcements: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        items = announcements or []
        return _ingest_snapshot_records(
            db,
            source_id=self.source_id,
            entity_type="OfficialAnnouncement",
            records=items,
            source_url="https://crescent-bank.demo.example/offers/pearldrop-visa",
            collection_method="FACTUAL_PRESS_MONITOR",
            reliability=AdmiraltyReliability.A.value,
            credibility=AdmiraltyCredibility.ONE.value,
            info_class=InformationClass.VERIFIED.value,
        )


class OfficialGazetteConnector(GatedConnector):
    """SRC-019: Official Gazettes & Legislation Notices (Demo)."""

    source_id = "SRC-019"
    job_name = "tier2_official_gazettes"

    def execute(
        self,
        db: Session,
        notices: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        items = notices or []
        return _ingest_snapshot_records(
            db,
            source_id=self.source_id,
            entity_type="RegulatoryEvent",
            records=items,
            source_url="https://gazette.demo.example/notices",
            collection_method="OFFICIAL_GAZETTE_MONITOR",
            reliability=AdmiraltyReliability.A.value,
            credibility=AdmiraltyCredibility.ONE.value,
            info_class=InformationClass.VERIFIED.value,
        )


def sync_all_approved_tier2_feeds(db: Session) -> list[dict[str, Any]]:
    """Run all APPROVED_FOR_PROD Tier-2 feeds cleanly without touching restricted/unapproved sources."""
    runs = [
        CorporateDisclosureFeedConnector().run(db),
        OfficialAnnouncementsConnector().run(db, announcements=[]),
        OfficialGazetteConnector().run(db, notices=[]),
    ]
    return [
        {
            "run_id": r.run_id,
            "source_id": r.source_id,
            "run_status": r.run_status,
            "records_ingested": r.records_ingested,
            "changes_detected": r.changes_detected,
        }
        for r in runs
    ]
