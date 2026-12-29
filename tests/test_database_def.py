import sys

from sqlalchemy import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.database import Base, get_engine, get_session_local


def test_get_engine_returns_engine_with_expected_url():
    engine = get_engine()
    assert isinstance(engine, Engine)
    assert engine.url.drivername == "mysql+pymysql"
    assert engine.url.database
    assert engine.url.host
    assert engine.url.port


def test_get_engine_is_cached():
    # pr-4-review P3-1: 遅延生成。同一インスタンスを再利用すること。
    assert get_engine() is get_engine()


def test_get_session_local_is_bound_to_engine():
    session_local = get_session_local()
    assert isinstance(session_local, sessionmaker)
    assert session_local.kw["bind"] is get_engine()
    assert session_local.kw["autoflush"] is False
    assert session_local.kw["autocommit"] is False


def test_engine_is_not_created_on_import():
    """pr-4-review P3-1 回帰: import app.database だけではエンジンが生成されないこと。"""
    mod = sys.modules["app.database"]
    assert not hasattr(mod, "engine")
    assert not hasattr(mod, "SessionLocal")


def test_base_is_declarative_base():
    assert issubclass(Base, DeclarativeBase)
