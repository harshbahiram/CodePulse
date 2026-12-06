from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr, field_validator
from sqlalchemy import URL


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):

    # Application configuration
    APP_NAME: str = "CodePulse"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Database configuration
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str
    DB_USER: str
    DB_PASSWORD: SecretStr
    REDIS_URL: SecretStr | None = None
    OUTBOUND_PROXY: str | None = None

    # GitHub configuration
    GITHUB_TOKEN: SecretStr = SecretStr("")
    GITHUB_API_BASE_URL: str = "https://api.github.com"
    GITHUB_API_TIMEOUT: int = 30
    GITHUB_API_VERSION: str = "2022-11-28"

    GEMINI_API_KEY: SecretStr | None = None
    GEMINI_MODEL: str = Field(default="gemini-3.5-flash-lite", pattern=r"^[a-z0-9][a-z0-9.-]{0,79}$")
    GEMINI_TIMEOUT: float = Field(default=15.0, ge=1, le=60)
    GEMINI_RETRIES: int = Field(default=1, ge=0, le=2)

    @field_validator("DEBUG", mode="before")
    @classmethod
    def normalize_release_mode(cls, value):
        # Windows build environments may export DEBUG=release globally.
        if isinstance(value, str) and value.strip().lower() == "release":
            return False
        return value

    @property
    def DATABASE_URL(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.DB_USER,
            password=self.DB_PASSWORD.get_secret_value(),
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME
        )

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
