"""In-Bahrain (AWS me-south-1) M20 Panel PII Redaction, Deduplication & 30-Day Purge Engine."""

from datetime import datetime, timedelta, timezone
import hashlib
from io import BytesIO
from pathlib import Path
import re
from typing import Any

from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.panel import PanelSubmission

# Bilingual Bahrain PII regex detectors
_BH_PHONE_RE = re.compile(r"(?:(?:\+?973|00973)[\s\-]?)?(?:[1367]\d{3}[\s\-]?\d{4})\b")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_IBAN_RE = re.compile(r"\bBH\d{2}[A-Z]{4}[A-Z0-9]{14}\b", re.IGNORECASE)
_CARD_RE = re.compile(r"(?:\*{4}[\s\-]?){1,3}\d{4}\b|\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")
_CPR_RE = re.compile(r"\b(?:cpr|id|البطاقة الشخصية)[:\s#]*(\d{9})\b", re.IGNORECASE)
_NAME_ADDR_LINE_RE = re.compile(
    r"(?:customer|name|address|flat|villa|building|road|house|الاسم|العنوان|شقه|شقة|فيلا|منزل|طريق)[:\s\-]+([^\n\r,;]+)",
    re.IGNORECASE,
)


def detect_and_redact_text(raw_text: str) -> tuple[str, list[str]]:
    """Strip Bahrain phone numbers, emails, IBANs, card digits, CPR & customer names/addresses."""
    if not raw_text:
        return "", []

    redacted = raw_text
    tags: list[str] = []

    patterns: list[tuple[str, re.Pattern[str], str]] = [
        ("PHONE_BH", _BH_PHONE_RE, "[REDACTED_PHONE]"),
        ("EMAIL", _EMAIL_RE, "[REDACTED_EMAIL]"),
        ("IBAN_BH", _IBAN_RE, "[REDACTED_IBAN]"),
        ("CARD_PAN", _CARD_RE, "[REDACTED_CARD]"),
        ("CPR_BH", _CPR_RE, "[REDACTED_CPR]"),
    ]
    for tag, pattern, replacement in patterns:
        if pattern.search(redacted):
            redacted = pattern.sub(replacement, redacted)
            tags.append(tag)

    def _mask_label(match: re.Match[str]) -> str:
        prefix = match.group(0).split(":")[0].split("-")[0]
        return f"{prefix}: [REDACTED_PII]"

    if _NAME_ADDR_LINE_RE.search(redacted):
        redacted = _NAME_ADDR_LINE_RE.sub(_mask_label, redacted)
        tags.append("NAME_OR_ADDRESS")

    return redacted, sorted(set(tags))


def compute_dhash_hex(image: Image.Image) -> str:
    """Compute 64-bit difference perceptual hash for duplicate/tamper checking."""
    gray = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = list(gray.get_flattened_data()) if hasattr(gray, "get_flattened_data") else list(gray.getdata())
    bits = []
    for row in range(8):
        row_start = row * 9
        for col in range(8):
            bits.append("1" if pixels[row_start + col] > pixels[row_start + col + 1] else "0")
    return f"{int(''.join(bits), 2):016x}"


def redact_panel_image_bytes(
    image_bytes: bytes,
    ocr_text_hint: str = "",
    pii_boxes: list[tuple[int, int, int, int]] | None = None,
) -> dict[str, Any]:
    """Strip EXIF metadata, mask PII boxes irreversibly, and produce audit hashes.

    In AWS me-south-1 production, `paddleocr` supplies exact word bounding boxes;
    when boxes are omitted on synthetic/manual uploads, applies header/footer PII strip zones
    plus deterministic text redaction.
    """
    img_sha256 = hashlib.sha256(image_bytes).hexdigest()
    with Image.open(BytesIO(image_bytes)) as src:
        # Re-encode clean RGB image without any EXIF/GPS metadata
        clean = src.convert("RGB")

    dhash = compute_dhash_hex(clean)
    draw = ImageDraw.Draw(clean)
    w, h = clean.size

    redacted_text, pii_tags = detect_and_redact_text(ocr_text_hint)

    boxes_applied = 0
    if pii_boxes:
        for (x1, y1, x2, y2) in pii_boxes:
            pad = 10
            box = (max(0, x1 - pad), max(0, y1 - pad), min(w, x2 + pad), min(h, y2 + pad))
            draw.rectangle(box, fill=(0, 0, 0))
            boxes_applied += 1
    elif pii_tags:
        # Mask standard receipt top customer-info banner & bottom payment-card footer
        draw.rectangle((0, 0, w, max(40, int(h * 0.22))), fill=(0, 0, 0))
        draw.rectangle((0, max(0, h - max(36, int(h * 0.14))), w, h), fill=(0, 0, 0))
        boxes_applied = 2

    out_buf = BytesIO()
    clean.save(out_buf, format="PNG")
    return {
        "redacted_png_bytes": out_buf.getvalue(),
        "image_sha256": img_sha256,
        "image_dhash": dhash,
        "exif_stripped": True,
        "boxes_masked": boxes_applied,
        "pii_tags_detected": pii_tags,
        "redacted_text": redacted_text,
    }


def purge_expired_raw_images(
    db: Session,
    staging_dir: Path,
    max_age_days: int = 30,
    as_of: datetime | None = None,
) -> int:
    """Enforce mandatory <=30-day destruction of raw unredacted M20 panel uploads."""
    now = as_of or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=max_age_days)

    expired = db.execute(
        select(PanelSubmission).where(
            PanelSubmission.raw_deleted_at.is_(None),
            PanelSubmission.created_at <= cutoff,
        )
    ).scalars().all()

    purged = 0
    for sub in expired:
        if sub.raw_staging_path:
            candidate = Path(sub.raw_staging_path)
            if not candidate.is_absolute():
                candidate = staging_dir / candidate.name
            if candidate.exists() and candidate.is_file():
                candidate.unlink()
        sub.raw_deleted_at = now
        sub.raw_staging_path = None
        purged += 1

    db.flush()
    return purged
