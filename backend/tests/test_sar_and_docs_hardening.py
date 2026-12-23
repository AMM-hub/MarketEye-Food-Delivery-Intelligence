"""WP8 acceptance tests: SAR default hardening, zero-network candidate gating, README claims, LICENSE, NOTICE, and gates.svg."""

from pathlib import Path
import re
import socket

import httpx
import pytest
from sqlalchemy import select

from app.connectors.bahrain_open_data import BahrainOpenDataConnector
from app.connectors.base import GatedConnector
from app.connectors.tier2_approved_feeds import (
    CorporateDisclosureFeedConnector,
    FoursquarePlacesConnector,
    OfficialAnnouncementsConnector,
    OfficialGazetteConnector,
    OverturePlacesConnector,
)
from app.core.enums import RunStatus, SARStatus
from app.core.sar_gate import SourceNotApprovedError
from app.models.governance import SourceApprovalRecord

REPO_ROOT = Path(__file__).resolve().parents[2]
PRELIMINARY_CANDIDATE_SOURCES = (
    "SRC-007",
    "SRC-009",
    "SRC-010",
    "SRC-012",
    "SRC-013",
    "SRC-019",
    "SRC-022",
)


def test_default_seeded_sars_have_zero_approved_for_prod(db_sessions):
    mdb, _ = db_sessions
    approved = mdb.execute(
        select(SourceApprovalRecord).where(
            SourceApprovalRecord.status == SARStatus.APPROVED_FOR_PROD.value
        )
    ).scalars().all()
    assert approved == []

    candidates = mdb.execute(
        select(SourceApprovalRecord).where(
            SourceApprovalRecord.source_id.in_(PRELIMINARY_CANDIDATE_SOURCES)
        )
    ).scalars().all()
    assert len(candidates) == 7
    for sar in candidates:
        assert sar.status == SARStatus.PENDING_LEGAL_COUNSEL.value, (
            f"{sar.source_id} expected PENDING_LEGAL_COUNSEL, got {sar.status}"
        )


def test_candidate_connectors_blocked_with_zero_network_calls(db_sessions, monkeypatch):
    mdb, _ = db_sessions

    def _forbid_network(*args, **kwargs):
        raise AssertionError("Outbound network call attempted")

    monkeypatch.setattr(httpx.Client, "get", _forbid_network)
    monkeypatch.setattr(httpx.Client, "post", _forbid_network)
    monkeypatch.setattr(httpx, "get", _forbid_network)
    monkeypatch.setattr(httpx, "post", _forbid_network)
    monkeypatch.setattr(socket, "create_connection", _forbid_network)

    class _Src022ProbeConnector(GatedConnector):
        source_id = "SRC-022"
        job_name = "test_probe_src_022"

        def execute(self, db, **_kwargs):
            raise AssertionError("SRC-022 execute() must never run without SAR clearance")

    invocations = [
        ("SRC-007", lambda: BahrainOpenDataConnector().run(mdb, limit=5)),
        ("SRC-009", lambda: FoursquarePlacesConnector().run(mdb, records=[])),
        ("SRC-010", lambda: OverturePlacesConnector().run(mdb, records=[])),
        ("SRC-012", lambda: CorporateDisclosureFeedConnector().run(mdb)),
        ("SRC-013", lambda: OfficialAnnouncementsConnector().run(mdb, announcements=[])),
        ("SRC-019", lambda: OfficialGazetteConnector().run(mdb, notices=[])),
        ("SRC-022", lambda: _Src022ProbeConnector().run(mdb)),
    ]
    for source_id, call in invocations:
        with pytest.raises(SourceNotApprovedError) as exc_info:
            call()
        assert exc_info.value.source_id == source_id
        assert exc_info.value.current_status == SARStatus.PENDING_LEGAL_COUNSEL.value


def test_readme_hardening_claims_limitations_and_capability_table():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    low = readme.lower()

    assert "approved for production" not in low
    assert "7 approved" not in low
    assert "live api data" not in low
    assert "mfa_enabled=true" not in low

    # Preliminary technical review & none production-authorised pending counsel sign-off
    assert "preliminary technical review" in low
    assert "none is production-authorised pending counsel sign-off" in low or "none is production-authorized pending counsel sign-off" in low

    # Map tiles doc linked
    assert "docs/MAP_TILES.md" in readme

    # Known limitations section covering all required points
    lim_match = re.search(r"^##\s+Known limitations\b(.*?)(?=^##\s|\Z)", readme, re.MULTILINE | re.DOTALL | re.IGNORECASE)
    assert lim_match is not None, "README.md missing '## Known limitations' section"
    lim_section = lim_match.group(1).lower()
    assert "live platform collection" in lim_section
    assert "merchant" in lim_section and ("contribution" in lim_section or "contributions" in lim_section)
    assert "custodian" in lim_section and "design-only" in lim_section
    assert "synthetic" in lim_section and "market-accuracy" in lim_section
    assert "mfa" in lim_section and "not implemented" in lim_section
    assert "in-memory" in lim_section and "per-process" in lim_section

    # Capability status table with all 5 categories
    cap_match = re.search(r"^##\s+Capability status\b(.*?)(?=^##\s|\Z)", readme, re.MULTILINE | re.DOTALL | re.IGNORECASE)
    assert cap_match is not None, "README.md missing '## Capability status' section"
    cap_section = cap_match.group(1)
    for category in (
        "Implemented & tested",
        "Prototype",
        "Design only",
        "Synthetic demonstration",
        "Planned",
    ):
        assert category in cap_section, f"Missing capability category '{category}'"

    # Neutral legal wording + TODO(counsel), no counsel-certified / sovereignty conclusions
    assert "TODO(counsel)" in readme
    assert "pdpl law no. 30/2018 sovereignty" not in low
    assert "certified compliance" not in low or "not a certified compliance" in low


def test_license_retains_owner_and_portfolio_terms():
    lic = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "Copyright (c) 2026 AMM-hub." in lic
    assert "TODO(owner)" not in lic
    assert "MARKET EYE Project Author" not in lic
    assert "All rights reserved" in lic
    assert "portfolio / evaluation use" in lic


def test_notice_keeps_data_tiles_and_libraries_distinct_and_neutral_data_gov_bh():
    notice = (REPO_ROOT / "NOTICE.md").read_text(encoding="utf-8")
    low = notice.lower()

    assert "https://data.gov.bh" in notice
    assert "bahrain open data portal" in low
    assert "TODO(counsel)" in notice
    assert "attribution required" not in low

    # Distinct sections: third-party datasets, map tiles, software libraries, and fictional entities notice
    assert "Bahrain Open Data Portal" in notice
    assert "OpenStreetMap Standard Tile Layer" in notice
    assert "Third-Party Software Libraries" in notice
    assert "Fictional Showcase Entities Notice" in notice
    assert "backend/pyproject.toml" in notice
    assert "frontend/package.json" in notice


def test_gates_svg_does_not_claim_seven_approved_for_production():
    svg = (REPO_ROOT / "docs/assets/gates.svg").read_text(encoding="utf-8")
    low = svg.lower()
    assert "7 approved for production" not in low
    assert "approved for production" not in low
    assert "0 production-authorised" in low or "0 production-authorized" in low
