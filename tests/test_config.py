from pathlib import Path

import pytest
from pydantic import ValidationError

import app.config
from app.config import Settings


def test_uri_matches_required_format(monkeypatch):
    pw = "secret1234"
    for key in ("DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT", "DB_NAME"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("DB_USER", "user1")
    monkeypatch.setenv("DB_PASSWORD", pw)
    monkeypatch.setenv("DB_HOST", "host1")
    monkeypatch.setenv("DB_PORT", "4406")
    monkeypatch.setenv("DB_NAME", "holidays_acquisition")
    s = Settings(_env_file=None)
    expected = (
        "mysql+pymysql://user1:"
        + pw
        + "@host1:4406/holidays_acquisition?charset=utf8"
    )
    assert s.sqlalchemy_database_uri == expected


def test_default_db_name_is_holidays_acquisition(monkeypatch):
    for key in ("DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT", "DB_NAME"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("DB_PASSWORD", "local-dev-password")
    s = Settings(_env_file=None)
    assert s.db_name == "holidays_acquisition"
    assert "holidays_acquisition" in s.sqlalchemy_database_uri


def test_env_file_points_to_project_root():
    """P2-2 回帰: env_file が cwd ではなくプロジェクトルート基準の絶対パスであること。"""
    env_file = Path(Settings.model_config["env_file"])
    expected = Path(app.config.__file__).resolve().parent.parent / ".env"
    assert env_file == expected
    assert env_file.is_absolute()


def test_env_file_is_loaded_even_from_other_cwd(monkeypatch, tmp_path):
    """P2-2 回帰: cwd をプロジェクトルート以外に変えてもプロジェクトルートの .env が読まれること。"""
    project_root = Path(app.config.__file__).resolve().parent.parent
    env_path = project_root / ".env"
    original = None
    if env_path.exists():
        original = env_path.read_text(encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DB_HOST", raising=False)
    # P3-2 必須化: .env に DB_PASSWORD があるかに関係なくテストを成立させる
    monkeypatch.setenv("DB_PASSWORD", "test-password")
    try:
        env_path.write_text("DB_HOST=from-env-file\n", encoding="utf-8")
        s = Settings()
        assert s.db_host == "from-env-file"
    finally:
        if original is None:
            env_path.unlink(missing_ok=True)
        else:
            env_path.write_text(original, encoding="utf-8")


def test_missing_db_password_is_rejected(monkeypatch):
    """P3-2 回帰: DB_PASSWORD 未設定のまま Settings を生成すると ValidationError で止まること。"""
    monkeypatch.delenv("DB_PASSWORD", raising=False)
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)
    assert "DB_PASSWORD" in str(exc_info.value)


def test_empty_db_password_is_rejected(monkeypatch):
    """P3-2 回帰: DB_PASSWORD=""（空文字を明示）でも ValidationError で止まること。"""
    monkeypatch.setenv("DB_PASSWORD", "")
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)
    assert "DB_PASSWORD" in str(exc_info.value)


def test_special_character_password_uri_roundtrip(monkeypatch):
    """P1-1 回帰: @ / # % ? : を含むパスワードでも host / database が誤認されないこと。"""
    from sqlalchemy.engine import make_url

    pw = "p@ss/w#rd%1?x:y"
    monkeypatch.setenv("DB_USER", "user1")
    monkeypatch.setenv("DB_PASSWORD", pw)
    monkeypatch.setenv("DB_HOST", "db.example.com")
    monkeypatch.setenv("DB_PORT", "4406")
    monkeypatch.setenv("DB_NAME", "holidays_acquisition")
    s = Settings(_env_file=None)

    url = make_url(s.sqlalchemy_database_uri)
    assert url.drivername == "mysql+pymysql"
    assert url.username == "user1"
    assert url.password == pw
    assert url.host == "db.example.com"
    assert url.port == 4406
    assert url.database == "holidays_acquisition"
    assert url.query["charset"] == "utf8"


def test_percent_password_survives_rendered_uri_escape(monkeypatch):
    """P1-1 回帰: %1 を含むパスワードのレンダリング済み URI に余分な % がないこと。"""
    pw = "p@ss/w#rd%1?x:y"
    monkeypatch.setenv("DB_PASSWORD", pw)
    s = Settings(_env_file=None)
    uri = s.sqlalchemy_database_uri
    # SQLAlchemy がエンコードした %XX エスケープ以外はリテラル % が残らないこと
    body = uri.split("://", 1)[1].rsplit("@", 1)[0]
    import re

    bare = [m.start() for m in re.finditer(r"%(?!%|[0-9A-Fa-f]{2})", body)]
    assert bare == []


def test_alembic_config_percent_escape_roundtrip(monkeypatch):
    """P1-1 回帰: %% エスケープした URI を Alembic Config に渡しても往復で元に戻る。"""
    from alembic.config import Config

    pw = "p@ss/w#rd%1?x:y"
    monkeypatch.setenv("DB_PASSWORD", pw)
    s = Settings(_env_file=None)
    uri = s.sqlalchemy_database_uri

    cfg = Config()
    cfg.set_main_option("sqlalchemy.url", uri.replace("%", "%%"))
    assert cfg.get_main_option("sqlalchemy.url") == uri

    # 対照: エスケープなしだと ConfigParser 補間で ValueError（旧実装の不具合）
    with pytest.raises(ValueError):
        Config().set_main_option("sqlalchemy.url", uri)
