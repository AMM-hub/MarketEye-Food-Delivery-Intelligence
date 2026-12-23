"""Precision-first bilingual Entity & Product Resolution with Human Review & Undo."""

from datetime import datetime, timezone
import math
import re
from typing import Any

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import write_audit_log
from app.engines.arabic_norm import normalize_bilingual, normalize_english
from app.models.restaurants import EntityMergeAudit, EntityReviewPair

# Minimal bilingual F&B transliteration anchor map for cross-script matching
_CROSS_SCRIPT_CONCEPTS = {
    "burger": {"برجر", "برغر", "همبرجر"},
    "cheese": {"جيز", "جبن", "تشيز"},
    "double": {"دبل", "مزدوج"},
    "single": {"سنجل", "عادي", "واحد"},
    "small": {"صغير", "صغيره"},
    "medium": {"وسط"},
    "large": {"كبير", "كبيره"},
    "coffee": {"كافيه", "قهوة", "قهوه", "كوفي"},
    "iced": {"ايس", "مثلج", "بارد"},
    "latte": {"لاتيه", "لاتي"},
    "roasthouse": {"روست هاوس", "روستهاوس"},
    "saffron": {"الزعفران", "زعفران"},
    "harbor": {"هاربور"},
    "crescent": {"الهلال", "هلال"},
    "forno": {"فورنو"},
    "seaside": {"سيسايد"},
    "cedar": {"الارز", "ارز"},
    "marina": {"مارينا"},
    "flamepatty": {"فليم باتي"},
    "cocoa": {"كوكو"},
    "shawarma": {"شاورما", "شاورمه"},
    "chicken": {"دجاج", "تشيكن"},
    "beef": {"لحم", "بيف"},
    "meal": {"وجبه", "وجبة", "كومبو", "combo"},
    "pizza": {"بيتزا"},
    "al": {"ال"},
}

_SIZE_TOKENS = {"small", "medium", "large", "single", "double", "triple", "meal"}
_PROTEIN_TOKENS = {"beef", "chicken", "fish", "veggie", "cheese"}

_AR_TOKEN_TO_CONCEPT = {
    variant: concept
    for concept, variants in _CROSS_SCRIPT_CONCEPTS.items()
    for variant in variants
}


def haversine_meters(lat1: float | None, lon1: float | None, lat2: float | None, lon2: float | None) -> float | None:
    """Compute great-circle distance in meters between two WGS84 coordinates."""
    if None in (lat1, lon1, lat2, lon2):
        return None
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _canonicalize_tokens(norm_text: str) -> set[str]:
    """Map normalized English/Arabic tokens to canonical concepts for cross-script matching."""
    expanded_text = norm_text.replace("cheeseburger", "cheese burger")
    return {_AR_TOKEN_TO_CONCEPT.get(tok, tok) for tok in expanded_text.split() if tok}


def _cross_script_overlap(norm_a: str, norm_b: str) -> float:
    """Score cross-script Arabic/English concept overlap when scripts differ."""
    toks_a = _canonicalize_tokens(norm_a)
    toks_b = _canonicalize_tokens(norm_b)
    union = toks_a | toks_b
    return len(toks_a & toks_b) / len(union) if union else 0.0


def score_restaurant_pair(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    """Score two restaurant/branch records with Fellegi-Sunter inspired evidence weights.

    Enforces precision-first auto-merge (>=0.90) and protects distinct cloud-kitchen brands
    sharing identical physical coordinates/addresses.
    """
    l_en = normalize_english(left.get("name_en", ""), strip_stopwords=True)
    r_en = normalize_english(right.get("name_en", ""), strip_stopwords=True)
    l_ar = normalize_bilingual(left.get("name_ar", ""), strip_stopwords=True)
    r_ar = normalize_bilingual(right.get("name_ar", ""), strip_stopwords=True)

    en_sim = fuzz.token_set_ratio(l_en, r_en) / 100.0 if (l_en and r_en) else 0.0
    ar_sim = fuzz.token_set_ratio(l_ar, r_ar) / 100.0 if (l_ar and r_ar) else 0.0

    # Cross-script fallback when one record only has EN and the other only AR
    cross_sim = 0.0
    if not (l_en and r_en) or not (l_ar and r_ar):
        l_any = l_en or l_ar
        r_any = r_en or r_ar
        cross_sim = _cross_script_overlap(l_any, r_any)

    best_name_sim = max(en_sim, ar_sim, cross_sim)
    dist_m = haversine_meters(
        left.get("latitude"), left.get("longitude"),
        right.get("latitude"), right.get("longitude"),
    )
    same_block = (
        left.get("block_no") is not None
        and right.get("block_no") is not None
        and left.get("block_no") == right.get("block_no")
    )
    same_phone = (
        bool(left.get("phone")) and bool(right.get("phone"))
        and re.sub(r"\D", "", left["phone"])[-8:] == re.sub(r"\D", "", right["phone"])[-8:]
    )
    same_domain = (
        bool(left.get("domain")) and bool(right.get("domain"))
        and left["domain"].lower().strip() == right["domain"].lower().strip()
    )

    # Cloud-kitchen / mall protection: identical coordinates NEVER merge differing brand names
    geo_score = 0.0
    if dist_m is not None:
        if dist_m <= 150:
            geo_score = 1.0
        elif dist_m <= 500:
            geo_score = 0.7
        elif dist_m > 1500:
            geo_score = -0.35  # Distinct branches far apart must NOT auto-merge as same branch!

    if best_name_sim < 0.55:
        # Hard precision guard: shared phone, block, or cloud-kitchen coords never auto-merge distinct brands
        score = min(0.55, 0.45 * best_name_sim + 0.15 * (1.0 if same_block else 0.0))
    else:
        score = (
            0.62 * best_name_sim
            + 0.18 * geo_score
            + 0.08 * (1.0 if same_block else 0.0)
            + 0.07 * (1.0 if same_phone else 0.0)
            + 0.05 * (1.0 if same_domain else 0.0)
        )
        # Penalize if different branches in same chain are clearly in different blocks/far apart
        if dist_m is not None and dist_m > 1500:
            score = min(score, 0.72)

    score = max(0.0, min(1.0, round(score, 4)))

    # Precision-first safety guards against bilingual contradiction & stopword-stripped single-token subset traps
    bilingual_contradiction = bool(l_en and r_en and l_ar and r_ar) and min(en_sim, ar_sim) < 0.45
    l_raw_en = normalize_english(left.get("name_en", ""), strip_stopwords=False)
    r_raw_en = normalize_english(right.get("name_en", ""), strip_stopwords=False)
    stripped_single_trap = (
        (len(l_raw_en.split()) > len(l_en.split()) and len(l_en.split()) == 1)
        or (len(r_raw_en.split()) > len(r_en.split()) and len(r_en.split()) == 1)
    ) and (fuzz.token_sort_ratio(l_raw_en, r_raw_en) / 100.0 if (l_raw_en and r_raw_en) else 0.0) < 0.72

    if (
        score >= 0.88
        and best_name_sim >= 0.84
        and (dist_m is None or dist_m <= 600)
        and not bilingual_contradiction
        and not stripped_single_trap
    ):
        band = "AUTO_MERGE"
    elif score >= 0.60:
        band = "HUMAN_REVIEW"
    else:
        band = "DISTINCT"

    return {
        "score": score,
        "band": band,
        "features": {
            "en_sim": round(en_sim, 3),
            "ar_sim": round(ar_sim, 3),
            "cross_sim": round(cross_sim, 3),
            "best_name_sim": round(best_name_sim, 3),
            "distance_m": round(dist_m, 1) if dist_m is not None else None,
            "same_block": same_block,
            "same_phone": same_phone,
            "same_domain": same_domain,
        },
    }


def score_product_pair(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    """Match comparable menu products while preventing Meal vs Single or Cheese vs Beef traps."""
    l_norm = normalize_bilingual(left.get("name", "")).replace("cheeseburger", "cheese burger")
    r_norm = normalize_bilingual(right.get("name", "")).replace("cheeseburger", "cheese burger")
    l_toks = _canonicalize_tokens(l_norm)
    r_toks = _canonicalize_tokens(r_norm)

    # Critical guard: Meal/Combo vs Standalone, or differing protein/cheese/size modifiers
    l_size = l_toks & _SIZE_TOKENS
    r_size = r_toks & _SIZE_TOKENS
    l_prot = l_toks & _PROTEIN_TOKENS
    r_prot = r_toks & _PROTEIN_TOKENS

    if ("meal" in l_size) != ("meal" in r_size):
        return {"score": 0.45, "band": "DISTINCT", "reason": "meal_vs_standalone_mismatch"}
    if l_size != r_size and (l_size and r_size):
        return {"score": 0.50, "band": "DISTINCT", "reason": "size_tier_mismatch"}
    if l_prot != r_prot and (l_prot or r_prot):
        # e.g., Double Beef Burger vs Double Cheese Burger must NEVER auto-merge
        return {"score": 0.62, "band": "HUMAN_REVIEW", "reason": "modifier_or_protein_diff"}

    text_sim = fuzz.token_sort_ratio(l_norm, r_norm) / 100.0 if (l_norm and r_norm) else 0.0
    cross = _cross_script_overlap(l_norm, r_norm)
    sim = max(text_sim, cross)

    same_category = (
        left.get("category", "").lower() == right.get("category", "").lower()
        if (left.get("category") and right.get("category")) else True
    )
    score = round(sim * (1.0 if same_category else 0.75), 4)
    if score >= 0.88:
        band = "AUTO_MATCH"
    elif score >= 0.65:
        band = "HUMAN_REVIEW"
    else:
        band = "DISTINCT"

    return {"score": score, "band": band, "reason": "matched" if band == "AUTO_MATCH" else "threshold"}


def resolve_review_pair(
    db: Session,
    pair_id: str,
    decision: str,
    actor_id: str,
    reason: str = "",
) -> EntityReviewPair:
    """Persist analyst MERGED/REJECTED decision and create reversible merge audit."""
    pair = db.execute(select(EntityReviewPair).where(EntityReviewPair.pair_id == pair_id)).scalar_one()
    pair.decision = decision
    pair.reviewed_by = actor_id
    pair.reviewed_at = datetime.now(timezone.utc)
    pair.decision_reason = reason

    if decision == "MERGED":
        audit = EntityMergeAudit(
            pair_id=pair.pair_id,
            canonical_restaurant_id=pair.left_branch_id,
            merged_restaurant_id=pair.right_branch_id,
            merge_method="HUMAN_APPROVED",
            actor_id=actor_id,
        )
        db.add(audit)

    write_audit_log(
        db=db,
        actor_id=actor_id,
        action=f"ENTITY_REVIEW_{decision}",
        entity_type="EntityReviewPair",
        entity_id=pair_id,
        payload={"decision": decision, "reason": reason},
    )
    db.flush()
    return pair


def undo_merge(db: Session, merge_id: str, actor_id: str, reason: str) -> EntityMergeAudit:
    """Reverse an erroneous entity merge while preserving full audit lineage."""
    audit = db.execute(select(EntityMergeAudit).where(EntityMergeAudit.merge_id == merge_id)).scalar_one()
    audit.is_undone = True
    audit.undo_reason = reason
    if audit.pair_id:
        pair = db.execute(select(EntityReviewPair).where(EntityReviewPair.pair_id == audit.pair_id)).scalar_one_or_none()
        if pair:
            pair.decision = "REJECTED"
            pair.decision_reason = f"Undone: {reason}"

    write_audit_log(
        db=db,
        actor_id=actor_id,
        action="ENTITY_MERGE_UNDO",
        entity_type="EntityMergeAudit",
        entity_id=merge_id,
        payload={"reason": reason},
    )
    db.flush()
    return audit
