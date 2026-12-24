# Issue #2 実装タスク — staff_info / contract_type_log テーブルと Alembic マイグレーション

> **For Hermes:** `tasks/issue_2/implementation-plan.md`（設計・検証方針）とセットで実施。本ファイルはコーディング部分（Task 1〜5）、実DB を使う統合検証・仕上げは **`tasks/issue_2/test-plan.md`（Task 6〜8）**。承認後に corder が実行。各タスク 2〜5 分。TDD: テスト → 失敗確認 → 最小実装 → 成功確認 → コミット。

前提: 作業ディレクトリは `/home/nabu_dvl/workspace/acquisition_holidays/normal`、ブランチ `feature/db-table-and-migration/2`。venv は `.venv/bin/python` を直接呼ぶ（activate の stale VIRTUAL_ENV 問題を回避。AGENTS.md セクション2）。実DB検証に必要な `.env` はユーザーが手動用意済みとする。

**コミット規約（必須）:** 各 Task を完了するたびに必ずコミットする。原則 **1 タスク = 1 コミット** とし、各 Task 末尾に記載した `git commit` コマンドを必ず実行してから次の Task へ進むこと。

---

## Task 1: DB 接続設定（`app/config.py`）を作る

**Objective:** `.env` を読み、`SQLALCHEMY_DATABASE_URI` を組み立てる `Settings` を定義する。

**Files:**
- Create: `app/config.py`
- Test: `tests/test_config.py`

**Step 1: 失敗するテストを書く**

```python
# tests/test_config.py
import os
from unittest.mock import patch

from app.config import Settings


def test_uri_matches_required_format():
    pw = "secret1234"
    env = {"DB_USER": "user1", "DB_PASSWORD": pw, "DB_HOST": "host1",
           "DB_PORT": "4406", "DB_NAME": "holidays_acquisition"}
    with patch.dict(os.environ, env, clear=False):
        s = Settings(_env_file=None)
        expected = f"mysql+pymysql://user1:{pw}@host1:4406/holidays_acquisition?charset=utf8"
        assert s.sqlalchemy_database_uri == expected


def test_default_db_name_is_holidays_acquisition():
    with patch.dict(
        os.environ,
        {"DB_USER": "root", "DB_PASSWORD": "", "DB_HOST": "127.0.0.1", "DB_PORT": "3306"},
        clear=False,
    ):
        s = Settings(_env_file=None)
        assert "holidays_acquisition" in s.sqlalchemy_database_uri
```

**Step 2:** Run `cd /home/nabu_dvl/workspace/acquisition_holidays/normal && .venv/bin/python -m pytest tests/test_config.py -q` — Expected: FAIL（`ModuleNotFoundError: app.config`）。

**Step 3: 最小実装**

```python
# app/config.py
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
```

**Step 4:** Run 同上 — Expected: 2 passed。

**Step 5:** `git add app/config.py tests/test_config.py && git commit -m "feat: add DB connection Settings via pydantic-settings"`

## Task 2: `app/database.py` にエンジン・セッション・Base を定義

**Objective:** `app/config.py` の URI を使い、SQLAlchemy エンジン / セッション / 宣言的 Base を提供する。

**Files:** Modify: `app/database.py`

**Step 1:** 現内容（全行）を下記へ置き換え:

```python
"""データベース接続（SQLAlchemy エンジン / セッション / 宣言的 Base）。"""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

engine = create_engine(settings.sqlalchemy_database_uri, echo=False)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """全モデルの宣言的基底クラス。"""
```

**Step 2:** Run `cd /home/nabu_dvl/workspace/acquisition_holidays/normal && .venv/bin/python -c "from app.database import engine, SessionLocal, Base; print('ok')"` — Expected: `ok`（DB 未接続でもインポート成功）。

**Step 3:** `git add app/database.py && git commit -m "feat: add sqlalchemy engine, session and Base"`

## Task 3: `app/models.py` に 2 モデルを定義（TDD）

**Objective:** `requirements.md` セクション4 どおり `staff_info` / `contract_type_log` を定義する。

**Files:**
- Modify: `app/models.py`
- Test: `tests/test_models_def.py`

**Step 1: 失敗するテストを書く**

```python
# tests/test_models_def.py
from app.models import ContractTypeLog, StaffInfo


def test_staff_info_columns_match_requirement():
    assert StaffInfo.__tablename__ == "staff_info"
    c = StaffInfo.__table__.columns["staff_id"]
    assert c.primary_key is True
    assert c.type.python_type is int


def test_start_day_not_null_date():
    c = StaffInfo.__table__.columns["start_day"]
    assert c.nullable is False
    assert c.type.python_type.__name__ == "date"


def test_contract_type_log_columns_and_fk():
    assert ContractTypeLog.__tablename__ == "contract_type_log"
    assert ContractTypeLog.__table__.columns["id"].primary_key is True
    c = ContractTypeLog.__table__.columns["staff_id"]
    assert c.nullable is False
    assert list(c.foreign_keys)[0].target_fullname == "staff_info.staff_id"
    ct = ContractTypeLog.__table__.columns["contract_type"]
    assert ct.nullable is False and str(ct.type).startswith("VARCHAR(5)")
    assert ContractTypeLog.__table__.columns["changed_day"].nullable is False
```

**Step 2:** Run `cd /home/nabu_dvl/workspace/acquisition_holidays/normal && .venv/bin/python -m pytest tests/test_models_def.py -q` — Expected: FAIL。

**Step 3: 最小実装**

```python
# app/models.py
"""SQLAlchemy モデル。永続化は staff_info と contract_type_log の 2 テーブルのみ（AGENTS.md セクション5）。"""
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class StaffInfo(Base):
    __tablename__ = "staff_info"

    staff_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    start_day: Mapped[date] = mapped_column(Date, nullable=False)


class ContractTypeLog(Base):
    __tablename__ = "contract_type_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    staff_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("staff_info.staff_id"), nullable=False
    )
    contract_type: Mapped[str] = mapped_column(String(5), nullable=False)
    changed_day: Mapped[date] = mapped_column(Date, nullable=False)
```

**Step 4:** Run 同上 — Expected: 5 passed。

**Step 5:** `git add app/models.py tests/test_models_def.py && git commit -m "feat: define staff_info and contract_type_log models"`

## Task 4: `alembic/env.py` を自前の DB 設定に向ける

**Objective:** `target_metadata` と `sqlalchemy.url` を `app.config` から供給する。

**Files:** Modify: `alembic/env.py`

**Step 1:** 冒頭の import 領域を編集:

```python
from app.config import settings
from app.models import Base  # noqa: F401  (autogenerate 用に import を残す)

target_metadata = Base.metadata

sqlalchemy_url = settings.sqlalchemy_database_uri
```

`run_migrations_offline()` と `run_migrations_online()` の冒頭に `config.set_main_option("sqlalchemy.url", sqlalchemy_url)` を追加し、`.ini` のプレースホルダを上書きする。

**Step 2:** `alembic.ini` の `sqlalchemy.url` はプレースホルダのままでよい（env.py が上書き）。

**Step 3:** `git add alembic/env.py && git commit -m "chore: wire alembic env to app DB settings"`

## Task 5: 初期マイグレーションを作成

**Objective:** `staff_info` / `contract_type_log` を作る revision を `alembic/versions/` に追加する。

**Files:** Create: `alembic/versions/<rev>_create_staff_info_and_contract_type_log.py`

**Step 1:** 実DBへ接続できる場合:

```bash
cd /home/nabu_dvl/workspace/acquisition_holidays/normal
.venv/bin/python -m alembic revision --autogenerate -m "create staff_info and contract_type_log"
```

生成内容を確認し、FK `contract_type_log.staff_id -> staff_info.staff_id` と両 `nullable=False` が含まれること。

**Step 1b:** 実DB未接続（autogenerate 不可）の場合のフォールバック — 手書きマイグレーション。完全なコードは **`tasks/issue_2/implementation-plan.md` セクション4** に記載済み（これを `upgrade()` / `downgrade()` にそのまま使う。型は `tests/test_models_def.py` と照合）。

- `upgrade()`: `op.create_table("staff_info", ...)` と `op.create_table("contract_type_log", ..., sa.ForeignKey("staff_info.staff_id"), nullable=False)`（staff_info を先に作成）。
- `downgrade()`: 逆順で `op.drop_table("contract_type_log")` → `op.drop_table("staff_info")`。
- `revision` / `down_revision`（`None`=初期）は自動割当の値を使う。

**Step 2:** オフラインで発行 SQL の健全性確認（実DB未接続でも可）:

```bash
cd /home/nabu_dvl/workspace/acquisition_holidays/normal
.venv/bin/python -m alembic upgrade head --sql > /tmp/migrate.sql
grep -E "CREATE TABLE staff_info|CREATE TABLE contract_type_log" /tmp/migrate.sql
```

Expected: 両 `CREATE TABLE` が出力される。

**Step 3:** `git add alembic/versions/ && git commit -m "feat: add initial migration for staff_info and contract_type_log"`

次は Task 6〜8（実DB 統合検証・`.env` の git 管理外設定・最終報告）＝ **`tasks/issue_2/test-plan.md`**。