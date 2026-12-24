from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env", extra="ignore"
    )

    database_url: str
    # 無いと、/api/health のほかは使えない
    cognito_user_pool_id: str = ""
    cognito_web_client_id: str = ""


settings = Settings()
