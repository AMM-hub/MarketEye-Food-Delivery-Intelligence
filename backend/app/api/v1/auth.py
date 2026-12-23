"""Authentication and Multi-Mode tenant context endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.enums import OperatingMode, UserRole
from app.core.security import (
    create_access_token,
    extract_client_ip,
    hash_password,
    login_rate_limiter,
    password_needs_rehash,
    resolve_operating_mode,
    verify_password,
    write_audit_log,
)
from app.models.governance import Tenant, User
from app.schemas.api import LoginRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["Auth & Multi-Mode"])


@router.post("/login", response_model=TokenResponse)
def login(request: Request, body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate local/SSO user and issue signed JWT with tenant & mode claims."""
    norm_email = body.email.strip().lower()
    client_ip = extract_client_ip(request, get_settings().trusted_proxy_ips)
    allowed, retry_after = login_rate_limiter.check(client_ip, norm_email)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please retry later.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.execute(select(User).where(func.lower(User.email) == norm_email)).scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        login_rate_limiter.record_failure(client_ip, norm_email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)

    login_rate_limiter.record_success(client_ip, norm_email)
    token = create_access_token(
        user_id=user.id,
        email=user.email,
        role=UserRole(user.role),
        tenant_id=user.tenant_id,
        allowed_modes=user.allowed_modes_json,
    )
    write_audit_log(db, user.id, "USER_LOGIN", "User", user.id, {"email": user.email})
    db.commit()
    return TokenResponse(
        access_token=token,
        role=user.role,
        tenant_id=user.tenant_id,
        allowed_modes=user.allowed_modes_json,
    )


@router.get("/workspace")
def get_workspace_profile(
    mode: OperatingMode = Depends(resolve_operating_mode),
    db: Session = Depends(get_db),
) -> dict:
    """Return active Multi-Mode Master tenant configuration and compliance posture."""
    tenant = db.execute(
        select(Tenant).where(Tenant.operating_mode == mode.value)
    ).scalar_one_or_none()
    return {
        "operating_mode": mode.value,
        "tenant_id": tenant.id if tenant else "TENANT-MODE-C",
        "tenant_name": tenant.name if tenant else "MARKET EYE Intelligence Master",
        "compliance_floor": "MODE_C_STRICT_LAW_30_AND_31",
        "country_code": "BH",
        "aws_region": "me-south-1",
    }
