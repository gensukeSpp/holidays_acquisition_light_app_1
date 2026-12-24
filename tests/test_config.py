import os
from unittest.mock import patch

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
        {"DB_USER": "root", "DB_PASSWORD": "", "DB_HOST": "127.0.0.1", "DB_PORT": "3306"},
        clear=False,
    ):
        s = Settings(_env_file=None)
        assert "holidays_acquisition" in s.sqlalchemy_database_uri