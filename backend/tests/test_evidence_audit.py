"""WP9 acceptance tests: Evidence audit manifest, atomic claims, downgrades, Kuwait dates, and regression labels."""

from datetime import date
import json
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import select

from app.core.enums import InformationClass
from app.models.governance import EvidenceRecord, IntelligenceSignal
from app.models.platforms import CorporateDisclosure, MerchantProgram, Platform, RegulatoryEvent, SubscriptionPlan

REPO_ROOT = Path(__file__).resolve().parents[2]
AUDIT_JSON_PATH = REPO_ROOT / "docs" / "evidence_audit.json"
AUDIT_MD_PATH = REPO_ROOT / "docs" / "EVIDENCE_AUDIT.md"
BACKEND_APP_DIR = REPO_ROOT / "backend" / "app"


def _is_bare_homepage(url: str | None) -> bool:
    if not url or not str(url).strip():
        return True
    parsed = urlparse(str(url).strip())
    return parsed.path.strip("/") == "" and not parsed.query and not parsed.fragment


def test_every_seeded_evidence_record_has_audit_entry_and_md_ref(db_sessions):
    mdb, _ = db_sessions
    assert AUDIT_JSON_PATH.exists(), f"Missing {AUDIT_JSON_PATH}"
    assert AUDIT_MD_PATH.exists(), f"Missing {AUDIT_MD_PATH}"

    manifest = json.loads(AUDIT_JSON_PATH.read_text(encoding="utf-8"))
    entries = manifest.get("records", manifest) if isinstance(manifest, dict) else manifest
    assert isinstance(entries, list), "docs/evidence_audit.json must contain a list of audit entries"

    audit_by_id = {row["evidence_id"]: row for row in entries}
    md_text = AUDIT_MD_PATH.read_text(encoding="utf-8")

    seeded = mdb.execute(select(EvidenceRecord)).scalars().all()
    assert len(seeded) >= 16

    required_keys = {
        "evidence_id",
        "claim_text",
        "url",
        "source_title_publisher",
        "publication_date",
        "event_or_effective_date",
        "supporting_passage_or_location",
        "confirmed",
        "date_checked",
        "reviewer",
        "assigned_status",
    }

    for ev in seeded:
        assert ev.evidence_id in audit_by_id, f"Seeded {ev.evidence_id} missing from docs/evidence_audit.json"
        assert ev.evidence_id in md_text, f"Seeded {ev.evidence_id} missing from docs/EVIDENCE_AUDIT.md"

        entry = audit_by_id[ev.evidence_id]
        missing_keys = required_keys - set(entry.keys())
        assert not missing_keys, f"{ev.evidence_id} audit entry missing keys: {missing_keys}"

        is_verified = (
            ev.information_class == InformationClass.VERIFIED.value
            or ev.verification_status == "Verified"
        )
        if is_verified:
            assert entry["confirmed"] == "yes", f"{ev.evidence_id} is Verified but confirmed={entry['confirmed']!r}"
            assert entry["assigned_status"] == "Verified"
            for field in (
                "url",
                "source_title_publisher",
                "publication_date",
                "supporting_passage_or_location",
                "date_checked",
                "reviewer",
            ):
                assert str(entry[field]).strip(), f"{ev.evidence_id} Verified entry missing non-empty {field}"
            assert date.fromisoformat(entry["date_checked"]) >= date(2026, 12, 19)
            assert not _is_bare_homepage(entry["url"]), (
                f"{ev.evidence_id} is Verified but cites bare homepage URL {entry['url']!r}"
            )
            assert not _is_bare_homepage(ev.source_url_or_ref), (
                f"{ev.evidence_id} DB source_url_or_ref is bare homepage {ev.source_url_or_ref!r}"
            )
        else:
            assert entry["confirmed"] != "yes" or entry["assigned_status"] != "Verified"


def test_no_unconfirmed_evidence_marked_verified(db_sessions):
    mdb, _ = db_sessions
    manifest = json.loads(AUDIT_JSON_PATH.read_text(encoding="utf-8"))
    entries = manifest.get("records", manifest) if isinstance(manifest, dict) else manifest
    audit_by_id = {row["evidence_id"]: row for row in entries}

    for ev in mdb.execute(select(EvidenceRecord)).scalars().all():
        entry = audit_by_id.get(ev.evidence_id)
        assert entry is not None, f"Missing audit entry for {ev.evidence_id}"
        if entry["confirmed"] != "yes":
            assert ev.information_class != InformationClass.VERIFIED.value, (
                f"{ev.evidence_id} has confirmed={entry['confirmed']!r} but information_class='Verified'"
            )
            assert ev.verification_status != "Verified", (
                f"{ev.evidence_id} has confirmed={entry['confirmed']!r} but verification_status='Verified'"
            )


def test_no_never_operated_in_bahrain_phrase_in_backend_app():
    for py_file in BACKEND_APP_DIR.rglob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        assert "has never operated in bahrain" not in text.lower(), (
            f"Forbidden unverified negative claim found in {py_file}"
        )


def test_downgraded_oasisedge_bayexpress_and_bahrain_cap_records(db_sessions):
    mdb, _ = db_sessions

    oas_ev = mdb.get(EvidenceRecord, "EVID-OBS-OAS-BH-SCOPE")
    assert oas_ev is not None, "Missing EVID-OBS-OAS-BH-SCOPE"
    assert oas_ev.information_class == InformationClass.OBSERVED.value
    assert oas_ev.verification_status == "Observed"
    assert "No Bahrain operations were found in the synthetic demo sources checked as of 2026-12-19" in oas_ev.original_observation
    obs_low = oas_ev.original_observation.lower()
    assert "oasisedge.demo.example" in obs_low and "globalfetch" in obs_low

    oas_plat = mdb.get(Platform, "PLAT-BH-OASISEDGE")
    assert oas_plat is not None
    assert oas_plat.verification_status == "Observed"

    oas_sig = mdb.execute(
        select(IntelligenceSignal).where(IntelligenceSignal.signal_id == "SIG-OASISEDGE-EXCL")
    ).scalar_one_or_none()
    assert oas_sig is not None
    assert oas_sig.information_class == InformationClass.OBSERVED.value
    assert "EVID-OBS-OAS-BH-SCOPE" in oas_sig.evidence_ids_json
    assert "EVID-VER-OAS-REG-EXIT" in oas_sig.evidence_ids_json

    bay_ev = mdb.get(EvidenceRecord, "EVID-OBS-BAY-HOME")
    assert bay_ev is not None, "Missing EVID-OBS-BAY-HOME"
    assert bay_ev.information_class == InformationClass.OBSERVED.value
    assert bay_ev.verification_status == "Observed"
    assert "wll" not in bay_ev.original_observation.lower()

    bay_plat = mdb.get(Platform, "PLAT-BH-BAYEXPRESS")
    assert bay_plat is not None
    assert bay_plat.verification_status == "Observed"
    assert "wll" not in bay_plat.parent_company.lower()

    from app.engines.ownership_graph import build_knowledge_graph

    graph = build_knowledge_graph(mdb)
    bay_group_nodes = [n for n in graph["nodes"] if n["id"] == "GRP-BAYEXPRESS"]
    assert bay_group_nodes and "wll" not in bay_group_nodes[0]["name"].lower()
    bay_operates = [lk for lk in graph["links"] if lk["target"] == "PLAT-BH-BAYEXPRESS" and lk["label"] == "OPERATES"]
    assert bay_operates and bay_operates[0]["verification_status"] != "Verified"

    bh_cap_ev = mdb.get(EvidenceRecord, "EVID-UNV-REG-BH-CAP")
    assert bh_cap_ev is not None, "Missing EVID-UNV-REG-BH-CAP"
    assert bh_cap_ev.information_class != InformationClass.VERIFIED.value
    assert bh_cap_ev.verification_status == "Unverified"
    assert "TODO(counsel)" in bh_cap_ev.original_observation


def test_swiftbite_and_pearldrop_unconfirmed_ratios_downgraded_or_removed(db_sessions):
    mdb, _ = db_sessions

    for eid in ("EVID-VER-SWB-Q2-2026", "EVID-VER-SWB-Q3-2026", "EVID-OBS-SWB-PLUS-AD"):
        assert mdb.get(EvidenceRecord, eid) is not None, f"Missing {eid}"
    swb_obs = mdb.get(EvidenceRecord, "EVID-OBS-SWB-PLUS-AD")
    assert swb_obs.information_class == InformationClass.OBSERVED.value
    assert swb_obs.verification_status == "Observed"

    discs = mdb.execute(select(CorporateDisclosure)).scalars().all()
    assert len(discs) >= 5
    for d in discs:
        joined = f"{d.metric_name} {d.metric_value} {d.scope_caveat}"
        assert "USD 2.5" not in joined
        assert "51%" not in joined
        assert "3.4%" not in joined
        assert ">40%" not in joined
        assert ">3%" not in joined

    sub = mdb.get(SubscriptionPlan, "SUB-SWIFTBITE-PLUS")
    assert sub is not None
    assert sub.information_class == InformationClass.OBSERVED.value
    assert "51%" not in sub.benefits_summary

    sme_prog = mdb.get(MerchantProgram, "PRG-PEARLDROP-SME-APR26")
    assert sme_prog is not None
    assert sme_prog.information_class == InformationClass.OBSERVED.value
    assert sme_prog.evidence_id == "EVID-OBS-PRD-SME"
    assert "50%" not in sme_prog.terms_summary
    assert "8,500" not in sme_prog.terms_summary


def test_demo_decision_109_2026_dates_and_atomic_evidence(db_sessions):
    mdb, _ = db_sessions

    demo_reg = mdb.get(RegulatoryEvent, "REG-DEMO-CAP-2026")
    assert demo_reg is not None
    assert demo_reg.published_date != date(2026, 6, 1)
    assert demo_reg.published_date == date(2026, 7, 13)
    assert demo_reg.evidence_id == "EVID-VER-REG-DEMO-109"

    ev_109 = mdb.get(EvidenceRecord, "EVID-VER-REG-DEMO-109")
    ev_art15 = mdb.get(EvidenceRecord, "EVID-VER-REG-DEMO-ART15")
    ev_appeal = mdb.get(EvidenceRecord, "EVID-VER-REG-DEMO-APPEAL")
    assert ev_109 is not None and ev_art15 is not None and ev_appeal is not None

    assert "2026-07-08" in ev_109.original_observation
    assert "2026-07-13" in ev_109.original_observation
    assert "2026-09-01" in ev_109.original_observation
    assert "17%" in ev_109.original_observation
    assert "TODO(counsel)" in ev_109.original_observation

    assert "2026-09-27" in ev_art15.original_observation
    assert "Article 15" in ev_art15.original_observation
    assert "TODO(counsel)" in ev_art15.original_observation

    assert "2026-11-13" in ev_appeal.original_observation
    assert "appeal" in ev_appeal.original_observation.lower()
    assert "no appeal" not in ev_appeal.original_observation.lower()
    assert "TODO(counsel)" in ev_appeal.original_observation


def test_benchmark_labels_state_regression_scores_on_author_generated_data():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8").lower()
    gen_charts = (REPO_ROOT / "docs" / "assets" / "generate_charts.py").read_text(encoding="utf-8").lower()
    gold_svg = (REPO_ROOT / "docs" / "assets" / "gold.svg").read_text(encoding="utf-8").lower()

    for name, content in [
        ("README.md", readme),
        ("docs/assets/generate_charts.py", gen_charts),
        ("docs/assets/gold.svg", gold_svg),
    ]:
        has_label = (
            "regression scores on author-generated data" in content
            or "author-generated regression" in content
        )
        assert has_label, f"{name} must explicitly label benchmark scores as regression scores on author-generated data"
