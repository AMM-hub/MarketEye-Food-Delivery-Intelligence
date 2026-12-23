"""Idempotent bootstrap seeder populating 100% fictionalized showcase fixtures (zero real brand claims)."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import CustodianSessionLocal, MainSessionLocal, custodian_engine, main_engine
from app.core.enums import (
    InformationClass,
    OperatingMode,
    OwnershipStatus,
    PlatformStatus,
    RunStatus,
    SARStatus,
    ScopeLevel,
    UserRole,
)
from app.core.security import hash_password, write_audit_log
from app.engines.basket_index import compute_basket_totals
from app.engines.custodian_gate import export_safe_aggregates, ingest_merchant_order_record
from app.engines.ownership_graph import upsert_ownership_relationship
from app.models.base import Base, CustodianBase
from app.models.custodian import CustodianMerchant, MerchantAggregate
from app.models.expansion import SocialAdCreative
from app.models.governance import (
    AuditLog,
    DetectedChange,
    EvidenceRecord,
    EvidenceSource,
    IntelligenceSignal,
    KIQ,
    SourceApprovalRecord,
    Tenant,
    User,
)
from app.models.measurement import Basket, BasketItem, BasketObservation, Probe, Promotion, TimeSlot
from app.models.platforms import (
    CorporateDisclosure,
    EventCalendar,
    MerchantProgram,
    Platform,
    PlatformRegistryEvent,
    RegulatoryEvent,
    SubscriptionPlan,
)
from app.models.restaurants import (
    Company,
    Restaurant,
    RestaurantBranch,
    RestaurantBrand,
    RestaurantGroup,
)


def _upsert(db: Session, model: type, pk_field: str, pk_val: str, **kwargs) -> object:
    row = db.execute(select(model).where(getattr(model, pk_field) == pk_val)).scalar_one_or_none()
    if row is None:
        row = model(**{pk_field: pk_val, **kwargs})
        db.add(row)
        db.flush()
    return row


def seed_tenants_and_users(db: Session) -> None:
    """Seed Multi-Mode Master tenants (A, B, C) and dev users ONLY when APP_ENV == 'development'."""
    tenants = [
        ("TENANT-MODE-C", "MARKET EYE Intelligence Master (Mode C Baseline)", OperatingMode.MODE_C.value),
        ("TENANT-MODE-A", "Delivery Platform Workspace (Mode A)", OperatingMode.MODE_A.value),
        ("TENANT-MODE-B", "Restaurant Operator Workspace (Mode B)", OperatingMode.MODE_B.value),
    ]
    for tid, name, mode in tenants:
        _upsert(db, Tenant, "id", tid, name=name, operating_mode=mode, country_code="BH", is_active=True)

    app_env = get_settings().app_env.strip().lower()
    if app_env != "development":
        logging.getLogger(__name__).warning(
            "Refusing to seed default demo user accounts/passwords because APP_ENV=%s (must be 'development').",
            app_env,
        )
        return

    users = [
        ("USR-ADMIN", "admin@marketeye.bh", "Market Eye Admin", "MarketEye!Admin2026", UserRole.ADMIN.value, "TENANT-MODE-C", ["MODE_A", "MODE_B", "MODE_C"]),
        ("USR-ANALYST", "analyst@marketeye.bh", "Lead CI Analyst", "MarketEye!Analyst2026", UserRole.ANALYST.value, "TENANT-MODE-C", ["MODE_A", "MODE_B", "MODE_C"]),
        ("USR-CUSTODIAN", "custodian@marketeye.bh", "Independent Custodian Officer", "MarketEye!Custodian2026", UserRole.CUSTODIAN_OPERATOR.value, "TENANT-MODE-C", ["MODE_C"]),
    ]
    for uid, email, fname, pw, role, tid, modes in users:
        _upsert(
            db, User, "id", uid,
            tenant_id=tid, email=email, full_name=fname,
            password_hash=hash_password(pw), role=role,
            allowed_modes_json=modes, mfa_enabled=False, is_active=True,
        )


def seed_kiqs(db: Session) -> None:
    """Seed all 21 Multi-Mode Master Key Intelligence Questions (KIQs)."""
    kiq_rows = [
        ("KIQ-01", ["MODE_A", "MODE_B", "MODE_C"], "What does a standard basket cost on each platform, by area and time, including all fees?", "ما هي تكلفة السلة القياسية على كل منصة حسب المنطقة والوقت شاملة جميع الرسوم؟", "Price and fee response", "Pricing Lead", "Weekly", ["M05", "M19"], [1, 3, 4], ">=95% scheduled cells answered; <=5% missing", True),
        ("KIQ-02", ["MODE_A", "MODE_B", "MODE_C"], "What changed in delivery fees, service fees, minimum orders, delivery promises and subscriptions?", "ما الذي تغير في رسوم التوصيل والخدمة والحد الأدنى للطلب ووعود التوصيل والاشتراكات؟", "Fee policy", "Pricing & Subscriptions Lead", "Daily", ["M19", "M04", "M20"], [1, 2, 3, 4], "24h alert detection; weekly subscription matrix", True),
        ("KIQ-03", ["MODE_A", "MODE_B", "MODE_C"], "Which platform is gaining or losing restaurant coverage, by category and area?", "أي منصة تكتسب أو تفقد تغطية المطاعم حسب الفئة والمنطقة؟", "Merchant acquisition targets", "Supply Lead", "Weekly", ["M01", "M02", "M03", "M04"], [1, 2, 3, 4], "Auto-merge precision >=0.98; explicit sample frame", True),
        ("KIQ-04", ["MODE_A", "MODE_C"], "Which brands are exclusive to one platform, and which recently added or dropped a platform?", "ما هي العلامات التجارية الحصرية لمنصة واحدة، وما التي أضافت أو أزالت منصة مؤخراً؟", "Acquisition & retention lists", "Merchant Acquisition Lead", "Weekly", ["M03", "M04", "M02"], [1, 2, 4], "Verified exclusivity list; <48h queue SLA", False),
        ("KIQ-05", ["MODE_A", "MODE_B", "MODE_C"], "What merchant programs are competitors offering: commission cuts, launch deals, marketing support?", "ما البرامج التجارية للمطاعم التي يقدمها المنافسون من تخفيضات عمولات ودعم تسويقي؟", "Merchant offer design", "Merchant Commercials Lead", "As detected", ["M19", "M04"], [1, 2], "100% announced programs logged within 48h", True),
        ("KIQ-06", ["MODE_A", "MODE_B", "MODE_C"], "How intense is each platform's promotional activity, and who funds it where disclosed?", "ما مدى كثافة النشاط الترويجي لكل منصة، ومن يموله عند الإفصاح؟", "Promotion budget response", "Growth & Marketing Lead", "Daily / Weekly", ["M06", "M20", "M07"], [1, 2, 3], "Promo classifier Macro F1 >=0.85; zero unverified funding", True),
        ("KIQ-07", ["MODE_A", "MODE_B", "MODE_C"], "Which restaurant groups control the most brands and branches, and on which platforms?", "أي مجموعات مطاعم تسيطر على أكبر عدد من العلامات والفروع، وعلى أي منصات؟", "Key-account strategy", "Key Accounts Lead", "Monthly", ["M02", "M13"], [2], "Zero Verified ownership without official CR citation", False),
        ("KIQ-08", ["MODE_A", "MODE_B", "MODE_C"], "Which areas and categories have thin coverage?", "ما هي المناطق والفئات ذات التغطية الضعيفة؟", "Area launches & targeting", "Expansion Lead", "Monthly", ["M15", "M17"], [1, 2, 3], "Coverage per Bahrain Governorate/Block separated from demand", False),
        ("KIQ-09", ["MODE_A", "MODE_B", "MODE_C"], "Is a platform entering, exiting or expanding in Bahrain?", "هل هناك منصة تدخل أو تخرج أو تتوسع في البحرين؟", "Strategic response", "Head of Strategy", "As detected", ["M19", "M12"], [2], "Registry status transitions logged with evidence; GRP-DUNEGROUP linked", True),
        ("KIQ-10", ["MODE_A", "MODE_B", "MODE_C"], "What do customers complain about on each platform, and is it changing?", "ما هي شكاوى العملاء على كل منصة، وهل تتغير؟", "Service priorities", "CX Lead", "Monthly", ["M16", "M20"], [1, 3], "Bilingual topics with panel n=X label", False),
        ("KIQ-11", ["MODE_A", "MODE_B", "MODE_C"], "What is the validated order-volume range for each platform or segment?", "ما هو نطاق حجم الطلبات الموثق لكل منصة أو قطاع؟", "Market sizing & targets", "Strategy & BI Lead", "Quarterly", ["M14", "M20"], [1, 3], "Published only if 80% CI coverage within +-5 pts; else Unavailable", False),
        ("KIQ-12", ["MODE_A", "MODE_C"], "Which competitor moves are likely next quarter?", "ما تحركات المنافسين المحتملة في الربع القادم؟", "Quarterly planning", "Executive Leadership", "Quarterly", ["M11", "M18"], [1, 2, 3], "Back-tested Prediction outputs with horizon & probability", False),
        ("KIQ-B01", ["MODE_B"], "How do our menu item prices and checkout cost compare across platforms vs direct ordering?", "كيف تقارن أسعار قائمتنا وتكلفة الدفع عبر المنصات مقابل الطلب المباشر؟", "Per-platform menu markup", "F&B Revenue Manager", "Weekly", ["M05", "M19"], [1, 3, 4], "100% SKU parity matrix across channels", False),
        ("KIQ-B02", ["MODE_B"], "Which competitor brands in our cuisine/block changed prices or ran discounts this week?", "أي علامات منافسة في فئتنا ومجمعنا غيرت أسعارها أو أطلقت خصومات هذا الأسبوع؟", "Tactical menu repricing", "Brand Marketing Manager", "Daily / Weekly", ["M04", "M05", "M06"], [1, 2, 3], "Weekly rival move brief <=24h lag", False),
        ("KIQ-B03", ["MODE_B"], "How does our net margin per order compare across platforms vs anonymized peer benchmarks?", "كيف يقارن هامش الربح الصافي للطلب لدينا مع معايير الأقران المجهولة؟", "Channel mix & negotiation", "Group CFO", "Monthly", ["M19"], [1], "Law 31/2018 Custodian compliance >=5 groups, >=30d lag", False),
        ("KIQ-B04", ["MODE_B"], "Which Bahrain blocks show demand indicators or low saturation for a new outlet?", "أي مجمعات في البحرين تظهر مؤشرات طلب أو تشبعاً منخفضاً لفرع جديد؟", "Site selection", "Expansion Head", "Quarterly", ["M15", "M17"], [1, 2, 3], "Site scorecards separating supply from demand", False),
        ("KIQ-B05", ["MODE_B"], "Are complaints driven by platform courier fleet or kitchen branch operations?", "هل الشكاوى ناتجة عن أسطول المنصة أم تشغيل فرع المطعم؟", "Fleet vs kitchen QA", "Operations Director", "Weekly / Monthly", ["M16", "M20"], [1, 3], "Split between prep time and courier transit time", False),
        ("KIQ-C01", ["MODE_C"], "How is Bahrain market competitiveness evolving across basket cost, promo intensity and fee take-rates?", "كيف تتطور تنافسية سوق البحرين عبر تكلفة السلة وكثافة العروض والرسوم؟", "Sector advisory & investment memos", "Research Director", "Monthly / Quarterly", ["M05", "M06", "M19"], [1, 2, 3], "Publication-ready Bahrain index with confidence audit", False),
        ("KIQ-C02", ["MODE_C"], "What is the verified corporate disclosure & regulatory trajectory across GCC operators?", "ما مسار الإفصاحات المالية والتنظيمية الموثقة لمشغلي التوصيل في الخليج؟", "Equity & regulatory modeling", "Regulatory Analyst", "Quarterly", ["M19"], [2], "Zero group figures misattributed as Bahrain standalone", True),
        ("KIQ-C03", ["MODE_C"], "What anonymized category benchmarks can be syndicated under Competition Law?", "ما المعايير الفئوية المجهولة التي يمكن تسويقها بأمان وفق قانون المنافسة؟", "Commercial data packaging", "Product & Legal Lead", "Monthly", ["M03", "M05"], [1, 2, 3], "100% enforcement of >=5 contributors & >=30d lag", False),
        ("KIQ-C04", ["MODE_C"], "Which Bahrain restaurant groups show verified CR & branch expansion?", "أي مجموعات مطاعم بحرينية تظهر توسعاً موثقاً بالسجل التجاري والفروع؟", "M&A deal sourcing", "Due Diligence Lead", "Quarterly", ["M02", "M13", "M03"], [2], "100% Verified ownership edges backed by official CR records", False),
    ]
    for kid, modes, q_en, q_ar, dec, role, cad, mods, tiers, sm, mvp in kiq_rows:
        _upsert(
            db, KIQ, "kiq_id", kid,
            operating_modes_json=modes, question_en=q_en, question_ar=q_ar,
            decision_informed=dec, owner_name="Pending Workshop Owner", owner_role=role,
            cadence=cad, fed_by_modules_json=mods, source_tiers_json=tiers,
            success_measure=sm, in_mvp=mvp, status="active",
        )


def seed_sources_and_sars(db: Session) -> None:
    """Seed all 22 Data Sources and Source Approval Records preserving strict legal gates (0 APPROVED_FOR_PROD)."""
    now = datetime(2026, 12, 12, 0, 0, tzinfo=timezone.utc)
    sources = [
        ("SRC-001", "E-Receipt Panel Vendor (Demo)", 1, True, "License + DPA", "Weekly", "B", "Verify Bahrain panel sample size across demo platforms", "https://ereceipt-vendor.demo.example", "SAR-001", SARStatus.PENDING_VENDOR_CONTRACT.value, "B2", "Commercial Vendor License + DPA", ["KIQ-01", "KIQ-02", "KIQ-06", "KIQ-11"]),
        ("SRC-002", "App Intelligence Vendor (Demo)", 1, True, "Enterprise License", "Daily", "B", "No dish prices or merchant breakdown", "https://app-intel.demo.example", "SAR-002", SARStatus.PENDING_VENDOR_CONTRACT.value, "B2", "Commercial Enterprise Subscription", ["KIQ-09", "KIQ-11"]),
        ("SRC-003", "Macro Market Research Vendor (Demo)", 1, True, "Enterprise License", "Annual/Quarterly", "B", "Macro annual sizing only", "https://macro-research.demo.example", "SAR-003", SARStatus.PENDING_VENDOR_CONTRACT.value, "B1", "Syndicated Enterprise Research License", ["KIQ-11", "KIQ-C01"]),
        ("SRC-004", "Merchant POS & Middleware Connectors (Demo)", 1, True, "Merchant Consent + Custodian", "Daily", "A", "Requires 10+ LOIs & Law 31/2018 Custodian isolation", "https://pos-middleware.demo.example", "SAR-004", SARStatus.PENDING_CUSTODIAN_SETUP.value, "A1", "Merchant Consent + Independent Custodian + Law 31/2018 Safe Harbor (TODO(counsel))", ["KIQ-01", "KIQ-02", "KIQ-05", "KIQ-11", "KIQ-B03"]),
        ("SRC-005", "Mode A / B First-Party Client Connectors", 1, True, "Tenant Isolated MSA", "Daily", "A", "Tenant-isolated; zero cross-tenant sharing", "internal://tenant-connector", "SAR-005", SARStatus.PENDING_LEGAL_COUNSEL.value, "A1", "Client MSA + Tenant Isolation", ["KIQ-01", "KIQ-B01"]),
        ("SRC-006", "Licensed Public Review Aggregator (Demo)", 1, True, "Vendor License", "Weekly", "B", "Replaces non-cacheable maps reviews", "vendor://review-feed", "SAR-006", SARStatus.PENDING_VENDOR_CONTRACT.value, "B2", "Commercial Vendor License + PII Strip", ["KIQ-10", "KIQ-B05"]),
        ("SRC-007", "Bahrain Open Data Portal (data.gov.bh)", 2, True, "Open Government Data", "Weekly", "A", "GIS outlet seed only; no live app prices", "https://data.gov.bh/api/explore/v2.1/catalog/datasets/geographical-locations-of-restaurants-cafes/records", "SAR-007", SARStatus.PENDING_LEGAL_COUNSEL.value, "A1", "Bahrain iGA Open Data Portal Public API v2.1 (TODO(counsel))", ["KIQ-03", "KIQ-08"]),
        ("SRC-008", "Commercial Registry Lookup (Demo)", 2, False, "Verify lookup limits", "Monthly", "A", "No bulk dump; G2G API restricted", "https://registry.demo.example", "SAR-008", SARStatus.PENDING_LEGAL_COUNSEL.value, "A1", "Public Commercial Registry Lookup (No Bulk Scraping)", ["KIQ-04", "KIQ-07", "KIQ-09", "KIQ-C04"]),
        ("SRC-009", "Foursquare Open Source Places", 2, True, "Apache License 2.0", "Monthly", "B", "Audit Bahrain attribute completeness", "https://opensource.foursquare.com/os-places/", "SAR-009", SARStatus.PENDING_LEGAL_COUNSEL.value, "B2", "Apache License 2.0 Open Dataset", ["KIQ-03", "KIQ-08"]),
        ("SRC-010", "Overture Maps Foundation Places", 2, True, "CDLA-Permissive-2.0", "Monthly", "B", "Audit recent Bahrain cloud kitchen density", "https://overturemaps.org", "SAR-010", SARStatus.PENDING_LEGAL_COUNSEL.value, "B2", "CDLA-Permissive-2.0 / Apache 2.0 Open Data", ["KIQ-03", "KIQ-08"]),
        ("SRC-011", "Commercial Places API (Ephemeral Demo)", 2, True, "NO CACHING (Session Only)", "Ephemeral", "B", "STRICT BAN on caching names/prices/reviews", "https://places-api.demo.example", "SAR-011", SARStatus.RESTRICTED_SESSION_ONLY.value, "B1", "Ephemeral Session Lookup Only (No Long-Term Cache)", ["KIQ-03"]),
        ("SRC-012", "Public Securities Exchange Filings (Demo)", 2, True, "Public Exchange Disclosures", "Quarterly", "A", "Group/GCC figures only; never Bahrain standalone", "https://filings.demo.example", "SAR-012", SARStatus.PENDING_LEGAL_COUNSEL.value, "A1", "Official Public Securities Exchange Disclosures (Demo)", ["KIQ-05", "KIQ-09", "KIQ-11", "KIQ-C02"]),
        ("SRC-013", "Official Press, Partner Banks & Program Pages (Demo)", 2, True, "Factual Attribution (Art. 4a)", "Daily", "A", "Deduplicate syndicated press releases", "https://crescent-bank.demo.example/offers/pearldrop-visa", "SAR-013", SARStatus.PENDING_LEGAL_COUNSEL.value, "A1", "Public Announcements + Factual Attribution (TODO(counsel))", ["KIQ-02", "KIQ-05", "KIQ-06", "KIQ-09"]),
        ("SRC-014", "Official Restaurant Websites (Demo)", 2, False, "Per-domain robots.txt/ToS", "Weekly", "B", "Heterogeneous HTML/PDF formats", "https://harborburger.demo.example", "SAR-014", SARStatus.PENDING_LEGAL_COUNSEL.value, "B2", "Public Brand Sites (robots.txt aware)", ["KIQ-01", "KIQ-03", "KIQ-B01"]),
        ("SRC-015", "Official Brand Social Accounts (Demo)", 2, False, "Official Graph APIs Only", "Daily", "B", "Unauthorized competitor scraping prohibited", "https://social.demo.example", "SAR-015", SARStatus.PENDING_LEGAL_COUNSEL.value, "B2", "Authorized Platform APIs Only (Expansion M07)", ["KIQ-06"]),
        ("SRC-016", "Social Ad Transparency Archive A (Demo)", 2, False, "Web Inspection Only", "Weekly", "A", "Archive API excludes BH commercial ads", "https://ads-archive.demo.example/?country=BH", "SAR-016", SARStatus.PENDING_LEGAL_COUNSEL.value, "A2", "Public Transparency Web Archive (Expansion M07)", ["KIQ-06"]),
        ("SRC-017", "Search Ad Transparency Archive (Demo)", 2, False, "Web Inspection Only", "Weekly", "A", "No open bulk commercial archive API", "https://search-ads.demo.example", "SAR-017", SARStatus.PENDING_LEGAL_COUNSEL.value, "A2", "Public Transparency Web Archive (Expansion M07)", ["KIQ-06"]),
        ("SRC-018", "Short-Video Commercial Ad Archive (Demo — Regionally Unavailable)", 2, False, "Regional Exclusion", "N/A", "F", "Bahrain ads absent from regional transparency library", "https://short-video-ads.demo.example", "SAR-018", SARStatus.SUSPENDED_OR_KILLED.value, "F6", "N/A — Regionally Unavailable for Bahrain", ["KIQ-06"]),
        ("SRC-019", "Official Gazettes & Legislation Notices (Demo)", 2, True, "Public Legislation", "Weekly", "A", "Distinguish bills vs enacted law", "https://gazette.demo.example/notices", "SAR-019", SARStatus.PENDING_LEGAL_COUNSEL.value, "A1", "Official Public Legislation & Gazette Notices (TODO(counsel))", ["KIQ-02", "KIQ-05", "KIQ-09", "KIQ-C02"]),
        ("SRC-020", "M20 Consented Consumer Panel", 3, True, "PDPL Law 30/2018 Consent", "Continuous", "C", "Strict pre-storage PII redaction & <=30d raw purge", "internal://panel-upload", "SAR-020", SARStatus.PENDING_DPIA_AND_AGENCY.value, "C2", "Explicit Revocable PDPL Consent + DPIA + Agency DPA (TODO(counsel))", ["KIQ-01", "KIQ-02", "KIQ-06", "KIQ-10", "KIQ-11"]),
        ("SRC-021", "Manual Basket Sampling Protocol (Tier 4)", 4, False, "Conditional Counsel Sign-off", "Weekly/Slot", "A", "High ToS gate risk without written counsel approval; fallback Tiers 1+3", "manual://probe-grid", "SAR-021", SARStatus.PENDING_LEGAL_COUNSEL.value, "A2", "Pending Written Legal Opinion per Platform ToS (TODO(counsel))", ["KIQ-01", "KIQ-02", "KIQ-03", "KIQ-06"]),
        ("SRC-022", "External Shock & Event Calendar", 2, True, "Public Calendar", "Annual", "A", "Contextual shock & Ramadan regime switch", "internal://event-calendar", "SAR-022", SARStatus.PENDING_LEGAL_COUNSEL.value, "A1", "Official Calendar & Projected Event Dates", ["KIQ-01", "KIQ-06", "KIQ-11", "KIQ-12"]),
    ]
    for sid, name, tier, api_ok, reuse, freq, rel, lim, ref, sar_id, status_val, rating, legal, kiqs in sources:
        _upsert(
            db, EvidenceSource, "source_id", sid,
            name=name, tier=tier, country_code="BH", api_available=api_ok,
            commercial_reuse=reuse, update_frequency=freq, base_reliability=rel,
            limitations=lim, endpoint_or_ref=ref,
        )
        _upsert(
            db, SourceApprovalRecord, "sar_id", sar_id,
            source_id=sid, legal_basis=legal, terms_reviewed_at=now,
            permitted_uses=f"Authorized uses for {name}",
            prohibitions=lim,
            personal_data_involved="Redacted panel PII <=30d" if sid == "SRC-020" else "None / B2B stripped",
            retention_days=30 if sid == "SRC-020" else None,
            refresh_rate=freq, cost_model="Open / Vendor / Agency TBD",
            reliability_rating=rating, business_owner_role="Data Governance Lead",
            kiqs_served_json=kiqs, status=status_val,
        )


def _add_verified_evidence(
    db: Session,
    eid: str,
    sid: str,
    url: str,
    obs: str,
    payload: dict,
    *,
    reliability: str = "A",
    credibility: int = 1,
    published_at: datetime | None = None,
) -> EvidenceRecord:
    data = {**payload, "synthetic_demo": True}
    return _upsert(
        db, EvidenceRecord, "evidence_id", eid,
        source_id=sid, country_code="BH", source_url_or_ref=url,
        original_observation=obs,
        captured_at=datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc),
        published_at=published_at,
        collection_method="SYNTHETIC_DEMO_VERIFIED_FIXTURE",
        extracted_content_json=data,
        reliability=reliability, credibility=credibility, admiralty_code=f"{reliability}{credibility}",
        confidence="High", information_class=InformationClass.VERIFIED.value,
        verification_status="Verified", related_entity_ids_json=[],
    )


def _add_observed_evidence(
    db: Session,
    eid: str,
    sid: str,
    url: str,
    obs: str,
    payload: dict,
    *,
    reliability: str = "B",
    credibility: int = 2,
    published_at: datetime | None = None,
) -> EvidenceRecord:
    data = {**payload, "synthetic_demo": True}
    return _upsert(
        db, EvidenceRecord, "evidence_id", eid,
        source_id=sid, country_code="BH", source_url_or_ref=url,
        original_observation=obs,
        captured_at=datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc),
        published_at=published_at,
        collection_method="SYNTHETIC_DEMO_OBSERVED_FIXTURE",
        extracted_content_json=data,
        reliability=reliability, credibility=credibility, admiralty_code=f"{reliability}{credibility}",
        confidence="Medium", information_class=InformationClass.OBSERVED.value,
        verification_status="Observed", related_entity_ids_json=[],
    )


def _add_unverified_evidence(
    db: Session,
    eid: str,
    sid: str,
    url: str,
    obs: str,
    payload: dict,
    *,
    published_at: datetime | None = None,
) -> EvidenceRecord:
    data = {**payload, "synthetic_demo": True}
    return _upsert(
        db, EvidenceRecord, "evidence_id", eid,
        source_id=sid, country_code="BH", source_url_or_ref=url,
        original_observation=obs,
        captured_at=datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc),
        published_at=published_at,
        collection_method="UNVERIFIED_PENDING_COUNSEL",
        extracted_content_json=data,
        reliability="F", credibility=6, admiralty_code="F6",
        confidence="Unverified", information_class=InformationClass.UNAVAILABLE.value,
        verification_status="Unverified", related_entity_ids_json=[],
    )


def seed_platforms_and_m19(db: Session) -> None:
    """Seed fictional showcase Platform Registry and M19 records with atomic single-claim synthetic evidence."""
    ev_swb_q2 = _add_verified_evidence(
        db, "EVID-VER-SWB-Q2-2026", "SRC-012",
        "https://filings.demo.example/gdx/swiftbite-q2-2026-results",
        "Synthetic demo filing: SwiftBite Holdings plc Q2 2026 results (published 2026-08-12, Gulf Demo Exchange / GDX): group GMV USD 2.9B (+11% YoY nominal / +12% CC) and GCC GMV USD 2.3B (~78% of group); Bahrain not broken out standalone.",
        {"period": "Q2 2026", "published_date": "2026-08-12", "group_gmv_usd_b": 2.9, "group_gmv_yoy_nominal_pct": 11, "group_gmv_yoy_cc_pct": 12, "gcc_gmv_usd_b": 2.3, "gcc_share_pct_approx": 78, "bahrain_broken_out": False},
        published_at=datetime(2026, 8, 12, tzinfo=timezone.utc),
    )
    ev_swb_q3 = _add_verified_evidence(
        db, "EVID-VER-SWB-Q3-2026", "SRC-012",
        "https://filings.demo.example/gdx/swiftbite-q3-2026-results",
        "Synthetic demo filing: SwiftBite Holdings plc Q3 2026 results (published 2026-11-13, GDX): group GMV USD 3.0B (+16% YoY nominal / +17% CC) and GCC GMV USD 2.3B (+9% YoY, 75% of group); Bahrain not broken out standalone.",
        {"period": "Q3 2026", "published_date": "2026-11-13", "group_gmv_usd_b": 3.0, "group_gmv_yoy_nominal_pct": 16, "group_gmv_yoy_cc_pct": 17, "gcc_gmv_usd_b": 2.3, "gcc_gmv_yoy_pct": 9, "gcc_share_pct": 75, "bahrain_broken_out": False},
        published_at=datetime(2026, 11, 13, tzinfo=timezone.utc),
    )
    ev_swb_plus_ad = _add_observed_evidence(
        db, "EVID-OBS-SWB-PLUS-AD", "SRC-012",
        "https://filings.demo.example/gdx/swiftbite-plus-summary",
        "Synthetic demo observation: SwiftBite Plus subscription and advertising monetization are referenced in corporate demo summaries, while unconfirmed exact penetration ratios are downgraded to Observed.",
        {"swiftbite_plus_observed": True, "ad_monetization_observed": True, "exact_ratios_verified": False},
        published_at=datetime(2026, 11, 13, tzinfo=timezone.utc),
    )
    ev_dnd_bh = _add_verified_evidence(
        db, "EVID-VER-DND-BH-2022", "SRC-013",
        "https://news.demo.example/reports/dunedash-bahrain-launch-2022",
        "Synthetic demo fixture: DuneDash Group Co. (RDX Demo) launched commercial operations in Bahrain on 2022-06-26.",
        {"platform": "DuneDash", "country": "BH", "launch_date": "2022-06-26"},
        reliability="B", credibility=1,
        published_at=datetime(2022, 6, 26, tzinfo=timezone.utc),
    )
    ev_dnd_acq = _add_verified_evidence(
        db, "EVID-VER-DND-CRL-ACQ", "SRC-012",
        "https://filings.demo.example/rdx/dunedash-coralrunner-acquisition-2026",
        "Synthetic demo filing: DuneDash Group completed acquisition of a 76.56% synthetic stake in CoralRunner (RDX Demo release).",
        {"acquirer": "DuneDash Group", "target": "CoralRunner", "stake_pct": 76.56},
        published_at=datetime(2026, 2, 15, tzinfo=timezone.utc),
    )
    ev_crl_ann = _add_verified_evidence(
        db, "EVID-VER-CRL-BH-ANN", "SRC-012",
        "https://filings.demo.example/rdx/dunedash-coralrunner-bahrain-expansion",
        "Synthetic demo filing: In February 2026, DuneDash Group announced plans to launch CoralRunner in Bahrain and neighboring GCC markets starting with food delivery.",
        {"platform": "CoralRunner", "parent_group_id": "GRP-DUNEGROUP", "announced_markets": ["BH", "DEMO-GCC"], "announced_month": "2026-02"},
        published_at=datetime(2026, 2, 15, tzinfo=timezone.utc),
    )
    ev_prd_launch = _add_verified_evidence(
        db, "EVID-VER-PRD-LAUNCH", "SRC-013",
        "https://news.demo.example/reports/pearldrop-bahrain-launch-2026",
        "Synthetic demo fixture: PearlDrop (PearlTech Commerce) officially launched food delivery in Bahrain on 2026-01-05 (syndicated reprints deduplicated).",
        {"platform": "PearlDrop", "country": "BH", "launch_date": "2026-01-05"},
        published_at=datetime(2026, 1, 5, tzinfo=timezone.utc),
    )
    ev_prd_crescent = _add_verified_evidence(
        db, "EVID-VER-PRD-CRESCENT", "SRC-013",
        "https://crescent-bank.demo.example/offers/pearldrop-visa",
        "Synthetic demo announcement: Crescent Gulf Bank (Demo) offering Visa Credit and Prepaid cardholders up to 99% off capped at BD 3 via PearlDrop Wallet on orders above BD 3 (Jan-Feb 2026).",
        {"partner": "Crescent Gulf Bank (Demo)", "platform": "PearlDrop", "offer_cap_bhd": 3, "min_order_bhd": 3, "window": "2026-01..2026-02"},
        published_at=datetime(2026, 1, 5, tzinfo=timezone.utc),
    )
    ev_prd_sme = _add_observed_evidence(
        db, "EVID-OBS-PRD-SME", "SRC-013",
        "https://news.demo.example/reports/pearldrop-sme-relief",
        "Synthetic demo trade press note describes temporary PearlDrop SME commission reductions for qualifying small merchants (<=5 physical outlets); unconfirmed exact rates are not verified.",
        {"program": "PearlDrop SME commission relief (Demo)", "eligibility_max_outlets": 5, "exact_rates_verified": False},
        published_at=datetime(2026, 4, 6, tzinfo=timezone.utc),
    )
    ev_bay_home = _add_observed_evidence(
        db, "EVID-OBS-BAY-HOME", "SRC-013",
        "https://bayexpress.demo.example",
        "Homepage-only synthetic observation (https://bayexpress.demo.example): public demo website presents BayExpress as a Bahrain food delivery (BayExpress Zoom) and loyalty cashback (BayExpress Credit) product; legal corporate entity and CR are unconfirmed from homepage alone.",
        {"observation_scope": "public_homepage_only", "services_observed": ["BayExpress Zoom", "BayExpress Credit"], "legal_entity_confirmed": False},
    )
    ev_oas_exit = _add_verified_evidence(
        db, "EVID-VER-OAS-REG-EXIT", "SRC-013",
        "https://news.demo.example/reports/globalfetch-oasisedge-regional-exit",
        "Synthetic demo announcement: GlobalFetch Corp. (2026-02-25) confirmed OasisEdge exited a neighboring GCC market, ceasing operations on 2026-03-04 in a four-market pullback.",
        {"platform": "OasisEdge", "exited_market": "DEMO-GCC", "announced_date": "2026-02-25", "cease_date": "2026-03-04"},
        reliability="B", credibility=1,
        published_at=datetime(2026, 2, 25, tzinfo=timezone.utc),
    )
    ev_oas_bh = _add_observed_evidence(
        db, "EVID-OBS-OAS-BH-SCOPE", "SRC-013",
        "https://oasisedge.demo.example",
        "No Bahrain operations were found in the synthetic demo sources checked as of 2026-12-19 (scope checked: oasisedge.demo.example country list, GlobalFetch Feb 2026 pullback notices, and demo trade digests).",
        {"bahrain_operations_found": False, "as_of": "2026-12-19", "scope_checked": ["oasisedge.demo.example country list", "GlobalFetch Feb 2026 pullback notices", "demo trade digests"]},
    )
    ev_reg_demo_109 = _add_verified_evidence(
        db, "EVID-VER-REG-DEMO-109", "SRC-019",
        "https://gazette.demo.example/decisions/109-2026",
        "Synthetic demo scenario: Illustrative GCC Delivery Cap Decision No. 109/2026 issued 2026-07-08, published in demo gazette on 2026-07-13, effective 2026-09-01; Article 7 caps platform commissions at 17% all-in (10% merchant self-delivery) and consumer delivery fees at 1.000 regional unit. Legal summaries are illustrative only (TODO(counsel)).",
        {"issued_date": "2026-07-08", "gazette_published_date": "2026-07-13", "effective_date": "2026-09-01", "art7_all_in_cap_pct": 17, "art7_self_delivery_cap_pct": 10, "consumer_delivery_cap_unit": 1},
        published_at=datetime(2026, 7, 13, tzinfo=timezone.utc),
    )
    ev_reg_demo_art15 = _add_verified_evidence(
        db, "EVID-VER-REG-DEMO-ART15", "SRC-019",
        "https://news.demo.example/legal/decision-109-art15-ruling",
        "Synthetic demo scenario: On 2026-09-27, the demo Administrative Court of First Instance annulled Article 15 (administrative sanctions/penalties) of Decision No. 109/2026 while leaving Article 7 fee and commission caps in force (illustrative corroboration only, TODO(counsel)).",
        {"ruling_date": "2026-09-27", "annulled_article": "Article 15", "caps_in_force": True},
        reliability="B", credibility=1,
        published_at=datetime(2026, 9, 27, tzinfo=timezone.utc),
    )
    ev_reg_demo_appeal = _add_verified_evidence(
        db, "EVID-VER-REG-DEMO-APPEAL", "SRC-012",
        "https://filings.demo.example/gdx/swiftbite-q3-2026-appeal-note",
        "Synthetic demo scenario: SwiftBite Holdings plc Q3 2026 results release published 2026-11-13 states SwiftBite appealed / pursued legal challenges regarding the illustrative GCC cap rules while continuing to comply (litigation not final; TODO(counsel)).",
        {"disclosure_published_date": "2026-11-13", "appealed": True, "continued_compliance": True, "final": False},
        published_at=datetime(2026, 11, 13, tzinfo=timezone.utc),
    )
    ev_reg_bh_cap = _add_unverified_evidence(
        db, "EVID-UNV-REG-BH-CAP", "SRC-019",
        "https://gazette.demo.example/bahrain/isic-4791-pending",
        "No applicable delivery-commission cap was verified from primary Bahrain legislation in this synthetic showcase. TODO(counsel): confirm Bahrain ISIC 4791 regulatory status.",
        {"bahrain_cap_verified": False, "requires_counsel_review": True},
    )

    dt_pre2020 = datetime(2020, 1, 1, tzinfo=timezone.utc)
    dt_2022 = datetime(2022, 6, 26, tzinfo=timezone.utc)
    dt_2026_jan = datetime(2026, 1, 5, tzinfo=timezone.utc)
    dt_2026_feb = datetime(2026, 2, 15, tzinfo=timezone.utc)
    dt_now = datetime(2026, 12, 19, tzinfo=timezone.utc)

    platforms = [
        ("PLAT-BH-SWIFTBITE", "SwiftBite", "سويفت بايت", "SwiftBite Holdings plc (Demo)", "GRP-SWIFTHOLDINGS", "Public (GDX Demo)", ["food_delivery", "grocery", "q_commerce"], PlatformStatus.LIVE.value, True, dt_pre2020, dt_now, "Verified", "Fictional demo operator; Bahrain standalone GMV not broken out"),
        ("PLAT-BH-DUNEDASH", "DuneDash", "ديون داش", "DuneDash Group Co. (Demo)", "GRP-DUNEGROUP", "Public (RDX Demo)", ["food_delivery"], PlatformStatus.LIVE.value, True, dt_2022, dt_now, "Verified", "Launched in demo fixture 2022-06-26; same corporate group as CoralRunner (GRP-DUNEGROUP)"),
        ("PLAT-BH-PEARLDROP", "PearlDrop", "بيرل دروب", "PearlTech Commerce (Demo)", "GRP-PEARLTECH", "Public (Demo)", ["food_delivery"], PlatformStatus.LIVE.value, True, dt_2026_jan, dt_now, "Verified", "Launched food delivery in demo fixture on Jan 5, 2026"),
        ("PLAT-BH-BAYEXPRESS", "BayExpress", "باي إكسبرس", "BayExpress (legal entity unconfirmed)", "GRP-BAYEXPRESS", "Private (Bahrain, unconfirmed)", ["food_delivery", "loyalty_cashback"], PlatformStatus.LIVE.value, True, dt_2022, dt_now, "Observed", "Homepage-observed demo delivery (BayExpress Zoom) and loyalty cashback (BayExpress Credit); legal entity unconfirmed"),
        ("PLAT-BH-CORALRUNNER", "CoralRunner", "كورال رنر", "DuneDash Group (76.56% Synthetic Stake)", "GRP-DUNEGROUP", "Subsidiary (RDX Demo)", ["food_delivery", "q_commerce"], PlatformStatus.PILOT_PENDING.value, False, dt_2026_feb, dt_now, "Verified Announced", "Linked to GRP-DUNEGROUP; Feb 2026 demo expansion announced for Bahrain"),
        ("PLAT-BH-OASISEDGE", "OasisEdge", "أواسيس إيدج", "GlobalFetch Corp. (Demo)", "GRP-GLOBALFETCH", "Subsidiary (Demo)", ["food_delivery"], PlatformStatus.NOT_LIVE_IN_BAHRAIN.value, False, dt_2026_feb, dt_now, "Observed", "No Bahrain operations found in synthetic demo sources checked as of 2026-12-19"),
        ("PLAT-BH-GULFCART", "GulfCart", "جلف كارت", "SwiftBite Holdings plc (Demo)", "GRP-SWIFTHOLDINGS", "Subsidiary (Demo)", ["food_delivery"], PlatformStatus.EXITED.value, False, dt_pre2020, dt_now, "Observed", "Exited Bahrain in synthetic demo fixture to focus on regional core market"),
    ]
    for pid, name, name_ar, parent, grp, lst, verts, st, mvp, f_ev, l_ev, v_st, notes in platforms:
        _upsert(
            db, Platform, "platform_id", pid,
            name=name, name_ar=name_ar, parent_company=parent, parent_group_id=grp,
            listing_status=lst, country_code="BH", verticals_json=verts,
            status=st, in_mvp_probes=mvp, first_evidence_at=f_ev,
            last_evidence_at=l_ev, verification_status=v_st, notes=notes,
        )

    _upsert(db, PlatformRegistryEvent, "event_id", "PRE-PEARLDROP-2026", platform_id="PLAT-BH-PEARLDROP", previous_status="ANNOUNCED", new_status="LIVE", summary_en="PearlDrop officially launched food delivery in the synthetic Bahrain demo on January 5, 2026.", summary_ar="أطلقت منصة بيرل دروب عمليات توصيل الطعام في العرض الافتراضي بتاريخ 5 يناير 2026.", evidence_id=ev_prd_launch.evidence_id, event_date=dt_2026_jan)
    _upsert(db, PlatformRegistryEvent, "event_id", "PRE-CORALRUNNER-2026", platform_id="PLAT-BH-CORALRUNNER", previous_status=None, new_status="PILOT_PENDING", summary_en="DuneDash Group announced CoralRunner expansion to Bahrain in the demo fixture; linked under GRP-DUNEGROUP.", summary_ar="أعلنت مجموعة ديون داش عن توسع كورال رنر في البيانات الافتراضية ضمن GRP-DUNEGROUP.", evidence_id=ev_crl_ann.evidence_id, event_date=dt_2026_feb)
    _upsert(db, PlatformRegistryEvent, "event_id", "PRE-OASISEDGE-2026", platform_id="PLAT-BH-OASISEDGE", previous_status=None, new_status="NOT_LIVE_IN_BAHRAIN", summary_en="No Bahrain operations found in synthetic demo sources checked as of 2026-12-19.", summary_ar="لم تُرصد عمليات لمنصة أواسيس إيدج في البحرين ضمن المصادر الافتراضية حتى 2026-12-19.", evidence_id=ev_oas_bh.evidence_id, event_date=dt_now)

    _upsert(db, SubscriptionPlan, "plan_id", "SUB-SWIFTBITE-PLUS", platform_id="PLAT-BH-SWIFTBITE", plan_name="SwiftBite Plus", monthly_price_bhd=None, benefits_summary="Observed free-delivery subscription tier and Plus Day offers in synthetic demo fixture; exact penetration percentage unverified.", eligibility_notes="Exact monthly BHD tier pending live SAR-020/021 verification.", trial_offer="Promotional trial offers periodically available (Demo)", information_class=InformationClass.OBSERVED.value, evidence_id=ev_swb_plus_ad.evidence_id)

    programs = [
        ("PRG-PEARLDROP-FOUNDING", "PLAT-BH-PEARLDROP", "COMMISSION_RELIEF", "PearlDrop Founding Vendor Program (Demo)", "برنامج الشركاء المؤسسين من بيرل دروب (افتراضي)", "Trade-press observed demo onboarding incentives; exact commission terms unverified.", "Launch restaurant & SME partners (Demo)", date(2026, 1, 5), None, InformationClass.OBSERVED.value, ev_prd_sme.evidence_id),
        ("PRG-PEARLDROP-SME-APR26", "PLAT-BH-PEARLDROP", "COMMISSION_RELIEF", "PearlDrop SME Commission Relief Window (<=5 Locations)", "نافذة تخفيض عمولة بيرل دروب للمنشآت الصغيرة والمتوسطة", "Temporary SME commission reduction reported in demo press for qualifying small merchants (<=5 physical outlets); exact percentage unverified.", "SME partners with <=5 branches (Demo)", date(2026, 4, 6), date(2026, 5, 5), InformationClass.OBSERVED.value, ev_prd_sme.evidence_id),
        ("PRG-PEARLDROP-CRESCENT", "PLAT-BH-PEARLDROP", "PAYMENT_PARTNERSHIP", "Crescent Gulf Bank x PearlDrop Visa Launch Offer (Demo)", "عرض بنك الهلال × بيرل دروب لبطاقات فيزا (افتراضي)", "Synthetic demo offer: Crescent Gulf Bank Visa Credit and Prepaid cardholders receive up to 99% off capped at BD 3 via PearlDrop Wallet on orders above BD 3 (Jan-Feb 2026).", "Crescent Gulf Bank Visa cardholders (Demo)", date(2026, 1, 5), date(2026, 2, 28), InformationClass.VERIFIED.value, ev_prd_crescent.evidence_id),
        ("PRG-PEARLDROP-FLEET", "PLAT-BH-PEARLDROP", "FLEET_GUARANTEE", "PearlDrop Launch Fleet Support (Demo)", "دعم أساطيل التوصيل عند إطلاق بيرل دروب (افتراضي)", "Observed demo launch fleet support; exact BHD monthly guarantee figures unverified.", "Contracted delivery fleet partners (Demo)", date(2026, 1, 5), None, InformationClass.OBSERVED.value, ev_prd_sme.evidence_id),
    ]
    for pid, plat_id, cat, t_en, t_ar, terms, elig, sd, ed, ic, evid in programs:
        _upsert(db, MerchantProgram, "program_id", pid, platform_id=plat_id, category=cat, title_en=t_en, title_ar=t_ar, terms_summary=terms, eligibility=elig, start_date=sd, end_date=ed, information_class=ic, evidence_id=evid)

    disclosures = [
        ("DISC-SWB-Q226-GMV", "PLAT-BH-SWIFTBITE", "GDX", "Q2 2026", ScopeLevel.GROUP.value, False, "Group GMV (Demo)", "USD 2.9B (+11% YoY nominal / +12% CC)", "Synthetic group total across regional markets — NOT Bahrain standalone.", ev_swb_q2.evidence_id),
        ("DISC-SWB-Q226-GCC", "PLAT-BH-SWIFTBITE", "GDX", "Q2 2026", ScopeLevel.GCC_REGION.value, False, "GCC Regional GMV (Demo)", "USD 2.3B (~78% of Group GMV)", "Synthetic GCC aggregate only; Bahrain standalone not broken out.", ev_swb_q2.evidence_id),
        ("DISC-SWB-Q326-GMV", "PLAT-BH-SWIFTBITE", "GDX", "Q3 2026", ScopeLevel.GROUP.value, False, "Group GMV (Demo)", "USD 3.0B (+16% YoY nominal / +17% CC)", "Synthetic group total across regional markets — NOT Bahrain standalone.", ev_swb_q3.evidence_id),
        ("DISC-SWB-Q326-GCC", "PLAT-BH-SWIFTBITE", "GDX", "Q3 2026", ScopeLevel.GCC_REGION.value, False, "GCC Regional GMV (Demo)", "USD 2.3B (+9% YoY, 75% of Group GMV)", "Synthetic GCC aggregate ceiling only; Bahrain not broken out individually.", ev_swb_q3.evidence_id),
        ("DISC-DND-CRL-ACQ", "PLAT-BH-DUNEDASH", "RDX", "2026", ScopeLevel.GROUP.value, False, "CoralRunner Majority Acquisition Stake (Demo)", "76.56% equity stake", "Synthetic group M&A disclosure; Bahrain standalone metrics not disclosed.", ev_dnd_acq.evidence_id),
    ]
    for did, plat_id, ex, per, scp, br, mn, mv, cav, evid in disclosures:
        _upsert(db, CorporateDisclosure, "disclosure_id", did, platform_id=plat_id, exchange=ex, period_label=per, scope_level=scp, bahrain_broken_out=br, metric_name=mn, metric_value=mv, scope_caveat=cav, evidence_id=evid)

    _upsert(db, RegulatoryEvent, "reg_id", "REG-DEMO-CAP-2026", country_code="DEMO-GCC", authority="Illustrative GCC Regulator (Demo)", instrument_ref="Illustrative Delivery Cap Decision No. 109/2026 (Synthetic)", status="ENACTED", summary_en="Synthetic demo scenario: Issued 2026-07-08, gazette 2026-07-13, effective 2026-09-01 (Art. 7: 17% all-in commission / 10% self-delivery, 1.000 regional-unit delivery cap). On 2026-09-27 the demo court annulled Art. 15 penalties while leaving caps in force; SwiftBite Q3 2026 demo release (2026-11-13) noted appeal and continued compliance. TODO(counsel).", summary_ar="سيناريو افتراضي: صدر القرار التنظيمي 109/2026 بتاريخ 2026-07-08 ونُشر 2026-07-13 وسرى 2026-09-01؛ وألغت المحكمة المادة 15 في 2026-09-27 مع إبقاء السقوف نافذة، وأفصحت سويفت بايت في 2026-11-13 عن الاستئناف والالتزام (TODO(counsel)).", published_date=date(2026, 7, 13), evidence_id=ev_reg_demo_109.evidence_id)
    _upsert(db, RegulatoryEvent, "reg_id", "REG-BH-CAP-STATUS", country_code="BH", authority="Bahrain Regulatory Watch (Pending)", instrument_ref="ISIC 4791 / Bahrain Delivery Commission Status (Unverified)", status="UNVERIFIED_PENDING_COUNSEL", summary_en="No applicable delivery-commission cap was verified from primary Bahrain legislation in this showcase prototype. TODO(counsel): confirm Bahrain ISIC 4791 regulatory status.", summary_ar="لم يتم التحقق من وجود سقف قانوني لعمولات التوصيل من التشريعات البحرينية الأولية ضمن هذا النموذج التجريبي (TODO(counsel)).", published_date=date(2026, 12, 19), evidence_id=ev_reg_bh_cap.evidence_id)

    _upsert(db, EventCalendar, "event_id", "EVT-RAMADAN-1448", country_code="BH", event_type="RAMADAN", name_en="Ramadan 1448 AH (Projected)", name_ar="شهر رمضان المبارك ١٤٤٨ هـ (تقدير فلكي)", start_date=date(2027, 2, 8), end_date=date(2027, 3, 8), slot_regime_override="RAMADAN", is_projected=True, notes="Pending official Bahrain moon sighting; replaces standard slots with Iftar & Suhoor windows.")
    _upsert(db, EventCalendar, "event_id", "EVT-EID-1448", country_code="BH", event_type="EID", name_en="Eid al-Fitr 1448 AH (Projected)", name_ar="عيد الفطر المبارك ١٤٤٨ هـ", start_date=date(2027, 3, 9), end_date=date(2027, 3, 11), slot_regime_override=None, is_projected=True, notes="High weekend/holiday promo variance marker.")
    _upsert(db, EventCalendar, "event_id", "EVT-SHOCK-2026", country_code="BH", event_type="SHOCK", name_en="2026 Demo Disruption & PearlDrop SME Relief", name_ar="أحداث افتراضية 2026 وبرنامج تخفيف بيرل دروب", start_date=date(2026, 4, 6), end_date=date(2026, 5, 5), slot_regime_override=None, is_projected=False, notes="Marks SME commission cut context for synthetic trend annotations.")

    _upsert(db, Promotion, "promo_id", "PROMO-PEARLDROP-CRESCENT", platform_id="PLAT-BH-PEARLDROP", title_en="Crescent Gulf Bank Visa Credit & Prepaid Launch Discounts (Demo)", title_ar="عروض بنك الهلال فيزا الائتمانية ومسبقة الدفع مع بيرل دروب (افتراضي)", promo_type="BANK_PARTNERSHIP", discount_value_text="Up to 99% off capped at BD 3 (orders > BD 3)", funding_source="UNDISCLOSED", start_date=date(2026, 1, 5), end_date=date(2026, 2, 28), information_class=InformationClass.VERIFIED.value, evidence_id=ev_prd_crescent.evidence_id)
    _upsert(db, Promotion, "promo_id", "PROMO-SWIFTBITE-PLUSDAY", platform_id="PLAT-BH-SWIFTBITE", title_en="SwiftBite Plus Subscriber Ecosystem & Plus Day Offers (Demo)", title_ar="منظومة سويفت بايت بلس وعروض يوم المشترك (افتراضي)", promo_type="SUBSCRIPTION_PROMO", discount_value_text="Observed subscriber offers (exact penetration unverified)", funding_source="UNDISCLOSED", start_date=date(2026, 1, 1), end_date=None, information_class=InformationClass.OBSERVED.value, evidence_id=ev_swb_plus_ad.evidence_id)


def seed_measurement_design(db: Session) -> None:
    """Seed the 10 fixed Bahrain probes, 7 standard/Ramadan slots, and 7 MVP baskets."""
    probes = [
        ("PRB-BH-01", "Manama CBD / Diplomatic Area", "المنامة - المنطقة الدبلوماسية", "CAPITAL", 317, "Bahrain Financial Harbour / Diplomatic Area Plaza", "HIGH_DENSITY", 26.2361, 50.5756),
        ("PRB-BH-02", "Seef District", "ضاحية السيف", "CAPITAL", 428, "Seef Mall / City Centre Bahrain Commercial Hub", "HIGH_DENSITY", 26.2335, 50.5378),
        ("PRB-BH-03", "Juffair", "الجفير", "CAPITAL", 340, "Juffair Dining Strip commercial zone", "HIGH_DENSITY", 26.2138, 50.6063),
        ("PRB-BH-04", "Adliya (Block 338)", "العدلية - مجمع 338", "CAPITAL", 338, "Adliya Block 338 Commercial Dining Plaza", "HIGH_DENSITY", 26.2165, 50.5831),
        ("PRB-BH-05", "Muharraq / Busaiteen", "المحرق / البسيتين", "MUHARRAQ", 228, "Muharraq & Busaiteen Commercial Waterfront", "HIGH_DENSITY", 26.2711, 50.6094),
        ("PRB-BH-06", "East Riffa (Bu Kuwarah)", "الرفاع الشرقي - بوكوارة", "SOUTHERN", 905, "Bu Kuwarah Commercial Street Strip", "HIGH_DENSITY", 26.1306, 50.5733),
        ("PRB-BH-07", "Isa Town", "مدينة عيسى", "SOUTHERN", 801, "Isa Town Mall / Educational Hub Commercial Gate", "HIGH_DENSITY", 26.1736, 50.5478),
        ("PRB-BH-08", "Saar", "سار", "NORTHERN", 525, "Saar Mall / Boutique Commercial Hub", "HIGH_DENSITY", 26.1912, 50.4856),
        ("PRB-BH-09", "Sitra (Control)", "سترة (نقطة مقارنة)", "CAPITAL", 602, "Sitra Commercial Entrance", "CONTROL", 26.1547, 50.6206),
        ("PRB-BH-10", "Zallaq / UoB Corridor (Control)", "الزلاق / محور الجامعة (نقطة مقارنة)", "SOUTHERN", 1054, "Zallaq Coast / University Commercial Gate", "CONTROL", 26.0468, 50.4919),
    ]
    for pid, en, ar, gov, blk, lm, tier, lat, lon in probes:
        _upsert(db, Probe, "probe_id", pid, country_code="BH", area_name_en=en, area_name_ar=ar, governorate=gov, block_no=blk, landmark_anchor=lm, density_tier=tier, latitude=lat, longitude=lon, is_active=True, active_from=date(2026, 12, 12))

    slots = [
        ("SLOT-WD-LUNCH", "STANDARD", "Weekday Lunch", "غداء أيام العمل", "Sun-Thu", "12:30", "Office & commercial district peak"),
        ("SLOT-WD-DINNER", "STANDARD", "Weekday Dinner", "عشاء أيام العمل", "Sun-Thu", "20:00", "Primary evening demand peak"),
        ("SLOT-WE-DINNER", "STANDARD", "Weekend Dinner", "عشاء عطلة نهاية الأسبوع", "Fri-Sat", "20:00", "Bahrain weekend peak"),
        ("SLOT-LATE-NIGHT", "STANDARD", "Late Night", "منتصف الليل", "Daily", "23:30", "Late operating hours & surcharges"),
        ("SLOT-RAM-IFTAR", "RAMADAN", "Ramadan Iftar Peak", "ذروة الإفطار", "Ramadan Daily", "17:45", "Pre-Iftar delivery surge"),
        ("SLOT-RAM-NIGHT", "RAMADAN", "Ramadan Late Evening", "سهرة رمضان", "Ramadan Daily", "21:30", "Post-Taraweeh coffee & dining"),
        ("SLOT-RAM-SUHOOR", "RAMADAN", "Ramadan Suhoor", "ذروة السحور", "Ramadan Daily", "02:00", "Late-night Suhoor demand"),
    ]
    for sid, reg, en, ar, days, tm, rat in slots:
        _upsert(db, TimeSlot, "slot_id", sid, regime=reg, name_en=en, name_ar=ar, days_spec=days, local_time_ast=tm, rationale=rat)

    baskets = [
        ("BSK-SR-BURGER-1", "SAME_RESTAURANT", "Burgers", "Same-Chain Single Cheeseburger Meal", "وجبة تشيز برجر كلاسيك (نفس السلسلة)", ["Harbor Burger", "Seaside Smash"], "1x Flagship Single Cheeseburger + 1x Regular Fries + 1x Soft Drink"),
        ("BSK-SR-BURGER-2", "SAME_RESTAURANT", "Burgers", "Same-Chain Signature Combo Meal", "وجبة برجر سيجنتشر كومبو (نفس السلسلة)", ["FlamePatty Burgers", "Harbor Burger"], "1x Signature Burger Combo (Regular) + Fries + Drink"),
        ("BSK-SR-COFFEE-1", "SAME_RESTAURANT", "Coffee", "Same-Chain 2x Medium Iced Lattes", "٢ آيس لاتيه وسط (نفس السلسلة)", ["RoastHouse Coffee", "Saffron Courtyard"], "2x Medium Iced Lattes (avoids artificial small-order fee distortion)"),
        ("BSK-CAT-BURGER-A", "CATEGORY", "Burgers", "Category Entry Single Beef Burger Meal", "سلة فئة: وجبة برجر لحم كلاسيك", [], "Comparable entry single beef cheeseburger + regular fries + soft drink"),
        ("BSK-CAT-BURGER-B", "CATEGORY", "Burgers", "Category Double Smash Burger Meal", "سلة فئة: وجبة دبل سماش برجر", [], "Comparable double-patty specialty burger meal (180g-250g class)"),
        ("BSK-CAT-COFFEE-A", "CATEGORY", "Coffee", "Category 2x Medium Iced Lattes", "سلة فئة: ٢ آيس لاتيه وسط", [], "Comparable 2x medium iced lattes across local/chain cafes"),
        ("BSK-CAT-COFFEE-B", "CATEGORY", "Coffee", "Category Hot Americano + Butter Croissant", "سلة فئة: أمريكانو ساخن + كرواسون زبدة", [], "Morning/lunch cafe pairing ticket benchmark"),
    ]
    for bid, btype, cat, en, ar, chains, spec in baskets:
        _upsert(db, Basket, "basket_id", bid, basket_type=btype, category=cat, name_en=en, name_ar=ar, candidate_chains_json=chains, specification=spec)
        _upsert(db, BasketItem, "item_id", f"{bid}-ITEM1", basket_id=bid, item_name_en=en, item_name_ar=ar, quantity=1, size_spec=spec[:80])


def seed_verified_signals(db: Session) -> None:
    """Seed evidence-linked Intelligence Signals derived from fictional showcase fixtures."""
    signals = [
        (
            "SIG-PEARLDROP-2026", "KIQ-05", "M19", "HIGH",
            "PearlDrop Bahrain Launch & Crescent Gulf Bank Visa Offer Active (Demo)",
            "إطلاق بيرل دروب في البحرين وعرض بنك الهلال لبطاقات فيزا (افتراضي)",
            "Synthetic demo fixture: PearlDrop launched food delivery in Bahrain on 2026-01-05 alongside a Crescent Gulf Bank Visa launch offer (up to 99% off capped at BD 3 via PearlDrop Wallet, Jan-Feb 2026).",
            "بيانات افتراضية: أُطلقت بيرل دروب في البحرين بتاريخ 5 يناير 2026 مع عرض إطلاق مشترك مع بنك الهلال.",
            "Synthetic launch and partner bank demo announcements under M19 monitoring.",
            "Would be disproved if Crescent Gulf Bank or PearlDrop published formal early termination notices.",
            InformationClass.VERIFIED.value, "High", ["EVID-VER-PRD-LAUNCH", "EVID-VER-PRD-CRESCENT"], 0.95,
        ),
        (
            "SIG-CORALRUNNER-GRP", "KIQ-09", "M19", "HIGH",
            "CoralRunner Expansion Linked to DuneDash Group (GRP-DUNEGROUP) — Bahrain Pilot Pending",
            "توسع كورال رنر مرتبط بمجموعة ديون داش (GRP-DUNEGROUP) — ترقب إطلاق البحرين",
            "DuneDash Group (76.56% synthetic stake in CoralRunner) announced plans in February 2026 to launch CoralRunner in Bahrain. Grouped under GRP-DUNEGROUP to prevent double-counting.",
            "أعلنت مجموعة ديون داش (نسبة 76.56% افتراضية في كورال رنر) في فبراير 2026 عن خطة إطلاق كورال رنر في البحرين لمنع الازدواجية.",
            "Synthetic corporate acquisition and expansion disclosures matched against platform registry.",
            "Would be disproved by a formal RDX cancellation of the Bahrain rollout or divestment of CoralRunner.",
            InformationClass.VERIFIED.value, "High", ["EVID-VER-DND-CRL-ACQ", "EVID-VER-CRL-BH-ANN"], 0.92,
        ),
        (
            "SIG-OASISEDGE-EXCL", "KIQ-09", "M19", "MEDIUM",
            "OasisEdge Status Observed: No Bahrain Operations Found (As of 2026-12-19)",
            "ملاحظة حالة أواسيس إيدج: لم تُرصد عمليات في البحرين حتى 2026-12-19",
            "No Bahrain operations were found in the synthetic demo sources checked as of 2026-12-19; GlobalFetch announced OasisEdge's regional demo exit on 2026-02-25 (ceased 2026-03-04). Excluded from Bahrain basket probes while retained under KIQ-09 watch.",
            "لم تُرصد عمليات لمنصة أواسيس إيدج في البحرين ضمن المصادر الافتراضية المفحوصة حتى 2026-12-19.",
            "Cross-checked oasisedge.demo.example country directory, GlobalFetch pullback notices, and demo digests.",
            "Would be disproved by an official GlobalFetch/OasisEdge Bahrain commercial launch announcement.",
            InformationClass.OBSERVED.value, "Medium", ["EVID-OBS-OAS-BH-SCOPE", "EVID-VER-OAS-REG-EXIT"], 0.88,
        ),
        (
            "SIG-DEMO-REG-CAP", "KIQ-02", "M19", "MEDIUM",
            "Illustrative GCC Cap Decision No. 109/2026 vs Unverified Bahrain Cap Status (TODO(counsel))",
            "سيناريو القرار التنظيمي 109/2026 مقابل حالة البحرين غير المتحققة (TODO(counsel))",
            "Synthetic scenario: Illustrative GCC Delivery Cap Decision No. 109/2026 (issued 2026-07-08, gazette 2026-07-13, effective 2026-09-01) capped commissions at 17% all-in (10% self-delivery) and delivery fees at 1.000 regional unit; the demo court annulled Article 15 penalties on 2026-09-27 while leaving caps in force, and SwiftBite's Q3 2026 demo disclosure (2026-11-13) noted appeal and continued compliance. Bahrain commission-cap status remains Unverified pending counsel review (TODO(counsel)).",
            "سيناريو افتراضي للقرار التنظيمي 109/2026 (نُشر 2026-07-13 وسرى 2026-09-01) وإلغاء المادة 15 في 2026-09-27 مع استئناف سويفت بايت (2026-11-13)، فيما تبقى حالة البحرين غير متحققة بانتظار المراجعة القانونية (TODO(counsel)).",
            "Synthetic regulatory timeline compared against unverified Bahrain cap status.",
            "Would change upon legal counsel confirmation of Bahrain ISIC 4791 rules or final appellate ruling.",
            InformationClass.OBSERVED.value, "Medium", ["EVID-VER-REG-DEMO-109", "EVID-VER-REG-DEMO-ART15", "EVID-VER-REG-DEMO-APPEAL", "EVID-UNV-REG-BH-CAP"], 0.85,
        ),
    ]
    for sid, kid, mod, sev, ten, tar, sen, sar, why, dis, ic, conf, evids, nov in signals:
        _upsert(
            db, IntelligenceSignal, "signal_id", sid,
            kiq_id=kid, module_id=mod, severity=sev, title_en=ten, title_ar=tar,
            summary_en=sen, summary_ar=sar, why_it_fired=why, what_would_disprove=dis,
            information_class=ic, confidence=conf, evidence_ids_json=evids, novelty_score=nov,
        )


def _add_observed_group_evidence(
    db: Session, eid: str, url: str, obs: str
) -> EvidenceRecord:
    return _upsert(
        db, EvidenceRecord, "evidence_id", eid,
        source_id="SRC-014", country_code="BH", source_url_or_ref=url,
        original_observation=obs,
        captured_at=datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc),
        collection_method="OBSERVED_DEMO_SITE_IDENTITY",
        extracted_content_json={
            "observation_scope": "public_site_identity_only",
            "supports_ownership_edge": False,
            "synthetic_demo": True,
        },
        reliability="B", credibility=2, admiralty_code="B2",
        confidence="Medium", information_class=InformationClass.OBSERVED.value,
        verification_status="Observed", related_entity_ids_json=[],
    )


def seed_bahrain_groups_and_ownership(db: Session) -> None:
    """Seed fictional Bahrain restaurant groups, unverified CR companies, and probable ownership edges."""
    group_evidences = [
        ("EVID-OBS-GRP-CRESCENT", "https://crescentgroup.demo.example", "Synthetic demo brand website observed for Crescent Hospitality Group; CR and legal ownership unverified."),
        ("EVID-OBS-GRP-HARBOR", "https://harborburger.demo.example", "Synthetic demo brand website observed for Harbor Burger Co.; CR and legal ownership unverified."),
        ("EVID-OBS-GRP-MARINA", "https://marinadining.demo.example", "Synthetic demo brand website observed for Marina Retail Dining; CR and legal ownership unverified."),
        ("EVID-OBS-GRP-PEARLQSR", "https://pearlqsr.demo.example", "Synthetic demo brand website observed for Pearl QSR Holdings; CR and legal ownership unverified."),
        ("EVID-OBS-GRP-CLOUDFORK", "https://cloudfork.demo.example", "Synthetic demo brand website observed for CloudFork Kitchens; CR and legal ownership unverified."),
    ]
    for eid, url, obs in group_evidences:
        _add_observed_group_evidence(db, eid, url, obs)

    groups = [
        ("RGRP-CRESCENT", "Crescent Hospitality Group", "مجموعة الهلال للضيافة"),
        ("RGRP-HARBOR", "Harbor Burger Co.", "شركة هاربور برجر"),
        ("RGRP-MARINA", "Marina Retail Dining (Demo)", "مارينا للمطاعم"),
        ("RGRP-PEARLQSR", "Pearl QSR Holdings (Demo)", "بيرل للمطاعم السريعة"),
        ("RGRP-CLOUDFORK", "CloudFork Kitchens (Demo)", "كلاود فورك للمطابخ السحابية"),
    ]
    for gid, en, ar in groups:
        _upsert(db, RestaurantGroup, "group_id", gid, name_en=en, name_ar=ar, country_code="BH")

    pending_status = "Unverified - CR lookup pending"
    companies = [
        ("COMP-CRESCENT", "RGRP-CRESCENT", "Crescent Hospitality Group (legal name unconfirmed)", "مجموعة الهلال للضيافة", "BH-CR-PENDING-LOOKUP-1", pending_status),
        ("COMP-HARBOR", "RGRP-HARBOR", "Harbor Burger Co. (legal name unconfirmed)", "شركة هاربور برجر", "BH-CR-PENDING-LOOKUP-2", pending_status),
        ("COMP-MARINA", "RGRP-MARINA", "Marina Retail Dining (legal name unconfirmed)", "مارينا للمطاعم", "BH-CR-PENDING-LOOKUP-3", pending_status),
        ("COMP-PEARLQSR", "RGRP-PEARLQSR", "Pearl QSR Holdings (legal name unconfirmed)", "بيرل للمطاعم السريعة", "BH-CR-PENDING-LOOKUP-4", pending_status),
        ("COMP-CLOUDFORK", "RGRP-CLOUDFORK", "CloudFork Kitchens (legal name unconfirmed)", "كلاود فورك للمطابخ السحابية", "BH-CR-PENDING-LOOKUP-5", pending_status),
    ]
    for cid, gid, en, ar, cr, st in companies:
        _upsert(db, Company, "company_id", cid, group_id=gid, legal_name_en=en, legal_name_ar=ar, sijilat_cr_no=cr, cr_status=st)

    brands = [
        ("BRD-CRESCENTGRILL", "COMP-CRESCENT", "Crescent Grill", "مشويات الهلال", "crescent grill", "مشويات الهلال", "Arabic Cuisine"),
        ("BRD-SAFFRONCOURTYARD", "COMP-CRESCENT", "Saffron Courtyard", "ساحة الزعفران", "saffron courtyard", "ساحه الزعفران", "Cafes"),
        ("BRD-MANAMABISTRO", "COMP-CRESCENT", "Manama Spice Cafe", "مقهى بهارات المنامة", "manama spice cafe", "مقهى بهارات المنامه", "Traditional Bahraini Food"),
        ("BRD-FORNOBAY", "COMP-CRESCENT", "Forno Bay", "فورنو باي", "forno bay", "فورنو باي", "Pizza"),
        ("BRD-HARBORBURGER", "COMP-HARBOR", "Harbor Burger", "هاربور برجر", "harbor burger", "هاربور برجر", "Burgers"),
        ("BRD-COCOABAY", "COMP-HARBOR", "Cocoa Bay Patisserie", "كوكو باي", "cocoa bay patisserie", "كوكو باي", "Cafes"),
        ("BRD-CRISPYCOVE", "COMP-HARBOR", "Crispy Cove Chicken", "كريسبي كوف", "crispy cove chicken", "كريسبي كوف", "Fried Chicken"),
        ("BRD-ROASTHOUSE", "COMP-MARINA", "RoastHouse Coffee", "روست هاوس كوفي", "roasthouse coffee", "روست هاوس كوفي", "Coffee"),
        ("BRD-SEASIDESMASH", "COMP-MARINA", "Seaside Smash", "سيسايد سماش", "seaside smash", "سيسايد سماش", "Burgers"),
        ("BRD-GOLDENCRISP", "COMP-PEARLQSR", "Golden Crisp", "جولدن كريسپ", "golden crisp", "جولدن كريسپ", "Fried Chicken"),
        ("BRD-FLAMEPATTY", "COMP-PEARLQSR", "FlamePatty Burgers", "فليم باتي", "flamepatty burgers", "فليم باتي", "Burgers"),
        ("BRD-CEDARWRAPS", "COMP-CLOUDFORK", "Cedar Wraps (CloudFork Hub)", "لفائف الأرز", "cedar wraps cloudfork hub", "لفائف الارز", "Cloud Kitchens"),
        ("BRD-GRILLCLOUD", "COMP-CLOUDFORK", "GrillCloud (CloudFork Hub)", "جريل كلاود", "grillcloud cloudfork hub", "جريل كلاود", "Cloud Kitchens"),
    ]
    for bid, cid, en, ar, nen, nar, cat in brands:
        _upsert(db, RestaurantBrand, "brand_id", bid, company_id=cid, name_en=en, name_ar=ar, normalized_en=nen, normalized_ar=nar, primary_category=cat)

    # All seeded edges are Probable pending authoritative CR / filing A1 non-homepage evidence
    rels = [
        ("OREL-CRESCENT-1", "Company", "COMP-CRESCENT", "Brand", "BRD-CRESCENTGRILL", "OWNS", OwnershipStatus.PROBABLE.value, 0.75, "EVID-OBS-GRP-CRESCENT"),
        ("OREL-CRESCENT-2", "Company", "COMP-CRESCENT", "Brand", "BRD-MANAMABISTRO", "OWNS", OwnershipStatus.PROBABLE.value, 0.75, "EVID-OBS-GRP-CRESCENT"),
        ("OREL-HARBOR-1", "Company", "COMP-HARBOR", "Brand", "BRD-HARBORBURGER", "OWNS", OwnershipStatus.PROBABLE.value, 0.75, "EVID-OBS-GRP-HARBOR"),
        ("OREL-HARBOR-2", "Company", "COMP-HARBOR", "Brand", "BRD-COCOABAY", "OWNS", OwnershipStatus.PROBABLE.value, 0.75, "EVID-OBS-GRP-HARBOR"),
        ("OREL-CLOUDFORK-1", "Company", "COMP-CLOUDFORK", "Brand", "BRD-CEDARWRAPS", "OPERATES", OwnershipStatus.PROBABLE.value, 0.75, "EVID-OBS-GRP-CLOUDFORK"),
        ("OREL-CLOUDFORK-2", "Company", "COMP-CLOUDFORK", "Brand", "BRD-GRILLCLOUD", "OPERATES", OwnershipStatus.PROBABLE.value, 0.75, "EVID-OBS-GRP-CLOUDFORK"),
    ]
    for rid, pt, pid, ct, cid, rtype, vst, cscore, evid in rels:
        upsert_ownership_relationship(
            db,
            rel_id=rid,
            parent_type=pt,
            parent_id=pid,
            child_type=ct,
            child_id=cid,
            relationship_type=rtype,
            verification_status=vst,
            confidence_score=cscore,
            evidence_id=evid,
        )


def seed_social_ad_examples(db: Session) -> None:
    """Seed fictional demo announcements as M07 SocialAdCreative examples (zero fake spend)."""
    ads = [
        (
            "AD-PEARLDROP-CRESCENT-2026",
            "PLAT-BH-PEARLDROP",
            "OFFICIAL_ANNOUNCEMENT",
            "PearlDrop Bahrain x Crescent Gulf Bank (Demo)",
            "Synthetic demo: Crescent Gulf Bank Visa Credit & Prepaid launch discounts on PearlDrop Bahrain.",
            "عرض افتراضي: خصومات إطلاق بنك الهلال فيزا على بيرل دروب في البحرين.",
            "BANK_PARTNERSHIP",
            None,
            "UNDISCLOSED",
            date(2026, 1, 5),
            None,
            InformationClass.VERIFIED.value,
            "EVID-VER-PRD-CRESCENT",
        ),
        (
            "AD-SWIFTBITE-PLUS-2026",
            "PLAT-BH-SWIFTBITE",
            "OFFICIAL_ANNOUNCEMENT",
            "SwiftBite Bahrain (Demo)",
            "Synthetic demo: SwiftBite Plus subscriber free delivery benefits above minimum spend and Plus Day offers.",
            "عرض افتراضي: مزايا التوصيل المجاني لمشتركي سويفت بايت بلس وعروض يوم المشترك.",
            "SUBSCRIPTION_PROMO",
            None,
            "UNDISCLOSED",
            date(2026, 1, 1),
            None,
            InformationClass.OBSERVED.value,
            "EVID-OBS-SWB-PLUS-AD",
        ),
        (
            "AD-DUNEDASH-CORALRUNNER-2026",
            "PLAT-BH-DUNEDASH",
            "OFFICIAL_ANNOUNCEMENT",
            "DuneDash Group / GRP-DUNEGROUP (Demo)",
            "Synthetic demo: DuneDash Bahrain live ordering app and announced CoralRunner group expansion.",
            "إفصاح افتراضي: تطبيق ديون داش وإعلان توسع كورال رنر ضمن مجموعة ديون داش.",
            "GENERAL_OFFER",
            None,
            "UNDISCLOSED",
            date(2026, 2, 15),
            None,
            InformationClass.VERIFIED.value,
            "EVID-VER-CRL-BH-ANN",
        ),
    ]
    for ad_id, plat_id, lib, adv, txt_en, txt_ar, ptype, pcode, fund, sd, ed, ic, evid in ads:
        _upsert(
            db, SocialAdCreative, "ad_id", ad_id,
            country_code="BH", platform_id=plat_id, source_library=lib, advertiser_name=adv,
            creative_text_en=txt_en, creative_text_ar=txt_ar, detected_promo_type=ptype,
            detected_promo_code=pcode, funding_source=fund,
            budget_disclosed=False, impressions_disclosed=False, targeting_disclosed=False,
            started_at=sd, ended_at=ed, is_active=True,
            information_class=ic, evidence_id=evid,
        )


def seed_showcase_demo_data(mdb: Session, cdb: Session) -> dict[str, int]:
    """Idempotently populate rich, clearly-labelled SYNTHETIC SHOWCASE data for local UI demos.

    Called ONLY from run_bootstrap() (never from hermetic unit-test db_sessions fixture).
    Preserves all SAR gates (0 APPROVED_FOR_PROD) and marks basket observations is_sandbox=True.
    """
    ev_branches = _upsert(
        mdb, EvidenceRecord, "evidence_id", "EVID-OBS-DEMO-BRANCHES",
        source_id="SRC-007", country_code="BH", source_url_or_ref="demo://showcase/branches",
        original_observation="Synthetic showcase fixture: 24 fictional restaurant branches across 4 Bahrain governorates for map, coverage, and graph demos.",
        captured_at=datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc),
        collection_method="SYNTHETIC_SHOWCASE_DEMO",
        extracted_content_json={"synthetic_demo": True, "branch_count": 24, "supports_ownership_edge": False},
        reliability="B", credibility=2, admiralty_code="B2",
        confidence="Medium", information_class=InformationClass.OBSERVED.value,
        verification_status="Observed", related_entity_ids_json=[],
    )

    branch_specs = [
        ("REST-DEMO-01", "BRD-CRESCENTGRILL", "BR-DEMO-01", "Crescent Grill Manama", "مشويات الهلال - المنامة", "CAPITAL", 317, 26.2368, 50.5762, False),
        ("REST-DEMO-01", "BRD-CRESCENTGRILL", "BR-DEMO-02", "Crescent Grill Seef", "مشويات الهلال - السيف", "CAPITAL", 428, 26.2342, 50.5389, False),
        ("REST-DEMO-01", "BRD-CRESCENTGRILL", "BR-DEMO-03", "Crescent Grill Riffa", "مشويات الهلال - الرفاع", "SOUTHERN", 905, 26.1312, 50.5741, False),
        ("REST-DEMO-02", "BRD-SAFFRONCOURTYARD", "BR-DEMO-04", "Saffron Courtyard Adliya", "ساحة الزعفران - العدلية", "CAPITAL", 338, 26.2171, 50.5838, False),
        ("REST-DEMO-02", "BRD-SAFFRONCOURTYARD", "BR-DEMO-05", "Saffron Courtyard Saar", "ساحة الزعفران - سار", "NORTHERN", 525, 26.1918, 50.4864, False),
        ("REST-DEMO-03", "BRD-MANAMABISTRO", "BR-DEMO-06", "Manama Spice Cafe CBD", "مقهى بهارات المنامة - الوسط", "CAPITAL", 317, 26.2354, 50.5748, False),
        ("REST-DEMO-03", "BRD-MANAMABISTRO", "BR-DEMO-07", "Manama Spice Cafe Muharraq", "مقهى بهارات المنامة - المحرق", "MUHARRAQ", 228, 26.2719, 50.6102, False),
        ("REST-DEMO-04", "BRD-FORNOBAY", "BR-DEMO-08", "Forno Bay Juffair", "فورنو باي - الجفير", "CAPITAL", 340, 26.2145, 50.6071, False),
        ("REST-DEMO-04", "BRD-FORNOBAY", "BR-DEMO-09", "Forno Bay Seef", "فورنو باي - السيف", "CAPITAL", 428, 26.2329, 50.5369, False),
        ("REST-DEMO-05", "BRD-HARBORBURGER", "BR-DEMO-10", "Harbor Burger Seef", "هاربور برجر - السيف", "CAPITAL", 428, 26.2339, 50.5382, False),
        ("REST-DEMO-05", "BRD-HARBORBURGER", "BR-DEMO-11", "Harbor Burger Juffair", "هاربور برجر - الجفير", "CAPITAL", 340, 26.2133, 50.6054, False),
        ("REST-DEMO-05", "BRD-HARBORBURGER", "BR-DEMO-12", "Harbor Burger Muharraq", "هاربور برجر - المحرق", "MUHARRAQ", 228, 26.2704, 50.6085, False),
        ("REST-DEMO-06", "BRD-COCOABAY", "BR-DEMO-13", "Cocoa Bay Adliya", "كوكو باي - العدلية", "CAPITAL", 338, 26.2159, 50.5824, False),
        ("REST-DEMO-06", "BRD-COCOABAY", "BR-DEMO-14", "Cocoa Bay Isa Town", "كوكو باي - مدينة عيسى", "SOUTHERN", 801, 26.1744, 50.5486, False),
        ("REST-DEMO-07", "BRD-CRISPYCOVE", "BR-DEMO-15", "Crispy Cove Isa Town", "كريسبي كوف - مدينة عيسى", "SOUTHERN", 801, 26.1728, 50.5469, False),
        ("REST-DEMO-07", "BRD-CRISPYCOVE", "BR-DEMO-16", "Crispy Cove Sitra", "كريسبي كوف - سترة", "CAPITAL", 602, 26.1553, 50.6213, False),
        ("REST-DEMO-08", "BRD-ROASTHOUSE", "BR-DEMO-17", "RoastHouse Seef", "روست هاوس - السيف", "CAPITAL", 428, 26.2348, 50.5372, False),
        ("REST-DEMO-08", "BRD-ROASTHOUSE", "BR-DEMO-18", "RoastHouse Saar", "روست هاوس - سار", "NORTHERN", 525, 26.1905, 50.4847, False),
        ("REST-DEMO-09", "BRD-SEASIDESMASH", "BR-DEMO-19", "Seaside Smash Zallaq", "سيسايد سماش - الزلاق", "SOUTHERN", 1054, 26.0475, 50.4926, False),
        ("REST-DEMO-10", "BRD-GOLDENCRISP", "BR-DEMO-20", "Golden Crisp Riffa", "جولدن كريسپ - الرفاع", "SOUTHERN", 905, 26.1299, 50.5724, False),
        ("REST-DEMO-10", "BRD-GOLDENCRISP", "BR-DEMO-21", "Golden Crisp Muharraq", "جولدن كريسپ - المحرق", "MUHARRAQ", 228, 26.2725, 50.6079, False),
        ("REST-DEMO-11", "BRD-FLAMEPATTY", "BR-DEMO-22", "FlamePatty Juffair", "فليم باتي - الجفير", "CAPITAL", 340, 26.2151, 50.6068, False),
        ("REST-DEMO-12", "BRD-CEDARWRAPS", "BR-DEMO-23", "Cedar Wraps (CloudFork Hub)", "لفائف الأرز - مطبخ سحابي", "NORTHERN", 525, 26.1922, 50.4871, True),
        ("REST-DEMO-13", "BRD-GRILLCLOUD", "BR-DEMO-24", "GrillCloud (CloudFork Hub)", "جريل كلاود - مطبخ سحابي", "NORTHERN", 525, 26.1922, 50.4871, True),
    ]
    for rest_id, brand_id, br_id, en, ar, gov, blk, lat, lon, is_ck in branch_specs:
        _upsert(
            mdb, Restaurant, "restaurant_id", rest_id,
            brand_id=brand_id, country_code="BH", is_cloud_kitchen_brand=is_ck,
            source_id="SRC-007", evidence_id=ev_branches.evidence_id,
        )
        _upsert(
            mdb, RestaurantBranch, "branch_id", br_id,
            restaurant_id=rest_id, branch_name_en=en, branch_name_ar=ar,
            governorate=gov, block_no=blk, latitude=lat, longitude=lon,
            shared_kitchen_hub="CloudFork North Hub" if is_ck else None,
            external_source_key=f"DEMO-{br_id}",
            evidence_id=ev_branches.evidence_id,
        )

    # Synthetic sandbox basket observations across 4 fictional platforms, 4 probes, 2 slots, 3 baskets, 3 unpooled states
    obs_created = 0
    obs_ts = datetime(2026, 12, 19, 17, 0, tzinfo=timezone.utc)
    plat_pricing = {
        "PLAT-BH-SWIFTBITE": (Decimal("3.800"), Decimal("0.800"), Decimal("0.150"), Decimal("0.000")),
        "PLAT-BH-DUNEDASH": (Decimal("3.700"), Decimal("0.650"), Decimal("0.100"), Decimal("0.000")),
        "PLAT-BH-PEARLDROP": (Decimal("3.500"), Decimal("0.300"), Decimal("0.050"), Decimal("0.000")),
        "PLAT-BH-BAYEXPRESS": (Decimal("3.650"), Decimal("0.550"), Decimal("0.050"), Decimal("0.210")),
    }
    state_discount = {
        "existing_non_subscriber": (Decimal("0.000"), Decimal("1.0")),
        "subscriber": (Decimal("0.250"), Decimal("0.0")),
        "new_user": (Decimal("1.000"), Decimal("0.0")),
    }
    basket_base_delta = {
        "BSK-SR-BURGER-1": Decimal("0.000"),
        "BSK-SR-BURGER-2": Decimal("0.600"),
        "BSK-SR-COFFEE-1": Decimal("-0.400"),
    }
    probe_fee_delta = {
        "PRB-BH-01": Decimal("0.000"),
        "PRB-BH-02": Decimal("0.000"),
        "PRB-BH-03": Decimal("0.100"),
        "PRB-BH-04": Decimal("0.050"),
    }
    slot_fee_delta = {
        "SLOT-WD-DINNER": Decimal("0.000"),
        "SLOT-WD-LUNCH": Decimal("-0.050"),
    }

    for probe_id, p_delta in probe_fee_delta.items():
        for slot_id, s_delta in slot_fee_delta.items():
            for basket_id, b_delta in basket_base_delta.items():
                for c_state, (disc_val, deliv_mult) in state_discount.items():
                    for plat_id, (base_sub, base_deliv, svc_fee, cashback) in plat_pricing.items():
                        obs_id = f"OBS-DEMO-{probe_id[-2:]}-{slot_id.split('-')[-1][:1]}-{basket_id[-1]}-{c_state[:3].upper()}-{plat_id[-3:]}"
                        if mdb.get(BasketObservation, obs_id) is not None:
                            continue
                        sub = max(Decimal("1.500"), base_sub + b_delta)
                        deliv = max(Decimal("0.000"), (base_deliv + p_delta + s_delta) * deliv_mult)
                        totals = compute_basket_totals(
                            item_subtotal=sub,
                            item_discounts=disc_val,
                            delivery_fee=deliv,
                            service_fee=svc_fee,
                            small_order_fee=Decimal("0.000"),
                            cashback_earned_bhd=cashback,
                        )
                        ev_id = f"EVID-OBS-DEMO-{obs_id[9:]}"
                        _upsert(
                            mdb, EvidenceRecord, "evidence_id", ev_id,
                            source_id="SRC-021", country_code="BH",
                            source_url_or_ref=f"demo://basket/{probe_id}/{plat_id}/{slot_id}/{basket_id}/{c_state}",
                            original_observation=f"SYNTHETIC DEMO basket observation for {plat_id} at {probe_id} ({c_state}): total={totals['total_payable']} BHD.",
                            captured_at=obs_ts,
                            collection_method="SYNTHETIC_SHOWCASE_DEMO",
                            extracted_content_json={"synthetic_demo": True, "is_sandbox": True, "total_payable": str(totals["total_payable"])},
                            reliability="B", credibility=2, admiralty_code="B2",
                            confidence="Medium", information_class=InformationClass.OBSERVED.value,
                            verification_status="Observed", related_entity_ids_json=[plat_id],
                        )
                        mdb.add(BasketObservation(
                            observation_id=obs_id,
                            platform_id=plat_id,
                            probe_id=probe_id,
                            slot_id=slot_id,
                            basket_id=basket_id,
                            customer_state=c_state,
                            item_subtotal=sub,
                            item_discounts=disc_val,
                            delivery_fee=deliv,
                            service_fee=svc_fee,
                            small_order_fee=Decimal("0.000"),
                            minimum_order=Decimal("2.000"),
                            total_payable=totals["total_payable"],
                            cashback_earned_bhd=totals["cashback_earned_bhd"],
                            effective_net_payable=totals["effective_net_payable"],
                            promised_delivery_mins=28 + int(deliv * 10),
                            is_available=True,
                            collection_status=RunStatus.SUCCEEDED_WITH_CHANGES.value,
                            is_sandbox=True,
                            evidence_id=ev_id,
                            observed_at=obs_ts,
                        ))
                        obs_created += 1

    # Additional synthetic showcase promotions & fee changes
    extra_promos = [
        ("PROMO-SWB-WEEKEND", "PLAT-BH-SWIFTBITE", "Weekend Bundle Offer (Synthetic Demo)", "عرض باقة عطلة نهاية الأسبوع (افتراضي)", "BUNDLE_OFFER", "20% off family combos", "UNDISCLOSED", date(2026, 12, 1), None, InformationClass.OBSERVED.value, "EVID-OBS-SWB-PLUS-AD"),
        ("PROMO-DND-FREEDEL", "PLAT-BH-DUNEDASH", "Evening Free Delivery Window (Synthetic Demo)", "فترة توصيل مجاني مسائية (افتراضي)", "FREE_DELIVERY", "0.000 BHD delivery above BD 4", "UNDISCLOSED", date(2026, 12, 10), date(2026, 12, 31), InformationClass.OBSERVED.value, "EVID-VER-DND-BH-2022"),
        ("PROMO-BAY-CASHBACK", "PLAT-BH-BAYEXPRESS", "BayExpress Credit 5% Cashback (Synthetic Demo)", "كاش باك 5% رصيد باي إكسبرس (افتراضي)", "CASHBACK", "5% wallet cashback (excluded from headline payable)", "UNDISCLOSED", date(2026, 12, 1), None, InformationClass.OBSERVED.value, "EVID-OBS-BAY-HOME"),
    ]
    for pid, plat_id, ten, tar, ptype, dval, fund, sd, ed, ic, eid in extra_promos:
        _upsert(
            mdb, Promotion, "promo_id", pid,
            platform_id=plat_id, title_en=ten, title_ar=tar, promo_type=ptype,
            discount_value_text=dval, funding_source=fund, start_date=sd, end_date=ed,
            information_class=ic, evidence_id=eid,
        )

    fee_changes = [
        ("CHG-DEMO-FEE-01", "Platform", "PLAT-BH-SWIFTBITE", "FEE_CHANGED", "service_fee_bhd", "0.100", "0.150", "SRC-012", "EVID-OBS-SWB-PLUS-AD", "Medium"),
        ("CHG-DEMO-FEE-02", "Platform", "PLAT-BH-PEARLDROP", "FEE_CHANGED", "delivery_fee_bhd", "0.500", "0.300", "SRC-013", "EVID-OBS-PRD-SME", "Medium"),
        ("CHG-DEMO-FEE-03", "Platform", "PLAT-BH-DUNEDASH", "PRICE_DECREASED", "minimum_order_bhd", "2.500", "2.000", "SRC-013", "EVID-VER-DND-BH-2022", "High"),
        ("CHG-DEMO-FEE-04", "Platform", "PLAT-BH-BAYEXPRESS", "FEE_CHANGED", "cashback_rate_pct", "3.0%", "5.0%", "SRC-013", "EVID-OBS-BAY-HOME", "Medium"),
    ]
    for cid, etype, eid_target, cat, fname, prev_v, new_v, sid, evid, conf in fee_changes:
        _upsert(
            mdb, DetectedChange, "change_id", cid,
            entity_type=etype, entity_id=eid_target, change_category=cat,
            field_name=fname, previous_value=prev_v, new_value=new_v,
            source_id=sid, evidence_id=evid, confidence=conf, detected_at=obs_ts,
        )

    mdb.flush()

    # Seed 10 balanced synthetic Custodian merchants -> export coarse bands once through real Custodian gate
    existing_aggs = mdb.execute(select(func.count()).select_from(MerchantAggregate)).scalar_one()
    cust_released = 0
    if existing_aggs == 0:
        p_start = date.today() - timedelta(days=45)
        p_end = date.today() - timedelta(days=38)
        burger_orders = [140, 180, 220, 260, 310, 340, 420, 510, 620, 710]
        coffee_orders = [120, 150, 210, 240, 280, 320, 390, 460, 540, 600]
        for cat, orders_list, prefix in (
            ("Burgers", burger_orders, "DEMO-CB"),
            ("Coffee", coffee_orders, "DEMO-CC"),
        ):
            for idx, orders in enumerate(orders_list, start=1):
                mid = f"{prefix}-{idx:02d}"
                cr_id = f"DEMO-CR-{prefix[-2:]}-{idx:02d}"
                if cdb.get(CustodianMerchant, mid) is None:
                    cdb.add(CustodianMerchant(
                        merchant_id=mid,
                        parent_cr_group_id=cr_id,
                        brand_name=f"Synthetic Merchant {mid}",
                        category=cat,
                        governorate="CAPITAL" if idx % 2 else "NORTHERN",
                        connector_type="POS_CLOUD_A",
                    ))
                    cdb.flush()
                    gross = Decimal(str(round(orders * 4.8, 3)))
                    net = Decimal(str(round(float(gross) * 0.79, 3)))
                    ingest_merchant_order_record(cdb, {
                        "merchant_id": mid,
                        "platform_id": "PLAT-BH-SWIFTBITE",
                        "period_start": p_start,
                        "period_end": p_end,
                        "weekly_orders": orders,
                        "gross_sales_bhd": gross,
                        "net_payout_bhd": net,
                    })
        export_res = export_safe_aggregates(cdb, mdb, actor_id="system-showcase-seed")
        cust_released = export_res["cells_released"]

    return {
        "demo_branches": len(branch_specs),
        "demo_basket_observations_added": obs_created,
        "custodian_cells_released": cust_released,
    }


def seed_genesis_audit(db: Session) -> None:
    """Append an idempotent genesis audit entry if audit_logs is empty."""
    existing_count = db.execute(select(func.count()).select_from(AuditLog)).scalar_one()
    if existing_count == 0:
        write_audit_log(
            db=db,
            actor_id="system-bootstrap",
            action="PLATFORM_BOOTSTRAP",
            entity_type="System",
            entity_id="MARKET-EYE-BH-DEMO",
            payload={"showcase_mode": "fictionalized-synthetic-demo", "sar_strict_mode": True, "version": "1.0.0"},
        )


def run_bootstrap() -> None:
    """Create schema tables if missing and execute all idempotent fictionalized showcase seeders."""
    Base.metadata.create_all(bind=main_engine)
    CustodianBase.metadata.create_all(bind=custodian_engine)

    with MainSessionLocal() as db, CustodianSessionLocal() as cdb:
        seed_tenants_and_users(db)
        seed_kiqs(db)
        seed_sources_and_sars(db)
        seed_platforms_and_m19(db)
        seed_measurement_design(db)
        seed_bahrain_groups_and_ownership(db)
        seed_verified_signals(db)
        seed_social_ad_examples(db)
        seed_showcase_demo_data(db, cdb)
        seed_genesis_audit(db)
        db.commit()
        cdb.commit()


if __name__ == "__main__":
    run_bootstrap()
    print("MARKET EYE fictionalized showcase bootstrap completed successfully.")
