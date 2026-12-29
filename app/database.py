"""データベース接続（SQLAlchemy エンジン / セッション / 宣言的 Base）。"""

from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """エンジンを遅延生成して返す。

    pr-4-review P3-1: import 時に create_engine() を実行しない。
    import app.database だけではエンジンが生成されないため、
    テスト側で設定・エンジンを差し替えやすい。
    """
    return create_engine(get_settings().sqlalchemy_database_uri, echo=False)


@lru_cache(maxsize=1)
def get_session_local() -> sessionmaker:
    """セッションファクトリを遅延生成して返す（bind は get_engine()）。"""
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """全モデルの宣言的基底クラス。"""
