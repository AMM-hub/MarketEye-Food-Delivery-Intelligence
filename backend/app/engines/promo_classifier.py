"""Bilingual Gulf Arabic & English Promotion Classifier with Funding Attribution Guard."""

import re
from typing import Any

from app.core.enums import FundingSource
from app.engines.arabic_norm import normalize_bilingual

_CLASS_RULES: list[tuple[str, list[str]]] = [
    ("BANK_PARTNERSHIP", ["visa", "mastercard", "bank", "crescent bank", "crescent gulf", "benefit", "credit card", "بطاقه", "بنك", "الهلال", "فيزا", "ماستركارد"]),
    ("BOGO", ["buy one get one", "buy 1 get 1", "bogo", "1+1", "2 for 1", "اشتري واحد", "واحد مجانا", "واحد والثاني"]),
    ("FREE_DELIVERY", ["free delivery", "zero delivery", "0 delivery", "no delivery fee", "توصيل مجاني", "توصيل ببلاش", "بدون رسوم توصيل", "توصيل مجانا"]),
    ("CASHBACK", ["cashback", "cash back", "bayexpress credit", "wallet credit", "كاش باك", "استرجاع نقدي", "رصيد باي اكسبرس", "نقاط"]),
    ("SUBSCRIPTION_PROMO", ["swiftbite plus", "plus day", "subscriber", "membership", "سويفت بايت بلس", "مشترك", "اشتراك"]),
    ("MERCHANT_RELIEF", ["commission cut", "commission reduction", "founding vendor", "sme relief", "تخفيض العموله", "دعم المطاعم", "اعفاء العموله"]),
    ("BUNDLE_OFFER", ["bundle", "combo", "family box", "iftar box", "suhoor", "بوكس", "كومبو", "وجبه عائليه", "افطار", "سحور"]),
    ("PERCENT_DISCOUNT", ["% off", "percent off", "خصم %", "تخفيض %", "خصم", "تخفيض"]),
    ("FIXED_DISCOUNT", ["bhd off", "bd off", "fils off", "دينار خصم", "خصم دينار", "فلس", "كوبون", "كود"]),
]

_PERCENT_RE = re.compile(r"(\d{1,2})\s*%|%\s*(\d{1,2})")
_BHD_RE = re.compile(r"(\d+(?:\.\d{1,3})?)\s*(?:bhd|bd|دينار|د\.ب)", re.IGNORECASE)
_CODE_RE = re.compile(r"(?:code|promo|coupon|كود|كوبون)[:\s\-]+([A-Z0-9]{3,16})", re.IGNORECASE)


def classify_promotion(text: str) -> dict[str, Any]:
    """Classify Gulf Arabic/English promotion text and detect explicit funding only."""
    norm = normalize_bilingual(text)
    raw_lower = text.lower()

    best_type = "PERCENT_DISCOUNT"
    best_score = 0
    scores: dict[str, int] = {}

    for promo_type, keywords in _CLASS_RULES:
        score = 0
        for kw in keywords:
            if kw in norm or kw in raw_lower:
                score += 2 if len(kw.split()) > 1 else 1
        scores[promo_type] = score
        if score > best_score:
            best_score = score
            best_type = promo_type

    # Handle explicit percentage symbol pattern even without word "خصم"
    pct_match = _PERCENT_RE.search(text)
    bhd_match = _BHD_RE.search(text)
    code_match = _CODE_RE.search(text)

    if best_score == 0:
        if pct_match:
            best_type = "PERCENT_DISCOUNT"
            best_score = 1
        elif bhd_match:
            best_type = "FIXED_DISCOUNT"
            best_score = 1
        else:
            best_type = "GENERAL_OFFER"

    # Override when explicit "% off" appears alongside "خصم" and no stronger bank/free-delivery tag
    if pct_match and best_type == "FIXED_DISCOUNT" and not bhd_match:
        best_type = "PERCENT_DISCOUNT"

    discount_val = ""
    if pct_match:
        val = pct_match.group(1) or pct_match.group(2)
        discount_val = f"{val}%"
    elif bhd_match:
        discount_val = f"{bhd_match.group(1)} BHD"

    # Funding Source Guard: NEVER infer without explicit disclosure
    funding = FundingSource.UNDISCLOSED.value
    if any(k in norm or k in raw_lower for k in ("co-funded", "shared campaign", "بتمويل مشترك")):
        funding = FundingSource.SHARED.value
    elif any(k in norm or k in raw_lower for k in ("platform-funded", "funded by swiftbite", "funded by pearldrop", "funded by dunedash", "funded by bayexpress", "بتمويل من التطبيق")):
        funding = FundingSource.PLATFORM.value
    elif any(k in norm or k in raw_lower for k in ("merchant-funded", "vendor-funded", "restaurant-funded", "بتمويل المطعم")):
        funding = FundingSource.MERCHANT.value

    return {
        "promo_type": best_type,
        "discount_value_text": discount_val,
        "promo_code": code_match.group(1).upper() if code_match else None,
        "funding_source": funding,
        "confidence": min(0.95, 0.55 + 0.12 * best_score),
    }
