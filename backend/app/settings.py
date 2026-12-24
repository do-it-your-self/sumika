from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env", extra="ignore"
    )

    database_url: str
    # 無いと、/api/health のほかは使えない
    cognito_user_pool_id: str = ""
    cognito_web_client_id: str = ""
    # 無くても、チャットのほかの API は動く。ログに出ても中身が見えないように SecretStr で持つ
    anthropic_api_key: SecretStr = SecretStr("")
    chat_model: str = "claude-sonnet-5-6"
    # 資料のファイルを置く S3 のバケット。空なら、この PC の uploads/ に置く
    uploads_bucket: str = ""
    # S3 を使うときの、AWS CLI のプロファイル。空なら、サーバーに割り当てたロールなどを使う
    aws_profile: str = ""


settings = Settings()
