"""DB 接続設定。接続情報は .env（手動用意・git 管理外）から読み込む。"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    db_user: str = "root"
    db_password: str = ""
    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_name: str = "holidays_acquisition"

    @property
    def sqlalchemy_database_uri(self) -> str:
        return (
            "mysql+pymysql://{user}:{password}@{host}:{port}/{name}?charset=utf8".format(
                user=self.db_user,
                password=self.db_password,
                host=self.db_host,
                port=self.db_port,
                name=self.db_name,
            )
        )


settings = Settings()