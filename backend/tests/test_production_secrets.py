"""Tests for production secret enforcement and Docker Compose exposure hardening."""

import os
from pathlib import Path
import subprocess

import pytest
import yaml

from app.core.config import DEFAULT_DEV_JWT_SECRET, Settings

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILE = REPO_ROOT / "docker-compose.yml"

_PASSTHROUGH_ENV_KEYS = (
    "PATH",
    "Path",
    "SystemRoot",
    "SYSTEMDRIVE",
    "SystemDrive",
    "COMSPEC",
    "PATHEXT",
    "WINDIR",
    "USERPROFILE",
    "HOME",
    "HOMEDRIVE",
    "HOMEPATH",
    "APPDATA",
    "LOCALAPPDATA",
    "ALLUSERSPROFILE",
    "ProgramData",
    "ProgramFiles",
    "ProgramFiles(x86)",
    "ProgramW6432",
    "CommonProgramFiles",
    "TEMP",
    "TMP",
    "DOCKER_HOST",
    "DOCKER_CONTEXT",
    "DOCKER_CONFIG",
)

DENIED_SECRETS = [
    "",
    "   ",
    "\t\n ",
    DEFAULT_DEV_JWT_SECRET,
    "change-me-in-production",
    "CHANGE-ME-IN-PRODUCTION",
    "changeme",
    "secret",
    "password",
    "market_eye_dev",
    "custodian_dev",
    "dev-secret",
    "test-secret",
    "short-secret-2026",
    "a" * 31,
]

STRONG_SECRET = "s3cur3-r4nd0m-pr0d-jwt-s3cr3t-2026!"


def _run_docker_compose_config(
    tmp_path: Path, env_overrides: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    """Run `docker compose config` with an empty env-file and explicit environment."""
    empty_env = tmp_path / "empty.env"
    empty_env.write_text("", encoding="utf-8")

    env = {k: os.environ[k] for k in _PASSTHROUGH_ENV_KEYS if k in os.environ}
    env.update(env_overrides)

    return subprocess.run(
        [
            "docker",
            "compose",
            "-f",
            str(COMPOSE_FILE),
            "--env-file",
            str(empty_env),
            "config",
        ],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("env_name", ["production", "staging"])
@pytest.mark.parametrize("bad_secret", DENIED_SECRETS)
def test_non_dev_rejects_denied_weak_or_short_jwt_secret(env_name: str, bad_secret: str):
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(app_env=env_name, jwt_secret=bad_secret)


@pytest.mark.parametrize("env_name", ["production", "staging"])
def test_non_dev_accepts_strong_jwt_secret(env_name: str):
    cfg = Settings(app_env=env_name, jwt_secret=STRONG_SECRET)
    assert cfg.jwt_secret == STRONG_SECRET


def test_development_still_allows_default_dev_jwt_secret(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    cfg = Settings(_env_file=None, app_env="development")
    assert cfg.jwt_secret == DEFAULT_DEV_JWT_SECRET

    cfg_explicit = Settings(
        _env_file=None, app_env="development", jwt_secret=DEFAULT_DEV_JWT_SECRET
    )
    assert cfg_explicit.jwt_secret == DEFAULT_DEV_JWT_SECRET


def test_env_alias_resolution_for_app_env_and_jwt_secret(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET", "CHANGE-ME-IN-PRODUCTION")
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(_env_file=None)

    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("JWT_SECRET", "short-secret-2026")
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(_env_file=None)

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET", STRONG_SECRET)
    cfg = Settings(_env_file=None)
    assert cfg.app_env == "production"
    assert cfg.jwt_secret == STRONG_SECRET

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("JWT_SECRET", raising=False)
    dev_cfg = Settings(_env_file=None)
    assert dev_cfg.app_env == "development"
    assert dev_cfg.jwt_secret == DEFAULT_DEV_JWT_SECRET


@pytest.mark.parametrize(
    "env_overrides",
    [
        {"POSTGRES_PASSWORD": "pg-strong-password-2026", "CUSTODIAN_PASSWORD": "cust-strong-password-2026"},
        {"POSTGRES_PASSWORD": "pg-strong-password-2026", "CUSTODIAN_PASSWORD": "cust-strong-password-2026", "JWT_SECRET": ""},
        {"CUSTODIAN_PASSWORD": "cust-strong-password-2026", "JWT_SECRET": STRONG_SECRET},
        {"POSTGRES_PASSWORD": "", "CUSTODIAN_PASSWORD": "cust-strong-password-2026", "JWT_SECRET": STRONG_SECRET},
        {"POSTGRES_PASSWORD": "pg-strong-password-2026", "JWT_SECRET": STRONG_SECRET},
        {"POSTGRES_PASSWORD": "pg-strong-password-2026", "CUSTODIAN_PASSWORD": "", "JWT_SECRET": STRONG_SECRET},
    ],
    ids=[
        "missing_jwt_secret",
        "empty_jwt_secret",
        "missing_postgres_password",
        "empty_postgres_password",
        "missing_custodian_password",
        "empty_custodian_password",
    ],
)
def test_docker_compose_config_fails_without_required_secrets(
    tmp_path: Path, env_overrides: dict[str, str]
):
    proc = _run_docker_compose_config(tmp_path, env_overrides)
    assert proc.returncode != 0, f"Expected failure, got 0. stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "unknown shorthand flag" not in proc.stderr
    assert "set " in proc.stderr or "required" in proc.stderr.lower()


def test_docker_compose_config_succeeds_and_only_nginx_publishes_ports(tmp_path: Path):
    proc = _run_docker_compose_config(
        tmp_path,
        {
            "POSTGRES_PASSWORD": "pg-strong-password-2026",
            "CUSTODIAN_PASSWORD": "cust-strong-password-2026",
            "JWT_SECRET": STRONG_SECRET,
        },
    )
    assert proc.returncode == 0, f"docker compose config failed: {proc.stderr}"

    rendered = yaml.safe_load(proc.stdout)
    services = rendered["services"]

    services_with_ports = {name for name, svc in services.items() if svc.get("ports")}
    assert services_with_ports == {"nginx"}

    for internal_svc in (
        "postgres",
        "custodian-postgres",
        "prefect-server",
        "backend",
        "redaction-worker",
        "frontend",
    ):
        assert not services[internal_svc].get("ports"), f"{internal_svc} must not publish host ports"

    nginx_ports = services["nginx"]["ports"]
    assert any(str(p.get("published")) == "80" for p in nginx_ports)
    assert services["backend"]["environment"]["APP_ENV"] == "production"
    assert services["redaction-worker"]["environment"]["APP_ENV"] == "production"
