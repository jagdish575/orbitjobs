from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration. Values come from the environment (or .env)."""

    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    ENV: Literal["development", "test", "staging", "production"] = "development"
    SECRET_KEY: str = Field(min_length=32)
    FRONTEND_ORIGIN: str = "http://localhost:3000"
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6381/0"

    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1026
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = False
    SMTP_FROM: str = "JobOrbit AI <no-reply@joborbit.local>"
    CONTACT_INBOX: str = ""
    MEDIA_ROOT: str = "./media"
    RESUME_ROOT: str = "./private/resumes"
    CLAMAV_HOST: str = ""
    CLAMAV_PORT: int = 3310
    # Uploads are refused when they cannot be scanned. Only development and test may turn
    # this off, and resumes stored that way are labelled "not scanned".
    RESUME_SCAN_REQUIRED: bool = True

    EMAIL_PROVIDER: Literal["smtp"] = "smtp"
    EMAIL_UNSUBSCRIBE_BASE: str = ""  # empty: FRONTEND_ORIGIN

    EURI_API_KEY: str = ""
    EURI_BASE_URL: str = "https://api.euron.one/api/v1/euri"
    EURI_MODEL: str = "gpt-4o-mini"
    EURI_EMBED_MODEL: str = "text-embedding-3-small"
    EURI_TIMEOUT_S: float = 30.0
    EURI_MAX_RETRIES: int = 3
    # USD per 1,000 tokens, for cost estimates. 0 = free-tier model.
    EURI_PRICE_IN_PER_1K: float = 0.0
    EURI_PRICE_OUT_PER_1K: float = 0.0

    @model_validator(mode="after")
    def _scan_only_optional_in_dev(self) -> "Settings":
        if not self.RESUME_SCAN_REQUIRED and self.ENV not in ("development", "test"):
            raise ValueError("RESUME_SCAN_REQUIRED=false is allowed only in development and test")
        return self

    @property
    def secure_cookies(self) -> bool:
        return self.ENV not in ("development", "test")


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
