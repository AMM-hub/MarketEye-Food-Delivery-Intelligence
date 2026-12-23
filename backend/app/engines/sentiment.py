"""M16 Bilingual Arabic & English Customer Sentiment & Root-Cause Topic Classifier."""

from typing import Any

from app.engines.arabic_norm import normalize_bilingual

_TOPIC_KEYWORDS: dict[str, list[str]] = {
    "DELIVERY_DELAY": ["late", "delay", "delayed", "slow", "took forever", "hour", "تاخر", "متاخر", "توصيل بطيء", "ساعه", "انتظار"],
    "FOOD_QUALITY": ["cold", "stale", "burnt", "fresh", "delicious", "tasty", "hot", "بارد", "طازج", "لذيذ", "ممتاز", "سيء الطعم", "محروق"],
    "PRICING": ["expensive", "overpriced", "fee", "delivery fee", "service fee", "cheap", "غالي", "سعر", "رسوم", "رخيص"],
    "PORTION_SIZE": ["small portion", "tiny", "portion", "generous", "صغير", "كميه قليله", "حجم"],
    "PACKAGING": ["spilled", "leaked", "crushed", "packaging", "sealed", "مسكوب", "تغليف", "مفتوح", "تسرب"],
    "CUSTOMER_SERVICE": ["support", "refund", "rude", "helpful", "chat", "دعم", "استرجاع", "خدمه العملاء", "رد"],
    "MISSING_ITEMS": ["missing", "forgot", "no fries", "no drink", "ناقص", "نسوا", "بدون"],
    "INCORRECT_ORDERS": ["wrong order", "wrong item", "mistake", "طلب خاطئ", "غلط", "تبديل"],
    "PROMOTIONS": ["promo", "discount", "voucher", "cashback", "code", "عرض", "خصم", "كوبون", "كاش باك"],
    "OVERALL_SATISFACTION": ["recommend", "best app", "worst", "satisfied", "انصح", "افضل", "ممتاز", "سيء"],
}

_NEG_WORDS = {"late", "delay", "delayed", "slow", "cold", "stale", "burnt", "expensive", "overpriced", "spilled", "leaked", "crushed", "missing", "forgot", "wrong", "rude", "worst", "تاخر", "متاخر", "بطيء", "بارد", "غالي", "مسكوب", "ناقص", "نسوا", "غلط", "خاطئ", "سيء"}
_POS_WORDS = {"fresh", "delicious", "tasty", "hot", "fast", "cheap", "generous", "sealed", "helpful", "best", "satisfied", "recommend", "طازج", "لذيذ", "ممتاز", "سريع", "رخيص", "انصح", "افضل", "رائع"}

_FLEET_TOPICS = {"DELIVERY_DELAY", "CUSTOMER_SERVICE", "PRICING", "PROMOTIONS"}
_KITCHEN_TOPICS = {"FOOD_QUALITY", "PORTION_SIZE", "PACKAGING", "MISSING_ITEMS", "INCORRECT_ORDERS"}


def analyze_customer_feedback(text: str) -> dict[str, Any]:
    """Classify Gulf Arabic/English feedback into 10 topics, sentiment & fleet-vs-kitchen split."""
    norm = normalize_bilingual(text)
    raw_low = text.lower()
    tokens = set(norm.split())

    detected_topics: list[str] = []
    for topic, kws in _TOPIC_KEYWORDS.items():
        if any(kw in norm or kw in raw_low for kw in kws):
            detected_topics.append(topic)

    if not detected_topics:
        detected_topics = ["OVERALL_SATISFACTION"]

    neg_hits = sum(1 for w in _NEG_WORDS if w in tokens or w in norm)
    pos_hits = sum(1 for w in _POS_WORDS if w in tokens or w in norm)

    if pos_hits > neg_hits:
        polarity = "POSITIVE"
        score = min(1.0, round(0.5 + 0.15 * pos_hits, 2))
    elif neg_hits > pos_hits:
        polarity = "NEGATIVE"
        score = max(-1.0, round(-0.5 - 0.15 * neg_hits, 2))
    else:
        polarity = "NEUTRAL"
        score = 0.0

    fleet_match = any(t in _FLEET_TOPICS for t in detected_topics)
    kitchen_match = any(t in _KITCHEN_TOPICS for t in detected_topics)
    if fleet_match and kitchen_match:
        root_cause = "MIXED_PLATFORM_AND_KITCHEN"
    elif fleet_match:
        root_cause = "PLATFORM_FLEET_OR_PRICING"
    elif kitchen_match:
        root_cause = "MERCHANT_KITCHEN_OPS"
    else:
        root_cause = "GENERAL"

    return {
        "topics": detected_topics,
        "sentiment": polarity,
        "sentiment_score": score,
        "root_cause_split": root_cause,
        "caveat": "Sample feedback does not represent all Bahrain delivery users unless weighted by M20 panel quotas.",
    }
