# Issue #2 実装計画 — staff_info / contract_type_log テーブルと Alembic マイグレーション

> **For Hermes:** 承認後、corder が本プランに沿って実装する。実行は subagent-driven-development スキルに従い `tasks/issue_2/implementation-tasks.md` をタスク単位で実施する。

**Goal:** `requirements.md` セクション4 の 2 テーブル（`staff_info` / `contract_type_log`）を SQLAlchemy モデルとして実装し、`.env` 経由の MySQL 接続設定を整えた上で、Alembic マイグレーションでテーブルを作成・破棄できるようにする。

**Architecture:** 層を `app/` 内に分離する。
- `app/config.py` — pydantic-settings で `.env`（手動用意）から DB 接続情報を読み、`SQLALCHEMY_DATABASE_URI` を組み立てる（環境変数名・テーブル名は要望どおりの形式）。
- `app/database.py` — SQLAlchemy エンジン・セッション・宣言的 `Base` を定義。
- `app/models.py` — `staff_info` / `contract_type_log` の 2 モデルのみ（`paid_holidays_log` 等は作らない）。
- `alembic/env.py` — `target_metadata` と `sqlalchemy.url` を `app.config` の設定から供給。

旧 `app/app.past/` のモデル・`db.session` は**一切流用しない**（AGENTS.md セクション1）。

**Tech Stack:** Python 3.13 / uv / SQLAlchemy 2.0 / pymysql / Alembic / pydantic-settings / pytest。

---

## 1. 現状

- `app/database.py` / `app/models.py` / `app/schemas.py` は「次フェーズで実装」のコメントのみ。
- `alembic/env.py` は生成直後のまま（`target_metadata = None`、`alembic.ini` の `sqlalchemy.url` はプレースホルダ `driver://user:pass@localhost/dbname`）。
- `alembic/versions/` は空（`.gitkeep` のみ）。
- `pyproject.toml` に `sqlalchemy / pymysql / alembic / pydantic-settings / pytest` は依存済み。`python-dotenv` も venv 内で import 可能（`pydantic-settings.SettingsConfigDict(env_file=...)` が使用可）。
- `.gitignore` に `.env` が**未登録**（要追記）。
- 作業ブランチ: `feature/db-table-and-migration/2`。

## 2. DB 接続設定の設計（要望どおり）

`.env` は手動で用意する（リポジトリにコミットしない）。`app/config.py` は pydantic-settings で `.env` を読み、以下を提供する:

```python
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

ポイント:
- pydantic-settings は環境変数を**大文字小文字を区別せず**マッチさせるため、`.env` / 環境変数の `DB_USER` 等が `db_user` フィールドにそのまま入る。
- `.env` の推奨内容（手動用意・コミット不可）:
  ```
  DB_USER=root
  DB_PASSWORD=yourpassword
  DB_HOST=127.0.0.1
  DB_PORT=3306
  DB_NAME=holidays_acquisition
  ```
- 接続文字列の形式は要望の `mysql+pymysql://{user}:{password}@{host}:{port}/holidays_acquisition?charset=utf8` に一致（DB 名は `DB_NAME` で変数化しデフォルト `holidays_acquisition`）。

## 3. モデル設計（`requirements.md` セクション4 準拠）

`app/models.py` に 2 テーブルのみ定義。旧モデルは流用しない。

```python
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

注意点:
- 初回 `changed_day` が `start_day` と同値であることは**アプリ側の登録処理で担保**（DB 制約では持たせない。要件どおり）。
- `contract_type` は文字列保存（例 `"8h"`）。数値への変換はアプリ側（本フェーズでは変換ロジックを含めない）。
- `paid_holidays_log` 等は作らない。

## 4. マイグレーション設計

`alembic/env.py` を編集:
- `from app.config import settings`、`from app.models import Base`（import 順で循環回避: `models` は `app.database` だけに依存）。
- `target_metadata = Base.metadata`。
- offline / online 双方で、`config.set_main_option("sqlalchemy.url", settings.sqlalchemy_database_uri)` を実行し `.ini` のプレースホルダを上書き。
- `alembic/versions/` に初期マイグレーションを作る（`uv run alembic revision --autogenerate`、実DBへ接続できる前提）。FK: `contract_type_log.staff_id` → `staff_info.staff_id`。
- 生成が不安定な場合は手書きで `upgrade()` に `op.create_table("staff_info"...)` / `op.create_table("contract_type_log", ..., sa.ForeignKeyConstraint(...))`、`downgrade()` に逆順 `drop_table` を記述。

## 5. 変更ファイル一覧

| ファイル | 操作 |
| :--- | :--- |
| `app/config.py` | **新規** — Settings（DB 接続設定 + URI 組み立て） |
| `app/database.py` | **編集** — engine / SessionLocal / Base 定義 |
| `app/models.py` | **編集** — 2 モデル定義 |
| `alembic/env.py` | **編集** — target_metadata と sqlalchemy.url を設定から供給 |
| `alembic/versions/<rev>_create_staff_info_and_contract_type_log.py` | **新規** — 初期マイグレーション |
| `.gitignore` | **編集** — `.env` を追記（`*.env` / `.env`） |
| `.env.example` | **新規** — コミット可能な接続情報の雛形（実値なし） |
| `tests/test_models_def.py` | **新規** — モデル定義が要件と一致することの単体テスト |

## 6. 検証・テスト

`tests/` に `conftest.py` 等は不要。実DBへ依存しない単体検証と、実DBを使う統合検証を分ける。

### 6.1 単体（MySQL 不要）
- `pytest tests/test_models_def.py` — `StaffInfo` / `ContractTypeLog` の `__tablename__`・カラム名・型・`nullable`・PK/FK が `requirements.md` セクション4 と一致すること。
- `Settings` の URI 組み立て: 環境変数（または `.env`）を与えて生成した URI が期待形式と一致すること（`DB_NAME` デフォルトが `holidays_acquisition` であること）。

### 6.2 統合（`.env` の実値で MySQL に接続）
- `uv run alembic upgrade head` が成功する。
- 作成テーブルが `staff_info` / `contract_type_log` の**ちょうど 2 つ**であること（`information_schema.tables` または `inspect(engine).get_table_names()` で確認）。
- カラム名・型・制約が要件と一致。
- `uv run alembic downgrade base` で 2 テーブルが消える。
- 再度 `uv run alembic upgrade head` で再作成できる（upgrade/downgrade の往復確認）。
- `uv run alembic current` で head が表示される。

## 7. リスク・トレードオフ・未確定事項

1. **MySQL がローカルに未稼働 / `.env` 未作成**の場合、統合検証はブロックされる。その場合 `--sql` オフライン生成の健全性確認と `pytest`（単体）までを行い、corder は実DB接続の欠如を正直に報告する（成果物の捏造はしない）。
2. **autogenerate 依存**: 実DBへ接続できないと `--autogenerate` は使えない。その場合は手書きマイグレーションを採用し、`pytest` のモデル定義テストと照合して型を担保する。
3. **テーブル名の大文字小文字**: テーブル名は要件表どおり小文字 `staff_info` / `contract_type_log` を明示。
4. **`app/app.past/` は最終手段の参考のみ**。マイグレーション・モデルの実装に旧モデル由来の断片を流用しない。

## 8. 完了条件（Issue #2 の Acceptance Criteria 対応）

- [ ] DB 接続が `.env`（手動）+ pydantic-settings で設定済み（`.env` は git 管理外）
- [ ] `staff_info` / `contract_type_log` のモデルが定義済み
- [ ] Alembic マイグレーション実装済みで `upgrade head` / `downgrade base` が動作確認済み
- [ ] テーブル構造が `requirements.md` セクション4 と一致（単体テストで固定）
- [ ] 2 テーブル以外が作られていない（統合検証で確認）