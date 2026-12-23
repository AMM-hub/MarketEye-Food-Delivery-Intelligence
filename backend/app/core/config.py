"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DEV_JWT_SECRET = "dev-only-change-before-production-deployment"
MIN_PROD_JWT_SECRET_LEN = 32
_DENIED_PROD_SECRETS = frozenset(
    {
        "",
        DEFAULT_DEV_JWT_SECRET.lower(),
        "change-me-in-production",
        "changeme",
        "secret",
        "password",
        "market_eye_dev",
        "custodian_dev",
        "dev-secret",
        "test-secret",
    }
)


class Settings(BaseSettings):
    """Runtime configuration enforcing Bahrain PDPL residency defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MARKET EYE"
    app_env: str = "development"
    aws_region: str = "me-south-1"
    sar_strict_mode: bool = True
    allow_sandbox_test_observations: bool = False
    showcase_readonly: bool = False

    database_url: str = "sqlite:///./market_eye.db"
    custodian_database_url: str = "sqlite:///./custodian.db"

    raw_panel_staging_dir: Path = Path("./storage/panel_staging")
    redacted_evidence_dir: Path = Path("./storage/evidence_vault")
    reports_export_dir: Path = Path("./storage/reports")
    raw_panel_retention_days: int = 30

    jwt_secret: str = DEFAULT_DEV_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # Disabled by default: sending questions to a non-Bahrain LLM endpoint
    # constitutes a cross-border data transfer under Bahrain PDPL (Law No. 30/2018).
    llm_enabled: bool = False
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    prefect_api_url: str = ""

    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:13000",
        "http://127.0.0.1:13000",
    ]
    # Trusted reverse-proxy peer IPs allowed to supply X-Forwarded-For (empty by default).
    trusted_proxy_ips: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Refuse to start non-development environments with weak, short, or default JWT secret."""
        if self.app_env.strip().lower() != "development":
            cleaned = (self.jwt_secret or "").strip()
            if (
                not cleaned
                or cleaned.lower() in _DENIED_PROD_SECRETS
                or len(cleaned) < MIN_PROD_JWT_SECRET_LEN
            ):
                raise ValueError(
                    f"JWT_SECRET must be set to a strong non-default secret of at least "
                    f"{MIN_PROD_JWT_SECRET_LEN} characters when APP_ENV != 'development'."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance and ensure local storage directories exist."""
    cfg = Settings()
    cfg.raw_panel_staging_dir.mkdir(parents=True, exist_ok=True)
    cfg.redacted_evidence_dir.mkdir(parents=True, exist_ok=True)
    cfg.reports_export_dir.mkdir(parents=True, exist_ok=True)
    return cfg
