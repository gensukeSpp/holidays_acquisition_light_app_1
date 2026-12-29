"""DB 接続設定。接続情報は .env（手動用意・git 管理外）から読み込む。"""

from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

# .env は cwd ではなくプロジェクトルート（app/ の親ディレクトリ）基準で解決する。
# サブディレクトリから pytest / alembic を起動しても同じ .env が読まれるようにするため。
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        extra="ignore",
    )

    db_user: str = "root"
    # DB_PASSWORD は必須。未設定・空文字のまま Settings() を生成すると
    # ValidationError で起動が止まる（root / 空パスワードでの誤接続・原因不明の
    # 接続失敗を防ぐ fail-fast）。判定は .env の有無ではなく値で行うため、
    # 環境変数だけの運用（.env 無しの CI / コンテナ等）も許容する。
    db_password: str = ""
    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_name: str = "holidays_acquisition"

    @model_validator(mode="after")
    def _require_db_password(self) -> "Settings":
        if not self.db_password:
            raise ValueError(
                "DB_PASSWORD が未設定または空です。"
                "プロジェクトルートの .env（.env.example をコピーして作成）に設定するか、"
                "環境変数 DB_PASSWORD を指定してください。"
            )
        return self

    @property
    def sqlalchemy_database_uri(self) -> str:
        # P1-1: 文字列フォーマットだとパスワード内の @ / # / ? : 等在予約文字が
        # URL 区切りとして誤認され、% は Alembic の ConfigParser 補間で落ちる。
        # SQLAlchemy の URL API でコンポーネント単位にエンコードしてから描画する。
        return URL.create(
            drivername="mysql+pymysql",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"charset": "utf8"},
        ).render_as_string(hide_password=False)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """設定を遅延生成して返す。

    pr-4-review P3-1: import 時に Settings() を実行しない。
    import app.config だけでは .env の読み込みが起きないため、
    テスト側で設定を差し替えやすい。
    """
    return Settings()
