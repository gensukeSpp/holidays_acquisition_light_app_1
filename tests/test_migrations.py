import io
import os
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect, text
from sqlalchemy.engine import URL, create_engine
from sqlalchemy.exc import SQLAlchemyError

from alembic import command
from app.models import Base

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _test_engine_url():
    password = os.environ.get("DB_PASSWORD")
    if not password:
        pytest.skip("DB_PASSWORD is required for MySQL integration tests")

    test_db_name = os.environ.get("TEST_DB_NAME")
    if not test_db_name:
        pytest.skip("TEST_DB_NAME is required for MySQL integration tests")

    return URL.create(
        drivername="mysql+pymysql",
        username=os.environ.get("DB_USER", "root"),
        password=password,
        host=os.environ.get("DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("DB_PORT", "3306")),
        database=test_db_name,
        query={"charset": "utf8"},
    )


def _require_mysql_integration():
    if os.environ.get("RUN_MYSQL_INTEGRATION") != "1":
        pytest.skip("set RUN_MYSQL_INTEGRATION=1 to run MySQL integration tests")

    url = _test_engine_url()
    engine = create_engine(url)
    try:
        with engine.connect():
            pass
    except SQLAlchemyError as exc:
        pytest.skip(f"MySQL test database is unavailable: {exc}")
    return engine


def _run_alembic(*args):
    env = os.environ.copy()
    env["DB_NAME"] = os.environ["TEST_DB_NAME"]
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=PROJECT_ROOT,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def test_offline_ddl_contains_both_tables_and_fk(monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", os.environ.get("DB_PASSWORD", "test-password"))

    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    output = io.StringIO()

    with redirect_stdout(output):
        command.upgrade(config, "head", sql=True)
    ddl = output.getvalue()

    assert "CREATE TABLE staff_info" in ddl
    assert "CREATE TABLE contract_type_log" in ddl
    assert "staff_id" in ddl
    assert "start_day" in ddl
    assert "contract_type" in ddl
    assert "VARCHAR(5)" in ddl
    assert "REFERENCES staff_info (staff_id)" in ddl


@pytest.mark.integration
def test_migration_upgrade_downgrade_round_trip():
    engine = _require_mysql_integration()
    engine.dispose()

    _run_alembic("upgrade", "head")
    _run_alembic("downgrade", "base")
    _run_alembic("upgrade", "head")

    engine = create_engine(_test_engine_url())
    with engine.connect() as connection:
        table_names = set(inspect(connection).get_table_names())
    engine.dispose()

    assert table_names - {"alembic_version"} == {
        "staff_info",
        "contract_type_log",
    }


@pytest.mark.integration
def test_model_metadata_matches_latest_migration():
    engine = _require_mysql_integration()
    _run_alembic("upgrade", "head")

    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        differences = compare_metadata(context, Base.metadata)

    engine.dispose()
    assert differences == []


@pytest.mark.integration
def test_database_constraints():
    engine = _require_mysql_integration()

    with engine.begin() as connection:
        connection.execute(
            text("DELETE FROM contract_type_log WHERE staff_id IN (900001, 900002)")
        )
        connection.execute(
            text("DELETE FROM staff_info WHERE staff_id IN (900001, 900002)")
        )

        connection.execute(
            text(
                "INSERT INTO staff_info (staff_id, start_day) VALUES (:staff_id, :start_day)"
            ),
            {"staff_id": 900001, "start_day": "2026-01-01"},
        )
        with connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO contract_type_log "
                    "(staff_id, contract_type, changed_day) "
                    "VALUES (:staff_id, :contract_type, :changed_day)"
                ),
                {
                    "staff_id": 900001,
                    "contract_type": "8h",
                    "changed_day": "2026-01-01",
                },
            )

        with pytest.raises(SQLAlchemyError), connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO contract_type_log "
                    "(staff_id, contract_type, changed_day) "
                    "VALUES (:staff_id, :contract_type, :changed_day)"
                ),
                {
                    "staff_id": 900002,
                    "contract_type": "8h",
                    "changed_day": "2026-01-01",
                },
            )

        with pytest.raises(SQLAlchemyError), connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO contract_type_log "
                    "(staff_id, contract_type, changed_day) "
                    "VALUES (:staff_id, :contract_type, :changed_day)"
                ),
                {
                    "staff_id": 900001,
                    "contract_type": "123456",
                    "changed_day": "2026-01-01",
                },
            )

        with pytest.raises(SQLAlchemyError), connection.begin_nested():
            connection.execute(
                text("INSERT INTO staff_info (start_day) VALUES (:start_day)"),
                {"start_day": "2026-01-01"},
            )

        connection.execute(
            text("DELETE FROM contract_type_log WHERE staff_id IN (900001, 900002)")
        )
        connection.execute(
            text("DELETE FROM staff_info WHERE staff_id IN (900001, 900002)")
        )

    engine.dispose()
