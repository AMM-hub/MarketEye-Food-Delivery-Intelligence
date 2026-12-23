"""Baskets, Probes, Time Slots & Strictly Unpooled Relative Basket Index endpoints."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.enums import CustomerState, InformationClass, RunStatus
from app.core.sar_gate import SourceNotApprovedError, enforce_sar_approved
from app.core.security import require_authenticated_claims
from app.engines.basket_index import compute_basket_totals, compute_relative_basket_index
from app.models.governance import DetectedChange, EvidenceRecord, SourceApprovalRecord
from app.models.measurement import Basket, BasketObservation, Probe, TimeSlot
from app.schemas.api import BasketObservationCreateRequest

router = APIRouter(prefix="/baskets", tags=["Baskets & Fees (KIQ-01/02)"])


@router.get("/config")
def get_measurement_config(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return fixed 10 Bahrain probes, standard/Ramadan time slots, baskets, and Tier 4 gate status."""
    probes = db.execute(select(Probe).order_by(Probe.probe_id)).scalars().all()
    slots = db.execute(select(TimeSlot).order_by(TimeSlot.regime, TimeSlot.slot_id)).scalars().all()
    baskets = db.execute(select(Basket).order_by(Basket.basket_id)).scalars().all()
    sar_manual = db.execute(
        select(SourceApprovalRecord).where(SourceApprovalRecord.source_id == "SRC-021")
    ).scalar_one_or_none()
    sar_panel = db.execute(
        select(SourceApprovalRecord).where(SourceApprovalRecord.source_id == "SRC-020")
    ).scalar_one_or_none()

    return {
        "probes": [
            {
                "probe_id": p.probe_id,
                "area_name_en": p.area_name_en,
                "area_name_ar": p.area_name_ar,
                "governorate": p.governorate,
                "block_no": p.block_no,
                "landmark_anchor": p.landmark_anchor,
                "density_tier": p.density_tier,
                "latitude": p.latitude,
                "longitude": p.longitude,
            }
            for p in probes
        ],
        "time_slots": [
            {
                "slot_id": s.slot_id,
                "regime": s.regime,
                "name_en": s.name_en,
                "name_ar": s.name_ar,
                "days_spec": s.days_spec,
                "local_time_ast": s.local_time_ast,
            }
            for s in slots
        ],
        "baskets": [
            {
                "basket_id": b.basket_id,
                "basket_type": b.basket_type,
                "category": b.category,
                "name_en": b.name_en,
                "name_ar": b.name_ar,
                "candidate_chains": b.candidate_chains_json,
                "specification": b.specification,
            }
            for b in baskets
        ],
        "customer_states": [s.value for s in CustomerState],
        "gates": {
            "tier4_manual_sar_status": sar_manual.status if sar_manual else "MISSING",
            "tier3_panel_sar_status": sar_panel.status if sar_panel else "MISSING",
        },
    }


@router.get("/index")
def get_relative_basket_index(
    probe_id: str = Query(default="PRB-BH-02"),
    slot_id: str = Query(default="SLOT-WD-DINNER"),
    basket_id: str = Query(default="BSK-SR-BURGER-1"),
    customer_state: CustomerState = Query(default=CustomerState.EXISTING_NON_SUBSCRIBER),
    include_sandbox: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Compute Relative Basket Index strictly for one unpooled (probe, slot, basket, state) cell."""
    stmt = (
        select(BasketObservation)
        .where(
            BasketObservation.probe_id == probe_id,
            BasketObservation.slot_id == slot_id,
            BasketObservation.basket_id == basket_id,
            BasketObservation.customer_state == customer_state.value,
        )
        .order_by(desc(BasketObservation.observed_at))
    )
    if not include_sandbox:
        stmt = stmt.where(BasketObservation.is_sandbox.is_(False))

    rows = db.execute(stmt).scalars().all()

    # Keep latest observation per platform
    latest_by_platform: dict[str, BasketObservation] = {}
    for row in rows:
        if row.platform_id not in latest_by_platform:
            latest_by_platform[row.platform_id] = row

    obs_dicts = [
        {
            "platform_id": r.platform_id,
            "customer_state": r.customer_state,
            "total_payable": r.total_payable,
            "effective_net_payable": r.effective_net_payable,
            "is_available": r.is_available,
            "collection_status": r.collection_status,
            "evidence_id": r.evidence_id,
        }
        for r in latest_by_platform.values()
    ]

    index_res = compute_relative_basket_index(obs_dicts)
    if index_res["status"] != "Available":
        sar_manual = db.execute(
            select(SourceApprovalRecord).where(SourceApprovalRecord.source_id == "SRC-021")
        ).scalar_one_or_none()
        return {
            "status": InformationClass.UNAVAILABLE.value,
            "information_class": InformationClass.UNAVAILABLE.value,
            "reason": index_res["reason"],
            "gate_note": f"Tier 4 Manual Protocol (SRC-021) status: {sar_manual.status if sar_manual else 'UNKNOWN'}. No fabricated basket metrics shown.",
            "probe_id": probe_id,
            "slot_id": slot_id,
            "basket_id": basket_id,
            "customer_state": customer_state.value,
            "indices": [],
            "breakdown": [],
        }

    return {
        "status": "Available",
        "information_class": InformationClass.OBSERVED.value,
        "probe_id": probe_id,
        "slot_id": slot_id,
        "basket_id": basket_id,
        "customer_state": customer_state.value,
        "median_payable_bhd": index_res["median_payable_bhd"],
        "indices": index_res["indices"],
        "breakdown": [
            {
                "platform_id": r.platform_id,
                "item_subtotal": str(r.item_subtotal),
                "item_discounts": str(r.item_discounts),
                "delivery_fee": str(r.delivery_fee),
                "service_fee": str(r.service_fee),
                "small_order_fee": str(r.small_order_fee),
                "minimum_order": str(r.minimum_order),
                "total_payable": str(r.total_payable),
                "cashback_earned_bhd": str(r.cashback_earned_bhd),
                "effective_net_payable": str(r.effective_net_payable),
                "promised_delivery_mins": r.promised_delivery_mins,
                "evidence_id": r.evidence_id,
                "observed_at": r.observed_at,
            }
            for r in latest_by_platform.values()
        ],
    }


@router.post("/observations")
def record_basket_observation(
    body: BasketObservationCreateRequest,
    claims: dict[str, Any] = Depends(require_authenticated_claims),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Record a basket observation; strictly blocked unless SAR-021 approved or explicit sandbox."""
    settings = get_settings()
    if body.is_sandbox:
        if not settings.allow_sandbox_test_observations and settings.app_env == "production":
            raise HTTPException(status_code=403, detail="Sandbox observations disabled in production.")
    else:
        try:
            enforce_sar_approved(db, "SRC-021")
        except SourceNotApprovedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    totals = compute_basket_totals(
        item_subtotal=body.item_subtotal,
        item_discounts=body.item_discounts,
        delivery_fee=body.delivery_fee,
        service_fee=body.service_fee,
        small_order_fee=body.small_order_fee,
        cashback_earned_bhd=body.cashback_earned_bhd,
    )

    now = datetime.now(timezone.utc)
    ev_id = f"EVID-OBS-{now.strftime('%Y%m%d%H%M%S%f')[:18]}"
    db.add(EvidenceRecord(
        evidence_id=ev_id,
        source_id="SRC-021",
        country_code="BH",
        source_url_or_ref=f"probe://{body.probe_id}/{body.platform_id}/{body.slot_id}",
        original_observation=f"Basket {body.basket_id} observed on {body.platform_id} ({body.customer_state}) total={totals['total_payable']} BHD",
        captured_at=now,
        collection_method="SANDBOX_TEST" if body.is_sandbox else "TIER4_MANUAL_PROTOCOL",
        extracted_content_json={"total_payable": str(totals["total_payable"])},
        reliability="A",
        credibility=2,
        admiralty_code="A2",
        confidence="High",
        information_class=InformationClass.OBSERVED.value,
        verification_status="Observed",
    ))
    db.flush()

    obs = BasketObservation(
        platform_id=body.platform_id,
        probe_id=body.probe_id,
        slot_id=body.slot_id,
        basket_id=body.basket_id,
        customer_state=body.customer_state,
        item_subtotal=body.item_subtotal,
        item_discounts=body.item_discounts,
        delivery_fee=body.delivery_fee,
        service_fee=body.service_fee,
        small_order_fee=body.small_order_fee,
        minimum_order=body.minimum_order,
        total_payable=totals["total_payable"],
        cashback_earned_bhd=totals["cashback_earned_bhd"],
        effective_net_payable=totals["effective_net_payable"],
        promised_delivery_mins=body.promised_delivery_mins,
        is_available=body.is_available,
        collection_status=RunStatus.SUCCEEDED_WITH_CHANGES.value,
        is_sandbox=body.is_sandbox,
        evidence_id=ev_id,
        observed_at=now,
    )
    db.add(obs)
    db.commit()
    return {
        "observation_id": obs.observation_id,
        "evidence_id": ev_id,
        "total_payable": str(obs.total_payable),
        "effective_net_payable": str(obs.effective_net_payable),
    }


@router.get("/fee-changes")
def list_fee_changes(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """Return observed fee and price change events."""
    rows = db.execute(
        select(DetectedChange)
        .where(DetectedChange.change_category.in_(["FEE_CHANGED", "PRICE_INCREASED", "PRICE_DECREASED"]))
        .order_by(desc(DetectedChange.detected_at))
        .limit(50)
    ).scalars().all()
    return [
        {
            "change_id": c.change_id,
            "entity_type": c.entity_type,
            "entity_id": c.entity_id,
            "change_category": c.change_category,
            "field_name": c.field_name,
            "previous_value": c.previous_value,
            "new_value": c.new_value,
            "evidence_id": c.evidence_id,
            "detected_at": c.detected_at,
        }
        for c in rows
    ]
