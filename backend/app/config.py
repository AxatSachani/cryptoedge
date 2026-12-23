from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    environment: str = "development"
    database_url: str = "sqlite:///./data/cryptoedge.db"
    fx_refresh_hours: int = Field(default=6, ge=1, le=168)
    fx_provider_url: str = "https://api.coingecko.com/api/v3/simple/price"
    fx_provider_asset: str = "tether"
    fx_provider_currency: str = "inr"
    cors_origins: str = "http://localhost:5173"
    # Development-only default: production refuses it (validate_production_settings).
    auth_secret: str = "change-this-in-production"  # noqa: S105
    access_token_hours: int = Field(default=24, ge=1, le=720)
    fx_background_refresh_enabled: bool = True
    # Anyone who can reach the app can create an account while this is true. A personal
    # install can set it to false after creating its own account.
    registration_open: bool = True
    # Sign-in for one email address is refused (429) after this many failures in the window.
    login_max_failures: int = Field(default=10, ge=1, le=1000)
    login_window_minutes: int = Field(default=15, ge=1, le=1440)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def fx_quote(self) -> str:
        """The local currency USDT is converted to, as an ISO code (INR, EUR, ...)."""
        return self.fx_provider_currency.strip().upper()

    @property
    def cors_list(self):
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

    @model_validator(mode="after")
    def validate_production_settings(self):
        if self.environment.lower() == "production":
            secret = self.auth_secret.strip()
            if (
                len(secret) < 32
                or any(
                    marker in secret.lower()
                    for marker in ("change-this", "changeme", "replace-me", "your-secret")
                )
                or secret.lower() in {"secret", "password", "development-secret"}
            ):
                raise ValueError("AUTH_SECRET must be at least 32 characters in production")
            if "*" in self.cors_list:
                raise ValueError("CORS_ORIGINS cannot contain '*' in production")
            if not self.cors_list or self.cors_list == ["http://localhost:5173"]:
                raise ValueError("CORS_ORIGINS must be explicitly configured in production")
        return self


settings = Settings()
