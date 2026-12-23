"""Authentication, RBAC, tenant isolation, and hash-chained append-only audit logging."""

from collections import deque
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import math
import secrets
import threading
import time
from typing import Any

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.enums import OperatingMode, UserRole

bearer_scheme = HTTPBearer(auto_error=False)

PBKDF2_ITERATIONS = 600_000
LEGACY_PBKDF2_ITERATIONS = 200_000
MIN_PBKDF2_ITERATIONS = 100_000


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS, *, salt: str | None = None) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 embedding iteration count (stdlib, zero C-extension issues)."""
    if iterations < MIN_PBKDF2_ITERATIONS:
        raise ValueError(f"PBKDF2 iterations must be >= {MIN_PBKDF2_ITERATIONS}.")
    actual_salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), actual_salt.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${iterations}${actual_salt}${dk.hex()}"


def _parse_pbkdf2_hash(stored_hash: str) -> tuple[int, str, str, bool] | None:
    """Parse 4-part or legacy 3-part PBKDF2-SHA256 hash into (iterations, salt, digest_hex, is_legacy)."""
    parts = stored_hash.split("$")
    if len(parts) == 3:
        algo, salt, expected_hex = parts
        if algo != "pbkdf2_sha256" or not salt or not expected_hex:
            return None
        return LEGACY_PBKDF2_ITERATIONS, salt, expected_hex, True
    if len(parts) == 4:
        algo, iter_str, salt, expected_hex = parts
        if algo != "pbkdf2_sha256" or not iter_str.isdigit() or not salt or not expected_hex:
            return None
        iterations = int(iter_str)
        if iterations < MIN_PBKDF2_ITERATIONS:
            return None
        return iterations, salt, expected_hex, False
    return None


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against 4-part or legacy 3-part PBKDF2-HMAC-SHA256 hash in constant time."""
    parsed = _parse_pbkdf2_hash(stored_hash)
    if parsed is None:
        return False
    iterations, salt, expected_hex, _ = parsed
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return hmac.compare_digest(dk.hex(), expected_hex)


def password_needs_rehash(stored_hash: str) -> bool:
    """Return True when stored hash uses legacy 3-part format or fewer than PBKDF2_ITERATIONS."""
    parsed = _parse_pbkdf2_hash(stored_hash)
    if parsed is None:
        return True
    iterations, _, _, is_legacy = parsed
    return is_legacy or iterations < PBKDF2_ITERATIONS


class LoginRateLimiter:
    """Thread-safe bounded in-memory sliding-window login failure limiter.

    NOTE: This in-memory limiter is per-process only and is NOT a distributed rate
    limiter across multiple Uvicorn/Gunicorn workers or container replicas. Pair
    it with edge/reverse-proxy throttling (e.g. Nginx limit_req) in production.
    """

    def __init__(
        self,
        max_failures: int = 5,
        window_seconds: int = 900,
        max_keys: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._clock = clock
        self._lock = threading.Lock()
        self._ip_failures: dict[str, deque[float]] = {}
        self._email_failures: dict[str, deque[float]] = {}

    def _prune_key(self, buckets: dict[str, deque[float]], key: str, now: float) -> deque[float] | None:
        dq = buckets.get(key)
        if dq is None:
            return None
        cutoff = now - self.window_seconds
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if not dq:
            del buckets[key]
            return None
        return dq

    def _record_in_bucket(self, buckets: dict[str, deque[float]], key: str, now: float) -> None:
        dq = self._prune_key(buckets, key, now)
        if dq is None:
            while len(buckets) >= self.max_keys:
                oldest_key = next(iter(buckets))
                del buckets[oldest_key]
            buckets[key] = deque([now])
            return
        dq.append(now)
        # Refresh insertion order for LRU eviction.
        buckets[key] = buckets.pop(key)

    def check(self, ip: str, email: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds); blocks when IP or email reaches max_failures."""
        now = self._clock()
        norm_email = email.strip().lower()
        with self._lock:
            retry_after = 0
            for buckets, key in ((self._ip_failures, ip), (self._email_failures, norm_email)):
                dq = self._prune_key(buckets, key, now)
                if dq is not None and len(dq) >= self.max_failures:
                    wait_seconds = max(1, math.ceil(self.window_seconds - (now - dq[0])))
                    retry_after = max(retry_after, wait_seconds)
            if retry_after > 0:
                return False, retry_after
            return True, 0

    def record_failure(self, ip: str, email: str) -> None:
        """Record a failed login timestamp in both independent IP and normalized email buckets."""
        now = self._clock()
        norm_email = email.strip().lower()
        with self._lock:
            self._record_in_bucket(self._ip_failures, ip, now)
            self._record_in_bucket(self._email_failures, norm_email, now)

    def record_success(self, ip: str, email: str) -> None:
        """Clear ONLY the normalized email bucket on success; IP failure history stays intact."""
        del ip  # IP bucket intentionally preserved across unrelated successful logins.
        norm_email = email.strip().lower()
        with self._lock:
            self._email_failures.pop(norm_email, None)

    def reset(self) -> None:
        """Clear all failure buckets (intended for isolated test fixtures)."""
        with self._lock:
            self._ip_failures.clear()
            self._email_failures.clear()


login_rate_limiter = LoginRateLimiter()


def extract_client_ip(
    request: Request,
    trusted_proxies: set[str] | list[str] | None = None,
) -> str:
    """Extract client IP using socket peer, honoring X-Forwarded-For only from trusted proxies."""
    peer_ip = request.client.host if (request.client and request.client.host) else "unknown"
    trusted_set = {p.strip() for p in (trusted_proxies or ()) if p and p.strip()}
    if not trusted_set or peer_ip not in trusted_set:
        return peer_ip

    xff = request.headers.get("x-forwarded-for", "")
    if not xff:
        return peer_ip
    hops = [hop.strip() for hop in xff.split(",") if hop.strip()]
    for hop in reversed(hops):
        if hop not in trusted_set:
            return hop
    return peer_ip


def create_access_token(
    user_id: str,
    email: str,
    role: UserRole,
    tenant_id: str,
    allowed_modes: list[str],
) -> str:
    """Sign a short-lived JWT containing role and tenant claims."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role.value,
        "tenant_id": tenant_id,
        "allowed_modes": allowed_modes,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate JWT signature & expiry."""
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {exc}",
        ) from exc


def resolve_operating_mode(
    x_tenant_mode: str | None = Header(default=None, alias="X-Tenant-Mode"),
) -> OperatingMode:
    """Resolve active tenant operating mode from header, defaulting to strictest Mode C."""
    if not x_tenant_mode:
        return OperatingMode.MODE_C
    try:
        return OperatingMode(x_tenant_mode.upper())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported X-Tenant-Mode '{x_tenant_mode}'. Must be MODE_A, MODE_B, or MODE_C.",
        ) from exc


def get_optional_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any] | None:
    """Extract JWT claims when provided, returning None for read-only public workspace mode."""
    if credentials is None:
        return None
    return decode_access_token(credentials.credentials)


def require_authenticated_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    """Require valid bearer JWT on write/governance endpoints."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required for governance or state-changing actions.",
        )
    return decode_access_token(credentials.credentials)


def require_roles(*allowed_roles: UserRole):
    """Build a FastAPI dependency enforcing JWT authentication plus allowlisted RBAC roles."""
    allowed_values = {r.value for r in allowed_roles}

    def _checker(claims: dict[str, Any] = Depends(require_authenticated_claims)) -> dict[str, Any]:
        role = claims.get("role")
        if role not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient role '{role}'. Required one of: {sorted(allowed_values)}.",
            )
        return claims

    return _checker


require_admin_or_analyst = require_roles(UserRole.ADMIN, UserRole.ANALYST)


def write_audit_log(
    db: Session,
    actor_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    payload: dict[str, Any],
) -> None:
    """Append a tamper-evident hash-chained entry to audit_logs."""
    from app.models.governance import AuditLog

    latest = db.execute(
        select(AuditLog).order_by(desc(AuditLog.created_at), desc(AuditLog.seq_no)).limit(1)
    ).scalar_one_or_none()

    prev_hash = latest.entry_hash if latest else "GENESIS"
    next_seq = (latest.seq_no + 1) if latest else 1
    serialized = json.dumps(payload, sort_keys=True, default=str)
    digest_input = f"{next_seq}|{prev_hash}|{actor_id}|{action}|{entity_type}|{entity_id}|{serialized}"
    entry_hash = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()

    entry = AuditLog(
        seq_no=next_seq,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        payload_json=payload,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    db.add(entry)
    db.flush()


def verify_audit_log_chain(db: Session) -> dict[str, Any]:
    """Verify hash-chain continuity and SHA-256 entry digests across all append-only audit logs."""
    from app.models.governance import AuditLog

    rows = db.execute(select(AuditLog).order_by(asc(AuditLog.seq_no))).scalars().all()
    broken_seq_nos: list[int] = []
    expected_prev = "GENESIS"

    for row in rows:
        serialized = json.dumps(row.payload_json, sort_keys=True, default=str)
        digest_input = (
            f"{row.seq_no}|{expected_prev}|{row.actor_id}|{row.action}|"
            f"{row.entity_type}|{row.entity_id}|{serialized}"
        )
        expected_hash = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()
        if row.prev_hash != expected_prev or row.entry_hash != expected_hash:
            broken_seq_nos.append(row.seq_no)
        expected_prev = row.entry_hash

    return {
        "chain_valid": len(broken_seq_nos) == 0,
        "entries_verified": len(rows),
        "broken_seq_nos": broken_seq_nos,
    }
