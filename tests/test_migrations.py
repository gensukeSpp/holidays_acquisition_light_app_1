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
from pydantic import ValidationError
from sqlalchemy import inspect, text
from sqlalchemy.engine import URL, create_engine
from sqlalchemy.exc import SQLAlchemyError

from alembic import command
from app.config import Settings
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


def _assert_test_db_is_isolated():
    """P1(pr-6-review) 回帰: 統合テストの対象 DB が通常 DB と同一なら開始しない。

    _run_alembic() は TEST_DB_NAME を Alembic の DB_NAME に設定して
    upgrade head / downgrade base を実行する。TEST_DB_NAME に本番・開発用 DB と
    同じ名前を指定すると、downgrade base がその DB のテーブルを削除し得るため、
    接続前に拒否する。誤設定は skip ではなく fail で可視化する。

    通常 DB 名は alembic 子プロセスと同じ経路（app.config.Settings:
    環境変数 > .env > 既定値）で解決する。DB_PASSWORD 未設定等で Settings() を
    生成できない場合は環境変数 DB_NAME だけで比較する（そのケースでは統合テスト
    自体が _test_engine_url() の DB_PASSWORD チェックで skip する）。
    """
    test_db_name = os.environ.get("TEST_DB_NAME")
    if not test_db_name:
        pytest.skip("TEST_DB_NAME is required for MySQL integration tests")

    try:
        normal_db_name = Settings().db_name
    except ValidationError:
        normal_db_name = os.environ.get("DB_NAME")

    if test_db_name == normal_db_name:
        pytest.fail(
            "TEST_DB_NAME must differ from the normal DB_NAME "
            f"(resolved: {normal_db_name!r}). Integration tests run "
            "'alembic downgrade base' against the target database and drop "
            "its tables, so a dedicated test database name is required."
        )


def _require_mysql_integration():
    if os.environ.get("RUN_MYSQL_INTEGRATION") != "1":
        pytest.skip("set RUN_MYSQL_INTEGRATION=1 to run MySQL integration tests")

    # P1(pr-6-review): 接続前に TEST_DB_NAME が通常 DB（DB_NAME）と別名であることを保証する。
    _assert_test_db_is_isolated()

    url = _test_engine_url()
    engine = create_engine(url)
    try:
        with engine.connect():
            pass
    except SQLAlchemyError as exc:
        pytest.skip(f"MySQL test database is unavailable: {exc}")
    return engine


def _run_alembic(*args):
    # P1(pr-6-review): 破壊的な alembic コマンドの実行前にも二重に検証する。
    _assert_test_db_is_isolated()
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


def _generate_offline_ddl(command_name: str, revision: str) -> str:
    """alembic をオフライン（--sql）実行し、stdout に出力された生成SQLを返す。"""
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    output = io.StringIO()
    with redirect_stdout(output):
        getattr(command, command_name)(config, revision, sql=True)
    return output.getvalue()


def _offline_sql_statements(ddl: str) -> list[str]:
    """alembic のオフライン生成SQLを文単位に分割する。

    オフライン出力は各文が ``;`` で終わり、進行状況（``-- Running upgrade ...``）
    が ``--`` 行コメントで挿入される。コメント・空行を除き、文末の ``;`` を
    境に分割する。
    """
    statements: list[str] = []
    current: list[str] = []
    for line in ddl.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        current.append(line)
        if stripped.endswith(";"):
            statements.append("\n".join(current))
            current = []
    assert not current, "unterminated statement in offline SQL"
    return [statement.removesuffix(";") for statement in statements]


def _drop_all_tables(engine) -> None:
    """統合テスト用にテスト DB の全テーブルを削除する（alembic_version 含む）。"""
    with engine.begin() as connection:
        connection.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        table_names = inspect(connection).get_table_names()
        for table_name in table_names:
            connection.execute(text(f"DROP TABLE `{table_name}`"))
        connection.execute(text("SET FOREIGN_KEY_CHECKS = 1"))


def test_offline_ddl_contains_both_tables_and_fk(monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", os.environ.get("DB_PASSWORD", "test-password"))
    ddl = _generate_offline_ddl("upgrade", "head")

    assert "CREATE TABLE staff_info" in ddl
    assert "CREATE TABLE contract_type_log" in ddl
    assert "staff_id" in ddl
    assert "start_day" in ddl
    assert "contract_type" in ddl
    assert "VARCHAR(5)" in ddl
    assert "REFERENCES staff_info (staff_id)" in ddl
    assert "CONSTRAINT fk_contract_type_log_staff_id FOREIGN KEY" in ddl


def test_offline_ddl_drops_and_recreates_fk_around_staff_info_alter(monkeypatch):
    """P2(pr-6-review) 回帰: オフライン生成SQLにも FK の drop/create を出力する。

    オフライン生成では DB に接続できず FK 名を照会できないため FK 操作を省略
    していた。その生成SQLを MySQL に適用すると、初期リビジョンで作成済みの FK が
    残ったまま staff_info.staff_id を ALTER することになり（err 1833）、失敗し得た。
    初期リビジョンで FK 名を明示し、オフラインでも既知名で drop/create を出力する。
    """
    monkeypatch.setenv("DB_PASSWORD", os.environ.get("DB_PASSWORD", "test-password"))

    upgrade_ddl = _generate_offline_ddl("upgrade", "head")
    drop_pos = upgrade_ddl.index(
        "ALTER TABLE contract_type_log "
        "DROP FOREIGN KEY fk_contract_type_log_staff_id"
    )
    alter_pos = upgrade_ddl.index(
        "ALTER TABLE staff_info MODIFY staff_id INTEGER NOT NULL"
    )
    recreate_pos = upgrade_ddl.index(
        "ALTER TABLE contract_type_log ADD CONSTRAINT "
        "fk_contract_type_log_staff_id FOREIGN KEY(staff_id) "
        "REFERENCES staff_info (staff_id)"
    )
    assert drop_pos < alter_pos < recreate_pos

    downgrade_ddl = _generate_offline_ddl("downgrade", "head:base")
    drop_pos = downgrade_ddl.index(
        "ALTER TABLE contract_type_log "
        "DROP FOREIGN KEY fk_contract_type_log_staff_id"
    )
    alter_pos = downgrade_ddl.index(
        "ALTER TABLE staff_info MODIFY staff_id INTEGER NOT NULL AUTO_INCREMENT"
    )
    recreate_pos = downgrade_ddl.index(
        "ALTER TABLE contract_type_log ADD CONSTRAINT "
        "fk_contract_type_log_staff_id FOREIGN KEY(staff_id) "
        "REFERENCES staff_info (staff_id)"
    )
    assert drop_pos < alter_pos < recreate_pos


def test_integration_guard_rejects_same_db_name_from_env(monkeypatch):
    """P1(pr-6-review) 回帰: TEST_DB_NAME が環境変数 DB_NAME と同一なら fail すること。"""
    monkeypatch.setenv("DB_PASSWORD", "test-password")
    monkeypatch.setenv("DB_PORT", "3306")
    monkeypatch.setenv("DB_NAME", "holidays_acquisition")
    monkeypatch.setenv("TEST_DB_NAME", "holidays_acquisition")

    with pytest.raises(pytest.fail.Exception) as exc_info:
        _assert_test_db_is_isolated()

    assert "TEST_DB_NAME" in str(exc_info.value)


def test_integration_guard_rejects_same_db_name_from_env_file(monkeypatch):
    """P1(pr-6-review) 回帰: DB_NAME が .env のみに設定されていても同名指定を拒否すること。

    alembic 子プロセスは .env も読むため、環境変数に DB_NAME が無くても
    .env の DB 名と一致した指定は拒否されなければならない。
    """
    monkeypatch.setenv("DB_PASSWORD", "test-password")
    monkeypatch.setenv("DB_PORT", "3306")
    monkeypatch.delenv("DB_NAME", raising=False)
    monkeypatch.setenv("TEST_DB_NAME", "holidays_acquisition")

    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        original = env_path.read_text(encoding="utf-8")
    else:
        original = None
    try:
        env_path.write_text("DB_NAME=holidays_acquisition\n", encoding="utf-8")
        with pytest.raises(pytest.fail.Exception) as exc_info:
            _assert_test_db_is_isolated()
        assert "holidays_acquisition" in str(exc_info.value)
    finally:
        if original is None:
            env_path.unlink(missing_ok=True)
        else:
            env_path.write_text(original, encoding="utf-8")


def test_integration_guard_allows_dedicated_test_db_name(monkeypatch):
    """P1(pr-6-review) 回帰: 通常 DB と別名の専用テスト DB なら開始できること。"""
    monkeypatch.setenv("DB_PASSWORD", "test-password")
    monkeypatch.setenv("DB_PORT", "3306")
    monkeypatch.setenv("DB_NAME", "holidays_acquisition")
    monkeypatch.setenv("TEST_DB_NAME", "holidays_acquisition_test")

    _assert_test_db_is_isolated()


def test_integration_guard_skips_without_test_db_name(monkeypatch):
    """TEST_DB_NAME 未指定は従来どおり skip する（fail にしない）。"""
    monkeypatch.delenv("TEST_DB_NAME", raising=False)

    with pytest.raises(pytest.skip.Exception):
        _assert_test_db_is_isolated()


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


@pytest.mark.integration
def test_offline_sql_applies_to_mysql():
    """P2(pr-6-review) 回帰: オフライン生成SQL（base→head）全体が MySQL に適用できること。

    オフライン生成SQLは文字列の確認のみで適用可能性を検証していなかった。生成SQLを
    文単位で MySQL へ実行し、テーブル作成・FK（明示名での再作成）・AUTO_INCREMENT 解除・
    FK 制約の動作まで確認する。テスト DB を空にしてから適用する（生成SQLは base から
    の一括適用を前提とするため）。
    """
    engine = _require_mysql_integration()
    _drop_all_tables(engine)

    ddl = _run_alembic("upgrade", "head", "--sql")
    statements = _offline_sql_statements(ddl)
    assert statements, "offline SQL must contain statements"

    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    with engine.connect() as connection:
        inspector = inspect(connection)
        assert set(inspector.get_table_names()) == {
            "alembic_version",
            "staff_info",
            "contract_type_log",
        }

        # FK が明示名で作成・再作成されている
        fks = inspector.get_foreign_keys("contract_type_log")
        assert len(fks) == 1
        assert fks[0]["name"].lower() == "fk_contract_type_log_staff_id"
        assert fks[0]["referred_table"] == "staff_info"
        assert fks[0]["constrained_columns"] == ["staff_id"]

        # staff_id から AUTO_INCREMENT が外れている
        staff_id_extra = connection.execute(
            text(
                "SELECT EXTRA FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() "
                "AND TABLE_NAME = 'staff_info' AND COLUMN_NAME = 'staff_id'"
            )
        ).scalar()
        assert staff_id_extra is not None
        assert "auto_increment" not in staff_id_extra

    # FK 制約が実際に機能する
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO staff_info (staff_id, start_day) "
                "VALUES (900100, '2026-01-01')"
            )
        )
        with pytest.raises(SQLAlchemyError), connection.begin_nested():
            connection.execute(
                text(
                    "INSERT INTO contract_type_log "
                    "(staff_id, contract_type, changed_day) "
                    "VALUES (999999, '8h', '2026-01-01')"
                )
            )

    _drop_all_tables(engine)
    engine.dispose()
