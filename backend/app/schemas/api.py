"""Pydantic v2 request/response schemas for MARKET EYE /api/v1/."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    tenant_id: str
    allowed_modes: list[str]


class AlertFeedbackRequest(BaseModel):
    feedback_type: str = Field(pattern="^(Acted on|Noted|Not useful)$")
    note: str | None = None


class ReviewDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(MERGED|REJECTED)$")
    reason: str = ""


class UndoMergeRequest(BaseModel):
    reason: str = Field(min_length=3)


class BasketObservationCreateRequest(BaseModel):
    platform_id: str
    probe_id: str
    slot_id: str
    basket_id: str
    customer_state: str = Field(pattern="^(new_user|existing_non_subscriber|subscriber)$")
    item_subtotal: Decimal
    item_discounts: Decimal = Decimal("0.000")
    delivery_fee: Decimal
    service_fee: Decimal = Decimal("0.000")
    small_order_fee: Decimal = Decimal("0.000")
    minimum_order: Decimal = Decimal("0.000")
    cashback_earned_bhd: Decimal = Decimal("0.000")
    promised_delivery_mins: int | None = None
    is_available: bool = True
    is_sandbox: bool = False


class GenerateReportRequest(BaseModel):
    report_type: str = Field(default="DAILY", pattern="^(DAILY|WEEKLY|MONTHLY|QUARTERLY)$")
    tenant_id: str = "TENANT-MODE-C"


class ClassifyPromoRequest(BaseModel):
    text: str = Field(min_length=2)


class RedactTextRequest(BaseModel):
    raw_text: str = Field(min_length=1)


class SocialAdCreateRequest(BaseModel):
    platform_id: str
    source_library: str = Field(
        default="SOCIAL_AD_ARCHIVE_A",
        pattern="^(SOCIAL_AD_ARCHIVE_A|SEARCH_AD_TRANSPARENCY|SHORT_VIDEO_AD_ARCHIVE|OFFICIAL_ANNOUNCEMENT)$",
    )
    advertiser_name: str = Field(min_length=2)
    creative_text_en: str = ""
    creative_text_ar: str = ""
    started_at: date | None = None
    ended_at: date | None = None
    source_url: str = "https://ads-archive.demo.example/?country=BH"


class OcrExtractRequest(BaseModel):
    raw_text: str = Field(min_length=3)
    ocr_engine_hint: str = "deterministic-bilingual-parser-v1"


class ReportDeliveryRequest(BaseModel):
    channel: str = Field(pattern="^(DASHBOARD|PDF|EMAIL|WHATSAPP_BUSINESS)$")
    recipient_ref: str = Field(min_length=2)
    opt_in_verified: bool = False


class ResearchSourceProposalRequest(BaseModel):
    source_id: str = Field(pattern=r"^SRC-\d{3}$")
    name: str = Field(min_length=3)
    tier: int = Field(ge=1, le=4)
    endpoint_or_ref: str = Field(min_length=5)
    proposed_legal_basis: str = Field(min_length=5)
    rationale: str = Field(min_length=5)


class PanelMemberCreateRequest(BaseModel):
    governorate: str = Field(min_length=2)
    probe_area_id: str | None = None
    primary_platform_id: str
    is_subscriber: bool = False
    preferred_language: str = Field(default="ar", pattern="^(ar|en)$")
    consent_version: str = "PDPL-BH-v1.0"


class PanelSubmissionCreateRequest(BaseModel):
    member_uuid: str
    platform_id: str
    submission_type: str = Field(pattern="^(RECEIPT|NOTIFICATION|OFFER)$")
    customer_state: str = Field(pattern="^(new_user|existing_non_subscriber|subscriber)$")
    probe_area_id: str | None = None
    ocr_raw_text: str = Field(min_length=3)
    is_sandbox: bool = False


class CustodianMerchantCreateRequest(BaseModel):
    merchant_id: str = Field(min_length=3)
    parent_cr_group_id: str = Field(min_length=3)
    brand_name: str = "Participating Merchant"
    category: str = Field(min_length=2)
    governorate: str = Field(min_length=2)
    connector_type: str = Field(default="STATEMENT", pattern="^(POS_CLOUD_A|POS_BRIDGE_B|POS_HUB_C|POS_SYNC_D|STATEMENT)$")


class CustodianOrderCreateRequest(BaseModel):
    merchant_id: str = Field(min_length=3)
    platform_id: str
    period_start: date
    period_end: date
    weekly_orders: int = Field(ge=0)
    gross_sales_bhd: Decimal
    net_payout_bhd: Decimal
    customer_name: str | None = None
    customer_phone: str | None = None


class ProductMatchRequest(BaseModel):
    left_name: str = Field(min_length=2)
    right_name: str = Field(min_length=2)
    left_category: str = ""
    right_category: str = ""


class BacktestSeriesPoint(BaseModel):
    observed_date: date
    promo_velocity: float
    fee_delta: float
    occurred: bool


class BacktestSeriesRequest(BaseModel):
    platform_id: str = "PLAT-BH-PEARLDROP"
    event_type: str = "FEE_OR_CAMPAIGN_SHIFT"
    horizon_days: int = Field(default=30, ge=7, le=90)
    series: list[BacktestSeriesPoint] = Field(min_length=8)


class AnalystQARequest(BaseModel):
    question: str = Field(min_length=4)
    use_llm_if_configured: bool = True


class IncidentCreateRequest(BaseModel):
    title: str = Field(min_length=3)
    severity: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    incident_type: str = Field(
        default="COMPLIANCE_ALERT",
        pattern="^(PDPL_DATA_BREACH|ACCESS_VIOLATION|COMPLIANCE_ALERT|PIPELINE_OUTAGE)$",
    )
    owner_name: str = Field(min_length=2)
    personal_data_affected: bool = False
    summary: str = Field(min_length=5)
