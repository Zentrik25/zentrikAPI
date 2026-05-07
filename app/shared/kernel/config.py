from __future__ import annotations

import os
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file.

    All values have sensible development defaults. Secrets have no default
    and will raise a ValidationError at startup if missing.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # -- App --
    app_name: str = Field(default="Zentrik API", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    debug: bool = Field(default=False, alias="DEBUG")
    app_base_url: str = Field(default="http://localhost:3000", alias="APP_BASE_URL")
    api_v1_prefix: str = Field(default="/api/v1", alias="API_V1_PREFIX")
    host: str = Field(default="0.0.0.0", alias="HOST")
    port: int = Field(default=8000, alias="PORT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # -- Database --
    database_url: str = Field(
        default="sqlite+aiosqlite:///./zentrik.db",
        alias="DATABASE_URL",
    )
    db_pool_size: int = Field(default=5, alias="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=10, alias="DB_MAX_OVERFLOW")
    db_pool_timeout: int = Field(default=30, alias="DB_POOL_TIMEOUT")
    db_pool_pre_ping: bool = Field(default=True, alias="DB_POOL_PRE_PING")
    db_echo: bool = Field(default=False, alias="DB_ECHO")

    # -- Redis --
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # -- JWT --
    jwt_master_key: str = Field(
        default="",
        alias="JWT_MASTER_KEY",
    )
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")

    @property
    def jwt_secret_key(self) -> str:
        """Backward-compatible alias for jwt_master_key during migration."""
        return self.jwt_master_key

    @property
    def jwt_effective_key(self) -> str:
        """Return the effective JWT signing key, preferring MASTER_KEY."""
        if self.jwt_master_key:
            return self.jwt_master_key
        return os.environ.get("JWT_SECRET_KEY", "")

    def model_post_init(self, _context: object) -> None:
        if not self.jwt_effective_key:
            raise ValueError(
                "JWT_MASTER_KEY or JWT_SECRET_KEY must be set"
            )
    access_token_expire_minutes: int = Field(
        default=15, alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    refresh_token_expire_days: int = Field(
        default=7, alias="REFRESH_TOKEN_EXPIRE_DAYS"
    )
    password_reset_token_expire_minutes: int = Field(
        default=60, alias="PASSWORD_RESET_TOKEN_EXPIRE_MINUTES"
    )
    email_verification_token_expire_minutes: int = Field(
        default=1440, alias="EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES"
    )

    # -- Email --
    sendgrid_api_key: str | None = Field(default=None, alias="SENDGRID_API_KEY")

    # -- CORS --
    allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000"],
        alias="ALLOWED_ORIGINS",
    )
    trusted_hosts: list[str] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1"],
        alias="TRUSTED_HOSTS",
    )
    trusted_proxy_ips: list[str] = Field(
        default_factory=list,
        alias="TRUSTED_PROXY_IPS",
    )

    # -- Meta / WhatsApp (optional at bootstrap) --
    meta_app_id: str | None = Field(default=None, alias="META_APP_ID")
    meta_app_secret: str | None = Field(default=None, alias="META_APP_SECRET")
    whatsapp_config_id: str | None = Field(default=None, alias="WHATSAPP_CONFIG_ID")
    whatsapp_webhook_verify_token: str | None = Field(
        default=None, alias="WHATSAPP_WEBHOOK_VERIFY_TOKEN"
    )
    whatsapp_token_encryption_key: str | None = Field(
        default=None, alias="WHATSAPP_TOKEN_ENCRYPTION_KEY"
    )

    # -- OpenAI (optional at bootstrap) --
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_org_id: str | None = Field(default=None, alias="OPENAI_ORG_ID")

    # -- Email (optional at bootstrap) --
    smtp_host: str | None = Field(default=None, alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_user: str | None = Field(default=None, alias="SMTP_USER")
    smtp_password: str | None = Field(default=None, alias="SMTP_PASSWORD")
    from_email: str = Field(default="noreply@zentrik.ai", alias="FROM_EMAIL")

    # -- Stripe (optional at bootstrap) --
    stripe_secret_key: str | None = Field(default=None, alias="STRIPE_SECRET_KEY")
    stripe_webhook_secret: str | None = Field(
        default=None, alias="STRIPE_WEBHOOK_SECRET"
    )

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def should_echo_sql(self) -> bool:
        return self.debug and self.db_echo


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
