"""M13 Ownership & Relationship Knowledge Graph Engine (PostgreSQL/SQL first)."""

import re
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.core.enums import InformationClass, OwnershipStatus
from app.models.governance import EvidenceRecord
from app.models.platforms import Platform
from app.models.restaurants import (
    Company,
    OwnershipRelationship,
    Restaurant,
    RestaurantBranch,
    RestaurantBrand,
    RestaurantGroup,
)

_PLACEHOLDER_CR_TOKENS = ("PENDING", "PLACEHOLDER", "TBD")
_VERIFIED_WORD_RE = re.compile(r"\bverified\b", re.IGNORECASE)


def is_placeholder_cr(cr_no: str | None) -> bool:
    """Return True when a Commercial Registry (CR) number is missing or contains placeholder tokens."""
    if cr_no is None or not str(cr_no).strip():
        return True
    upper = str(cr_no).strip().upper()
    return any(tok in upper for tok in _PLACEHOLDER_CR_TOKENS)


def is_bare_homepage_url(url: str | None) -> bool:
    """Return True when URL has no path beyond '/' and no query or fragment."""
    if not url or not str(url).strip():
        return True
    parsed = urlparse(str(url).strip())
    return parsed.path.strip("/") == "" and not parsed.query and not parsed.fragment


def is_company_cr_verified(company: Company | None) -> bool:
    """Return True only when a Company has a non-placeholder CR and verified cr_status."""
    if company is None or is_placeholder_cr(company.sijilat_cr_no):
        return False
    return bool(_VERIFIED_WORD_RE.search(company.cr_status or ""))


def validate_ownership_edge(
    verification_status: str,
    evidence_reliability: str,
    *,
    evidence: EvidenceRecord | None = None,
) -> None:
    """Enforce Directive v2 hard rule: Verified ownership requires authoritative (A) non-homepage CR/filing evidence."""
    if verification_status != OwnershipStatus.VERIFIED.value:
        return
    if (evidence_reliability or "").strip().upper() != "A":
        raise ValueError(
            f"Verified ownership edge rejected: requires authoritative ('A') CR/filing evidence, got '{evidence_reliability}'."
        )
    if evidence is None:
        return
    if evidence.verification_status != "Verified":
        raise ValueError(
            f"Verified ownership edge rejected: evidence verification_status must be 'Verified', got '{evidence.verification_status}'."
        )
    if evidence.information_class != InformationClass.VERIFIED.value:
        raise ValueError(
            f"Verified ownership edge rejected: evidence information_class must be 'Verified', got '{evidence.information_class}'."
        )
    if is_bare_homepage_url(evidence.source_url_or_ref):
        raise ValueError(
            f"Verified ownership edge rejected: bare homepage URL '{evidence.source_url_or_ref}' cannot support a Verified edge."
        )
    payload = evidence.extracted_content_json
    if not isinstance(payload, dict) or payload.get("supports_ownership_edge") is not True:
        raise ValueError(
            "Verified ownership edge rejected: evidence extracted_content_json must set supports_ownership_edge=True."
        )


def _resolve_evidence(db: Session, evidence_id: str | None) -> EvidenceRecord | None:
    """Look up EvidenceRecord in DB or pending session inserts (supports autoflush=False)."""
    if not evidence_id:
        return None
    ev = db.get(EvidenceRecord, evidence_id)
    if ev is not None:
        return ev
    for obj in db.new:
        if isinstance(obj, EvidenceRecord) and obj.evidence_id == evidence_id:
            return obj
    return None


def upsert_ownership_relationship(
    db: Session,
    *,
    rel_id: str,
    parent_type: str,
    parent_id: str,
    child_type: str,
    child_id: str,
    relationship_type: str,
    verification_status: str,
    confidence_score: float,
    evidence_id: str,
) -> OwnershipRelationship:
    """Insert or update an OwnershipRelationship after validating its EvidenceRecord."""
    ev = _resolve_evidence(db, evidence_id)
    if ev is None:
        raise ValueError(
            f"Verified ownership edge rejected: EvidenceRecord '{evidence_id}' not found for '{rel_id}'."
        )
    validate_ownership_edge(verification_status, ev.reliability, evidence=ev)

    row = db.execute(
        select(OwnershipRelationship).where(OwnershipRelationship.rel_id == rel_id)
    ).scalar_one_or_none()
    if row is None:
        row = OwnershipRelationship(
            rel_id=rel_id,
            parent_type=parent_type,
            parent_id=parent_id,
            child_type=child_type,
            child_id=child_id,
            relationship_type=relationship_type,
            verification_status=verification_status,
            confidence_score=confidence_score,
            evidence_id=evidence_id,
        )
        db.add(row)
    else:
        row.parent_type = parent_type
        row.parent_id = parent_id
        row.child_type = child_type
        row.child_id = child_id
        row.relationship_type = relationship_type
        row.verification_status = verification_status
        row.confidence_score = confidence_score
        row.evidence_id = evidence_id
    db.flush()
    return row


def _validate_company_before_persist(_mapper: Any, _connection: Any, target: Company) -> None:
    """Block placeholder/missing CR companies from carrying any verified cr_status."""
    status = target.cr_status or ""
    if is_placeholder_cr(target.sijilat_cr_no) and (
        _VERIFIED_WORD_RE.search(status) or "Verified" in status
    ):
        raise ValueError(
            f"Company '{target.company_id}' rejected: placeholder CR '{target.sijilat_cr_no}' cannot have cr_status '{target.cr_status}'."
        )


def _validate_ownership_rel_before_persist(
    _mapper: Any, _connection: Any, target: OwnershipRelationship
) -> None:
    """Block direct ORM writes of Verified OwnershipRelationship without qualifying A-grade evidence."""
    if target.verification_status != OwnershipStatus.VERIFIED.value:
        return
    sess = Session.object_session(target)
    if sess is None:
        raise ValueError(
            f"Verified ownership edge rejected: no active SQLAlchemy Session for '{target.rel_id}'."
        )
    ev = _resolve_evidence(sess, target.evidence_id)
    if ev is None:
        raise ValueError(
            f"Verified ownership edge rejected: EvidenceRecord '{target.evidence_id}' not found for '{target.rel_id}'."
        )
    validate_ownership_edge(target.verification_status, ev.reliability, evidence=ev)


for _ev_name in ("before_insert", "before_update"):
    if not event.contains(Company, _ev_name, _validate_company_before_persist):
        event.listen(Company, _ev_name, _validate_company_before_persist)
    if not event.contains(OwnershipRelationship, _ev_name, _validate_ownership_rel_before_persist):
        event.listen(OwnershipRelationship, _ev_name, _validate_ownership_rel_before_persist)


def build_knowledge_graph(db: Session) -> dict[str, Any]:
    """Assemble typed entities & verified/inferred edges for ECharts force graph & group rankings."""
    groups = db.execute(select(RestaurantGroup)).scalars().all()
    companies = db.execute(select(Company)).scalars().all()
    brands = db.execute(select(RestaurantBrand)).scalars().all()
    restaurants = db.execute(select(Restaurant)).scalars().all()
    branches = db.execute(select(RestaurantBranch)).scalars().all()
    rels = db.execute(select(OwnershipRelationship)).scalars().all()
    platforms = db.execute(select(Platform)).scalars().all()
    evidences = {e.evidence_id: e for e in db.execute(select(EvidenceRecord)).scalars().all()}

    nodes: list[dict[str, Any]] = []
    links: list[dict[str, Any]] = []
    seen_nodes: set[str] = set()

    def _add_node(nid: str, label: str, category: str, val: int = 18, meta: dict | None = None) -> None:
        if nid in seen_nodes:
            return
        seen_nodes.add(nid)
        nodes.append({
            "id": nid,
            "name": label,
            "category": category,
            "symbolSize": val,
            "meta": meta or {},
        })

    # Platform Corporate Group hierarchy (prevents double counting DuneDash + CoralRunner)
    plat_groups: dict[str, str] = {
        "GRP-DUNEGROUP": "DuneDash Group Co. (RDX Demo)",
        "GRP-SWIFTHOLDINGS": "SwiftBite Holdings plc (GDX Demo)",
        "GRP-PEARLTECH": "PearlTech Commerce (Demo)",
        "GRP-BAYEXPRESS": "BayExpress (legal entity unconfirmed)",
        "GRP-GLOBALFETCH": "GlobalFetch Corp. (Demo)",
    }
    for pg_id, pg_label in plat_groups.items():
        _add_node(pg_id, pg_label, "PlatformGroup", 26)

    for p in platforms:
        _add_node(p.platform_id, p.name, "Platform", 20, {"status": p.status})
        if p.parent_group_id in seen_nodes:
            links.append({
                "source": p.parent_group_id,
                "target": p.platform_id,
                "label": "OPERATES",
                "verification_status": (
                    OwnershipStatus.PROBABLE.value
                    if p.verification_status in ("Verified", "Verified Announced")
                    else OwnershipStatus.UNVERIFIED.value
                ),
                "evidence_id": None,
            })

    # Bahrain Restaurant Groups -> Companies -> Brands
    for g in groups:
        _add_node(g.group_id, g.name_en, "RestaurantGroup", 28, {"name_ar": g.name_ar})

    company_by_id = {c.company_id: c for c in companies}
    for c in companies:
        _add_node(c.company_id, c.legal_name_en, "Company", 20, {"cr_no": c.sijilat_cr_no})
        if c.group_id and c.group_id in seen_nodes:
            links.append({
                "source": c.group_id,
                "target": c.company_id,
                "label": "SUBSIDIARY_OF",
                "verification_status": (
                    OwnershipStatus.VERIFIED.value
                    if is_company_cr_verified(c)
                    else OwnershipStatus.UNVERIFIED.value
                ),
                "evidence_id": None,
            })

    brand_by_id = {b.brand_id: b for b in brands}
    for b in brands:
        # Include seeded/corporate brands and top catalog brands without overwhelming graph canvas
        if b.company_id:
            _add_node(b.brand_id, b.name_en, "Brand", 16, {"name_ar": b.name_ar, "category": b.primary_category})
            comp = company_by_id.get(b.company_id)
            links.append({
                "source": b.company_id,
                "target": b.brand_id,
                "label": "HAS_BRAND",
                "verification_status": (
                    OwnershipStatus.VERIFIED.value
                    if is_company_cr_verified(comp)
                    else OwnershipStatus.UNVERIFIED.value
                ),
                "evidence_id": None,
            })

    verified_edges = 0
    inferred_edges = 0
    for rel in rels:
        ev = evidences.get(rel.evidence_id)
        if rel.verification_status == OwnershipStatus.VERIFIED.value:
            if ev is None:
                raise ValueError(
                    f"Verified ownership edge rejected: missing EvidenceRecord '{rel.evidence_id}' for '{rel.rel_id}'."
                )
            validate_ownership_edge(rel.verification_status, ev.reliability, evidence=ev)
            verified_edges += 1
        else:
            inferred_edges += 1

        if rel.parent_id not in seen_nodes and rel.parent_id in brand_by_id:
            _add_node(rel.parent_id, brand_by_id[rel.parent_id].name_en, "Brand", 16)
        if rel.child_id not in seen_nodes and rel.child_id in brand_by_id:
            _add_node(rel.child_id, brand_by_id[rel.child_id].name_en, "Brand", 16)

        if rel.parent_id in seen_nodes and rel.child_id in seen_nodes:
            links.append({
                "source": rel.parent_id,
                "target": rel.child_id,
                "label": rel.relationship_type,
                "verification_status": rel.verification_status,
                "confidence_score": rel.confidence_score,
                "evidence_id": rel.evidence_id,
            })

    # Compute Group Portfolio Ranking
    rest_by_brand: dict[str, str] = {r.brand_id: r.restaurant_id for r in restaurants}
    branches_by_rest: dict[str, int] = {}
    for br in branches:
        branches_by_rest[br.restaurant_id] = branches_by_rest.get(br.restaurant_id, 0) + 1

    group_rankings: list[dict[str, Any]] = []
    for g in groups:
        g_comps = {c.company_id for c in companies if c.group_id == g.group_id}
        g_brands = [b for b in brands if b.company_id in g_comps]
        g_branch_count = sum(
            branches_by_rest.get(rest_by_brand.get(b.brand_id, ""), 0) for b in g_brands
        )
        group_rankings.append({
            "group_id": g.group_id,
            "name_en": g.name_en,
            "name_ar": g.name_ar,
            "companies_count": len(g_comps),
            "brands_count": len(g_brands),
            "observed_branches_count": g_branch_count,
            "brand_names": [b.name_en for b in g_brands],
        })
    group_rankings.sort(key=lambda x: (x["brands_count"], x["observed_branches_count"]), reverse=True)

    return {
        "categories": ["PlatformGroup", "Platform", "RestaurantGroup", "Company", "Brand"],
        "nodes": nodes,
        "links": links,
        "summary": {
            "total_nodes": len(nodes),
            "total_links": len(links),
            "verified_ownership_edges": verified_edges,
            "probable_or_inferred_edges": inferred_edges,
        },
        "group_rankings": group_rankings,
    }
