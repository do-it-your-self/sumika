from pathlib import Path

from pydantic import NonNegativeInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # cognito.env と uploads.env は Git に入り、.env はこの PC だけのもの。
    # 同じ項目は、後ろの .env が優先される。
    # 空の項目は無いものとするので、.env に空の行が残っていても、ID は消えない
    model_config = SettingsConfigDict(
        env_file=(BACKEND / "cognito.env", BACKEND / "uploads.env", BACKEND / ".env"),
        env_ignore_empty=True,
        extra="ignore",
    )

    database_url: str
    # 無いと、/api/health のほかは使えない
    cognito_user_pool_id: str = ""
    cognito_web_client_id: str = ""
    # この PC からは、ログインなしで使えるようにするか。startup.bat だけが入れる。本番では入れない
    development_login: bool = False
    # 無くても、チャットのほかの API は動く。ログに出ても中身が見えないように SecretStr で持つ
    anthropic_api_key: SecretStr = SecretStr("")
    chat_model: str = "claude-sonnet-5-6"
    # 質問と一緒に AI に送る、それまでのやり取り（質問とその答え）の数。多いほど、費用が増える
    chat_history_turns: NonNegativeInt = 10
    # 物件の資料の本文が、合わせてこの文字数までなら、すべて AI に送る。
    # 超えると、質問に関係する所だけを探して送る
    chat_whole_documents_length: NonNegativeInt = 20_000
    # 長い資料から探すときに、手がかりを聞くモデル。答える前に考えるのを、止められるものに限る
    chat_search_model: str = "claude-haiku-5-5"
    # 無くても、内見の画像を変えるほかの API は動く
    openai_api_key: SecretStr = SecretStr("")
    image_edit_model: str = "gpt-image-2.6-flare"
    # low、medium、high、xhigh、max。高いほど、費用と時間が増える
    image_edit_quality: str = "low"
    # 防犯の指摘の重さを分ける高さ。地面か足場の上から、窓やドアの下端まで
    security_high_max_height_m: float = 1.0
    security_medium_max_height_m: float = 2.0
    # スキャンのファイルを、この PC のフォルダーから読むときの、data/ の場所。
    # 空なら、資料と同じバケットの scans/ から読む。startup.bat が、ログインを飛ばすときだけ入れる
    scan_data_folder: Path | None = None
    # 資料に添えた PDF と画像を、文章にするモデル
    document_reader_model: str = "claude-opus-5-6"
    # 資料とスキャンのファイルを置く S3 のバケット。uploads.env にある。
    # 空なら、この PC の uploads/ に置く
    uploads_bucket: str = ""
    # バケットのあるリージョン。uploads.env にある
    uploads_region: str = ""
    # バケットを読み書きするキー。開発では .env に書く。秘密なので、Git に入れない。
    # 空なら、サーバーに割り当てたロールなど、AWS のふつうの探し方で見つかるものを使う
    uploads_access_key_id: str = ""
    uploads_secret_access_key: SecretStr = SecretStr("")


settings = Settings()
