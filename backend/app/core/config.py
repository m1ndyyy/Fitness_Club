from pathlib import Path

from pydantic import AnyHttpUrl, Field, PositiveInt, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        hide_input_in_errors=True,
    )

    app_name: str = "Fitness Club API"
    club_utc_offset_minutes: int = Field(default=420, ge=-720, le=840)
    cors_origins: list[AnyHttpUrl] = [
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:3000", "http://127.0.0.1:3000",
    ]
    debug: bool = False
    database_url: str | None = None
    secret_key: SecretStr = Field(min_length=32)
    access_token_expire_minutes: PositiveInt = 30


    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, origins: list[AnyHttpUrl]) -> list[AnyHttpUrl]:
        for url in origins:
            if (url.path not in ("", "/") or url.query is not None or url.fragment is not None
                    or url.username or url.password or "*" in str(url)):
                raise ValueError("Invalid CORS origin")
        return origins


settings = Settings()
