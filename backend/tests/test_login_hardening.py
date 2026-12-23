"""WP7 Login hardening tests: rate limiting, XFF trust, PBKDF2-600k upgrade, MFA default, dev-only demo users, and Alembic 0005."""

import hashlib
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from starlette.requests import Request

from app.core.config import Settings, get_settings
from app.core.database import get_custodian_db, get_db
from app.core.security import (
    PBKDF2_ITERATIONS,
    LoginRateLimiter,
    extract_client_ip,
    hash_password,
    login_rate_limiter,
    password_needs_rehash,
    verify_password,
)
from app.main import app
from app.models.governance import Tenant, User
from app.seed.bootstrap import seed_tenants_and_users

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Ensure in-memory login rate limiter state never leaks across tests."""
    login_rate_limiter.reset()
    try:
        yield
    finally:
        login_rate_limiter.reset()


def _override_deps(mdb, cdb):
    def _o_main():
        try:
            yield mdb
        finally:
            pass

    def _o_cust():
        try:
            yield cdb
        finally:
            pass

    app.dependency_overrides[get_db] = _o_main
    app.dependency_overrides[get_custodian_db] = _o_cust


def _make_legacy_3part_hash(password: str, salt: str = "legacy-salt-01", iterations: int = 200_000) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def _run_alembic(args: list[str], main_db_path: Path, cust_db_path: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{main_db_path}"
    env["CUSTODIAN_DATABASE_URL"] = f"sqlite:///{cust_db_path}"
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_same_ip_and_email_rate_limited_on_sixth_attempt(db_sessions):
    mdb, cdb = db_sessions
    _override_deps(mdb, cdb)
    try:
        client = TestClient(app)
        for idx in range(5):
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": "analyst@marketeye.bh", "password": f"WrongPass!{idx}"},
            )
            assert resp.status_code == 401, f"Attempt {idx + 1} expected 401, got {resp.status_code}"

        blocked = client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@marketeye.bh", "password": "WrongPass!5"},
        )
        assert blocked.status_code == 429
        assert "Retry-After" in blocked.headers
        retry_after = int(blocked.headers["Retry-After"])
        assert 1 <= retry_after <= 900
    finally:
        app.dependency_overrides.clear()


def test_changing_email_from_same_ip_does_not_bypass_ip_bucket(db_sessions):
    mdb, cdb = db_sessions
    _override_deps(mdb, cdb)
    try:
        client = TestClient(app)
        for idx in range(5):
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": f"attacker-{idx}@example.bh", "password": "WrongPassword!"},
            )
            assert resp.status_code == 401

        blocked = client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@marketeye.bh", "password": "MarketEye!Analyst2026"},
        )
        assert blocked.status_code == 429
        retry_after = int(blocked.headers["Retry-After"])
        assert 1 <= retry_after <= 900
    finally:
        app.dependency_overrides.clear()


def test_changing_ip_for_same_normalized_email_does_not_bypass_email_bucket(db_sessions, monkeypatch):
    mdb, cdb = db_sessions
    _override_deps(mdb, cdb)
    monkeypatch.setenv("TRUSTED_PROXY_IPS", '["testclient"]')
    get_settings.cache_clear()
    try:
        client = TestClient(app)
        email_variants = [
            " Analyst@MarketEye.BH ",
            "analyst@marketeye.bh",
            "ANALYST@MARKETEYE.BH",
            "  analyst@MarketEye.bh",
            "Analyst@marketeye.bh  ",
        ]
        for idx, variant in enumerate(email_variants):
            resp = client.post(
                "/api/v1/auth/login",
                headers={"X-Forwarded-For": f"203.0.113.{idx + 1}"},
                json={"email": variant, "password": "WrongPassword!"},
            )
            assert resp.status_code == 401

        blocked = client.post(
            "/api/v1/auth/login",
            headers={"X-Forwarded-For": "203.0.113.99"},
            json={"email": "analyst@marketeye.bh", "password": "MarketEye!Analyst2026"},
        )
        assert blocked.status_code == 429
        retry_after = int(blocked.headers["Retry-After"])
        assert 1 <= retry_after <= 900
    finally:
        get_settings.cache_clear()
        app.dependency_overrides.clear()


def test_untrusted_x_forwarded_for_spoofing_ignored_by_default(db_sessions):
    assert Settings().trusted_proxy_ips == []

    mdb, cdb = db_sessions
    _override_deps(mdb, cdb)
    try:
        client = TestClient(app)
        for idx in range(5):
            resp = client.post(
                "/api/v1/auth/login",
                headers={"X-Forwarded-For": f"198.51.100.{idx + 10}"},
                json={"email": f"spoof-{idx}@example.bh", "password": "WrongPassword!"},
            )
            assert resp.status_code == 401

        blocked = client.post(
            "/api/v1/auth/login",
            headers={"X-Forwarded-For": "198.51.100.250"},
            json={"email": "spoof-final@example.bh", "password": "WrongPassword!"},
        )
        assert blocked.status_code == 429
    finally:
        app.dependency_overrides.clear()


def test_extract_client_ip_proxy_trust_semantics():
    def _req(peer: str, xff: str | None = None) -> Request:
        headers = []
        if xff is not None:
            headers.append((b"x-forwarded-for", xff.encode("latin-1")))
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/auth/login",
            "headers": headers,
            "client": (peer, 12345),
        }
        return Request(scope)

    # Empty trusted proxies -> always peer IP
    assert extract_client_ip(_req("10.0.0.1", "203.0.113.5"), None) == "10.0.0.1"
    assert extract_client_ip(_req("10.0.0.1", "203.0.113.5"), []) == "10.0.0.1"
    # Untrusted peer -> ignore XFF
    assert extract_client_ip(_req("198.51.100.7", "203.0.113.5"), ["10.0.0.1"]) == "198.51.100.7"
    # Trusted peer -> rightmost untrusted hop
    assert (
        extract_client_ip(_req("10.0.0.1", "198.51.100.2, 203.0.113.9, 10.0.0.2"), ["10.0.0.1", "10.0.0.2"])
        == "203.0.113.9"
    )


def test_rate_limiter_window_expiry_and_bounded_keys():
    now = [1000.0]
    limiter = LoginRateLimiter(max_failures=5, window_seconds=900, max_keys=3, clock=lambda: now[0])

    for i in range(4):
        limiter.record_failure("1.1.1.1", f"u{i}@example.bh")
    allowed, retry = limiter.check("1.1.1.1", "u0@example.bh")
    assert allowed is True and retry == 0

    limiter.record_failure("1.1.1.1", "u4@example.bh")
    allowed, retry = limiter.check("1.1.1.1", "other@example.bh")
    assert allowed is False
    assert retry == 900

    # Advance half-window and check Retry-After decreases accurately
    now[0] += 400.0
    allowed, retry = limiter.check("1.1.1.1", "other@example.bh")
    assert allowed is False
    assert retry == 500

    # Advance past window -> unblocked
    now[0] += 501.0
    allowed, retry = limiter.check("1.1.1.1", "other@example.bh")
    assert allowed is True and retry == 0

    # Evicts oldest keys when exceeding max_keys
    for i in range(10):
        limiter.record_failure(f"10.0.0.{i}", f"k{i}@example.bh")
    assert len(limiter._ip_failures) <= 3
    assert len(limiter._email_failures) <= 3


def test_successful_login_does_not_clear_ip_failure_history(db_sessions):
    mdb, cdb = db_sessions
    _override_deps(mdb, cdb)
    try:
        client = TestClient(app)

        # 4 failures from same IP on bad emails
        for idx in range(4):
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": f"bad{idx}@example.bh", "password": "WrongPassword!"},
            )
            assert resp.status_code == 401

        # 1 valid login from same IP succeeds
        ok = client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@marketeye.bh", "password": "MarketEye!Analyst2026"},
        )
        assert ok.status_code == 200

        # 1 more failure from same IP reaches 5 IP failures total (returns 401)
        fifth_fail = client.post(
            "/api/v1/auth/login",
            json={"email": "bad-final@example.bh", "password": "WrongPassword!"},
        )
        assert fifth_fail.status_code == 401

        # Next attempt from same IP must be rate-limited (429)
        blocked = client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@marketeye.bh", "password": "MarketEye!Analyst2026"},
        )
        assert blocked.status_code == 429
    finally:
        app.dependency_overrides.clear()


def test_legacy_3part_hash_verifies_and_upgrades_on_login(db_sessions):
    mdb, cdb = db_sessions
    user = mdb.query(User).filter(User.email == "analyst@marketeye.bh").one()
    legacy_hash = _make_legacy_3part_hash("MarketEye!Analyst2026")
    assert len(legacy_hash.split("$")) == 3
    user.password_hash = legacy_hash
    mdb.commit()

    assert verify_password("MarketEye!Analyst2026", legacy_hash) is True
    assert password_needs_rehash(legacy_hash) is True

    _override_deps(mdb, cdb)
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@marketeye.bh", "password": "MarketEye!Analyst2026"},
        )
        assert resp.status_code == 200

        mdb.refresh(user)
        assert user.password_hash != legacy_hash
        assert user.password_hash.startswith(f"pbkdf2_sha256${PBKDF2_ITERATIONS}$")
        assert len(user.password_hash.split("$")) == 4
        assert password_needs_rehash(user.password_hash) is False
        assert verify_password("MarketEye!Analyst2026", user.password_hash) is True
    finally:
        app.dependency_overrides.clear()


def test_new_hashes_use_600k_iterations_and_validate_formats():
    assert PBKDF2_ITERATIONS == 600_000
    hashed = hash_password("StrongPass!2026")
    parts = hashed.split("$")
    assert len(parts) == 4
    assert parts[0] == "pbkdf2_sha256"
    assert parts[1] == "600000"
    assert verify_password("StrongPass!2026", hashed) is True
    assert verify_password("WrongPass!2026", hashed) is False
    assert password_needs_rehash(hashed) is False

    low_iter_hash = _make_legacy_3part_hash("StrongPass!2026").replace("pbkdf2_sha256$", "pbkdf2_sha256$200000$", 1)
    assert password_needs_rehash(low_iter_hash) is True
    assert verify_password("StrongPass!2026", low_iter_hash) is True

    too_low_iter_hash = _make_legacy_3part_hash("StrongPass!2026", iterations=50_000).replace(
        "pbkdf2_sha256$", "pbkdf2_sha256$50000$", 1
    )
    assert verify_password("StrongPass!2026", too_low_iter_hash) is False
    assert verify_password("StrongPass!2026", "pbkdf2_sha256$notanint$salt$abcd") is False
    assert verify_password("StrongPass!2026", "invalid-format") is False


def test_user_model_and_seeded_users_mfa_default_false(db_sessions):
    mdb, _ = db_sessions
    assert User.__table__.c.mfa_enabled.default.arg is False

    seeded_users = mdb.query(User).all()
    assert len(seeded_users) == 3
    for u in seeded_users:
        assert u.mfa_enabled is False

    tenant = mdb.query(Tenant).first()
    new_user = User(
        id="USR-TEST-DEFAULT",
        tenant_id=tenant.id,
        email="newuser@marketeye.bh",
        full_name="New User",
        password_hash=hash_password("TestPass!2026"),
        role="ANALYST",
        allowed_modes_json=["MODE_C"],
    )
    mdb.add(new_user)
    mdb.commit()
    mdb.refresh(new_user)
    assert new_user.mfa_enabled is False


def test_demo_logins_exist_only_in_development(db_sessions, monkeypatch):
    mdb, cdb = db_sessions
    mdb.query(User).delete()
    mdb.commit()

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET", "a-strong-random-production-secret-2026")
    get_settings.cache_clear()
    try:
        seed_tenants_and_users(mdb)
        mdb.commit()
        assert mdb.query(User).count() == 0

        _override_deps(mdb, cdb)
        client = TestClient(app)
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@marketeye.bh", "password": "MarketEye!Analyst2026"},
        )
        assert resp.status_code == 401
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()

    # Now verify development seeds demo accounts with mfa_enabled=False and 600k hash
    monkeypatch.setenv("APP_ENV", "development")
    get_settings.cache_clear()
    try:
        seed_tenants_and_users(mdb)
        mdb.commit()
        users = mdb.query(User).all()
        assert len(users) == 3
        for u in users:
            assert u.mfa_enabled is False
            assert u.password_hash.startswith(f"pbkdf2_sha256${PBKDF2_ITERATIONS}$")
    finally:
        get_settings.cache_clear()


def test_empty_sqlite_alembic_upgrade_head_reaches_0005(tmp_path: Path):
    main_db = tmp_path / "empty_main.db"
    cust_db = tmp_path / "empty_cust.db"

    proc = _run_alembic(["upgrade", "head"], main_db, cust_db)
    assert proc.returncode == 0, f"alembic upgrade head failed:\n{proc.stdout}\n{proc.stderr}"

    engine = create_engine(f"sqlite:///{main_db}")
    try:
        with engine.connect() as conn:
            ver = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert ver == "0005_login_mfa_default_false"
    finally:
        engine.dispose()


def test_alembic_0005_flips_persisted_mfa_enabled_true_to_false(tmp_path: Path):
    main_db = tmp_path / "pre0005_main.db"
    cust_db = tmp_path / "pre0005_cust.db"

    up_0004 = _run_alembic(["upgrade", "0004_custodian_disclosure"], main_db, cust_db)
    assert up_0004.returncode == 0, f"alembic upgrade 0004 failed:\n{up_0004.stdout}\n{up_0004.stderr}"

    con = sqlite3.connect(main_db)
    try:
        con.execute(
            """
            INSERT INTO tenants (id, name, operating_mode, country_code, is_active, created_at, updated_at)
            VALUES ('T-MIG-1', 'Test Tenant', 'MODE_C', 'BH', 1, '2026-12-20T00:00:00', '2026-12-20T00:00:00')
            """
        )
        con.execute(
            """
            INSERT INTO users (
                id, tenant_id, email, full_name, password_hash, role,
                allowed_modes_json, mfa_enabled, is_active, created_at, updated_at
            ) VALUES
            ('U-TRUE', 'T-MIG-1', 'true@marketeye.bh', 'True User', 'pbkdf2_sha256$s$h', 'ANALYST', '["MODE_C"]', 1, 1, '2026-12-20T00:00:00', '2026-12-20T00:00:00'),
            ('U-FALSE', 'T-MIG-1', 'false@marketeye.bh', 'False User', 'pbkdf2_sha256$s$h', 'ANALYST', '["MODE_C"]', 0, 1, '2026-12-20T00:00:00', '2026-12-20T00:00:00')
            """
        )
        con.commit()
    finally:
        con.close()

    up_head = _run_alembic(["upgrade", "head"], main_db, cust_db)
    assert up_head.returncode == 0, f"alembic upgrade head failed:\n{up_head.stdout}\n{up_head.stderr}"

    engine = create_engine(f"sqlite:///{main_db}")
    try:
        with engine.connect() as conn:
            ver = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert ver == "0005_login_mfa_default_false"
            rows = conn.execute(text("SELECT id, mfa_enabled FROM users ORDER BY id")).fetchall()
            assert [(r[0], bool(r[1])) for r in rows] == [("U-FALSE", False), ("U-TRUE", False)]
    finally:
        engine.dispose()
