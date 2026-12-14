"""Settings from environment variables (DEP-04). Missing required values stop the process."""

import sys
from typing import Literal

from pydantic import Field, SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# The placeholder from .env.example: accepted locally, refused in production (SEC-10).
EXAMPLE_SECRET_KEY = "dev-only-change-me-0123456789abcdef0123456789"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), env_file_encoding="utf-8", extra="ignore")

    database_url: str
    secret_key: str = Field(min_length=32)
    access_token_minutes: int = Field(default=15, ge=1, le=24 * 60)
    env: Literal["development", "production"] = "development"
    frontend_origin: str = "http://localhost:3000"
    graphql_introspection: bool = True
    sql_echo: bool = False

    admin_email: str | None = None
    admin_password: str | None = None

    video_dir: str = "/data/videos"
    max_video_mb: int = Field(default=50, ge=1, le=2048)
    ai_mode: Literal["mock", "live"] = "mock"
    openai_api_key: SecretStr | None = Field(default=None, repr=False)
    openai_model: str = "gpt-6-luna"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = Field(default=256, ge=1, le=16_000)
    search_min_score: float = Field(default=0.25, ge=0, le=1)
    video_process_timeout_seconds: int = Field(default=60, ge=1)
    transcript_max_kb: int = Field(default=200, ge=1)

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @model_validator(mode="after")
    def _production_rules(self) -> "Settings":
        if self.env == "production":
            if self.secret_key == EXAMPLE_SECRET_KEY:
                raise ValueError("SECRET_KEY still has the example value from .env.example")
            if self.graphql_introspection:
                # Introspection is always off in production (SEC-11), whatever the variable says.
                self.graphql_introspection = False
        return self


def load_settings() -> Settings:
    try:
        return Settings()  # type: ignore[call-arg]  # values come from the environment
    except ValidationError as exc:
        names = ", ".join(".".join(str(p) for p in err["loc"]) or "settings" for err in exc.errors())
        reasons = "; ".join(err["msg"] for err in exc.errors())
        print(f"Configuration error ({names}): {reasons}", file=sys.stderr)
        raise SystemExit(1) from None


settings = load_settings()
