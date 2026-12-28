import os
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError

import app.config
from app.config import Settings


def test_uri_matches_required_format():
    pw = "secret1234"
    env = {
        "DB_USER": "user1",
        "DB_PASSWORD": pw,
        "DB_HOST": "host1",
        "DB_PORT": "4406",
        "DB_NAME": "holidays_acquisition",
    }
    with patch.dict(os.environ, env, clear=False):
        s = Settings(_env_file=None)
        expected = (
            "mysql+pymysql://user1:"
            + pw
            + "@host1:4406/holidays_acquisition?charset=utf8"
        )
        assert s.sqlalchemy_database_uri == expected


def test_default_db_name_is_holidays_acquisition():
    with patch.dict(
        os.environ,
        {
            "DB_USER": "root",
            # P3-2: DB_PASSWORD は必須化したため、既定値検証でも実値を入れる
            "DB_PASSWORD": "local-dev-password",
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "3306",
        },
        clear=False,
    ):
        s = Settings(_env_file=None)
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
