"""SAR & robots.txt-Compliant Tier 2 Public Restaurant Website Connector (SRC-014)."""

from datetime import datetime, timezone
import re
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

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
from app.engines.change_detection import detect_field_changes
from app.models.governance import DetectedChange, EvidenceRecord, HistoricalSnapshot

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def is_url_allowed_by_robots(robots_txt_body: str, target_url: str, user_agent: str = "MarketEyeBot") -> bool:
    """Evaluate robots.txt permission cleanly without attempting bypass."""
    rp = RobotFileParser()
    rp.parse(robots_txt_body.splitlines())
    return rp.can_fetch(user_agent, target_url)


class PublicWebsiteConnector(GatedConnector):
    """Monitors permitted official restaurant websites respecting robots.txt and ToS."""

    source_id = "SRC-014"
    job_name = "tier2_public_restaurant_websites"

    def execute(
        self,
        db: Session,
        target_url: str,
        entity_key: str,
        timeout_seconds: float = 12.0,
    ) -> dict[str, Any]:
        """Verify robots.txt, fetch public page if permitted, and store diff snapshot."""
        parsed = urlparse(target_url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"

        try:
            with httpx.Client(timeout=timeout_seconds, headers={"User-Agent": "MarketEyeBot/0.2"}) as client:
                r_resp = client.get(robots_url)
                if r_resp.status_code == 200 and not is_url_allowed_by_robots(r_resp.text, target_url):
                    return {
                        "run_status": RunStatus.ACCESS_DENIED.value,
                        "error_class": "RobotsTxtDisallowed",
                        "error_message": f"robots.txt disallows crawling {target_url}",
                    }
                page_resp = client.get(target_url)
                if page_resp.status_code in (401, 403, 429):
                    return {
                        "run_status": RunStatus.ACCESS_DENIED.value,
                        "error_class": f"HTTP_{page_resp.status_code}",
                        "error_message": f"Access denied ({page_resp.status_code}) on {target_url}",
                    }
                page_resp.raise_for_status()
                html_text = page_resp.text
        except httpx.HTTPError as exc:
            return {
                "run_status": RunStatus.SOURCE_UNAVAILABLE.value,
                "error_class": type(exc).__name__,
                "error_message": str(exc),
            }

        plain = _WS_RE.sub(" ", _HTML_TAG_RE.sub(" ", html_text)).strip()
        payload = {"url": target_url, "text_excerpt": plain[:1000]}
        now = datetime.now(timezone.utc)
        ev_id = f"EVID-WEB-{now.strftime('%Y%m%d%H%M%S%f')[:18]}"
        db.add(EvidenceRecord(
            evidence_id=ev_id,
            source_id=self.source_id,
            country_code="BH",
            source_url_or_ref=target_url,
            original_observation=f"Observed permitted public brand page {target_url}",
            captured_at=now,
            collection_method="ROBOTS_COMPLIANT_HTTP_GET",
            extracted_content_json=payload,
            reliability=AdmiraltyReliability.B.value,
            credibility=AdmiraltyCredibility.TWO.value,
            admiralty_code="B2",
            confidence=ConfidenceLabel.MEDIUM.value,
            information_class=InformationClass.OBSERVED.value,
            verification_status="Observed",
        ))
        db.flush()

        prev = db.execute(
            select(HistoricalSnapshot)
            .where(HistoricalSnapshot.entity_key == entity_key)
            .order_by(HistoricalSnapshot.captured_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        diff = detect_field_changes(
            prev.payload_json if prev else None,
            payload,
            RunStatus.SUCCEEDED_WITH_CHANGES.value,
            tracked_fields=["text_excerpt"],
        )
        changes = 0
        if diff["changes"]:
            db.add(HistoricalSnapshot(
                source_id=self.source_id,
                entity_type="RestaurantWebsite",
                entity_key=entity_key,
                content_sha256=diff["new_hash"],
                payload_json=payload,
                evidence_id=ev_id,
                captured_at=now,
            ))
            for ch in diff["changes"]:
                db.add(DetectedChange(
                    entity_type="RestaurantWebsite",
                    entity_id=entity_key,
                    change_category=ch["change_category"],
                    field_name=ch["field_name"],
                    previous_value=ch["previous_value"],
                    new_value=ch["new_value"],
                    source_id=self.source_id,
                    evidence_id=ev_id,
                    confidence=ConfidenceLabel.MEDIUM.value,
                ))
                changes += 1

        return {
            "run_status": RunStatus.SUCCEEDED_WITH_CHANGES.value if changes else RunStatus.SUCCEEDED_NO_CHANGE.value,
            "records_ingested": 1,
            "changes_detected": changes,
        }
