from pathlib import Path

from pydantic import Field, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        hide_input_in_errors=True,
    )

    app_name: str = "Fitness Club API"
    debug: bool = False
    database_url: str | None = None
    secret_key: SecretStr = Field(min_length=32)
    access_token_expire_minutes: PositiveInt = 30


settings = Settings()
