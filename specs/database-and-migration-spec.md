# データベース・マイグレーション実装仕様（database-and-migration-spec）

- **対応 Issue:** [#2 【DB】staff_info / contract_type_log テーブル実装と Alembic マイグレーション](https://github.com/gensukeSpp/holidays_acquisition_light_app_1/issues/2)
- **実装済み:** 2026-12-24（ブランチ `feature/db-table-and-migration/2`、コミット f66eda3 / 5d122a6 / 348cbdd / d8f8122 / 0b1d6be / db41588 / 2c8bacb）
- **正本:** `requirements.md` セクション4（データモデル）、`AGENTS.md`（リポジトリ規約）
- **設計・実装手順:** `tasks/issue_2/implementation-plan.md` / `implementation-tasks.md` / `test-plan.md`
- **リリース方針:** `specs/versions/v0.2.0-db-connection-and-migration.md`

## 1. 目的・スコープ

年休付与計算アプリで永続化する 2 テーブル（`staff_info` / `contract_type_log`）を
SQLAlchemy モデルとして定義し、MySQL への接続設定と Alembic マイグレーションで
テーブル作成・破棄を可能にする（`requirements.md` セクション4 準拠）。

スコープ外（次フェーズ）: 年休計算ロジック（domain）、UI（htmx 一覧・登録フォーム）、
`paid_holidays_log` 等の将来テーブル。繰り越し・残日数計算も非対象。

## 2. DB 接続設定（`app/config.py`）

- 接続情報は **`.env`（手動用意・git 管理外）** から読み込む。実値をリポジトリへコミットしない。
- pydantic-settings の `Settings`（`env_file=PROJECT_ROOT / ".env"`、`extra="ignore"`）で管理。
  環境変数は大文字小文字を区別せずマッチするため `.env` の `DB_USER` 等がフィールドへ入る。
- `.env` の解決基準は **プロジェクトルート**（`app/` の親ディレクトリ、`Path(__file__).resolve().parent.parent`）。
  ワーキングディレクトリに依存しないため、サブディレクトリや外部から pytest / alembic を起動しても
  正しい `.env` が読まれる（pr-4-review P2-2）。
- 接続 URI は **文字列フォーマットでなく、SQLAlchemy の `sqlalchemy.engine.URL.create` で
  コンポーネント単位に組み立て** `render_as_string(hide_password=False)` で描画する。書式は以下と等価:

  `mysql+pymysql://<user>:<password>@<host>:<port>/<name>?charset=utf8`

  - 各値は `.env`（または環境変数）の `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` / `DB_NAME` から供給。
    デフォルト: `root` / `127.0.0.1` / `3306` / `holidays_acquisition`。
  - パスワードに URL 予約文字（`@` `#` `?` `/` `:` 等）や `%` を含んでも、`URL.create` が成分単位で
    エンコードするため host / database が誤認されない（pr-4-review P1-1）。
  - `DB_PASSWORD` は必須。未設定・空文字のまま `Settings()` を生成すると
    pydantic の `ValidationError` で起動が止まる（root / 空パスワードでの誤接続を防ぐ
    fail-fast）。判定は `.env` の有無ではなく値で行うため、環境変数のみの運用
    （`.env` 無しの CI・コンテナ等）も許容する。
- `.env` の推奨内容（ルート直下 `.env.example` の実値なし版をコピー）:

  ```
  DB_USER=root
  DB_PASSWORD=your_password
  DB_HOST=127.0.0.1
  DB_PORT=3306
  DB_NAME=holidays_acquisition
  ```

- `app/config.py` は **遅延生成** とする（pr-4-review P3-1）。モジュールロード時には
  `Settings()` を実行せず、`@lru_cache(maxsize=1)` を付与した `get_settings()` が
  初回呼び出し時に生成して以降は同一インスタンスを返す。
  URI は `get_settings().sqlalchemy_database_uri` プロパティで提供する。
  import の副作用（`.env` の読み込み）が起きないため、テスト側で設定を差し替えやすい。

## 3. データベース基底（`app/database.py`）

- `@lru_cache(maxsize=1)` を付与した `get_engine()` が初回呼び出し時に
  `create_engine(get_settings().sqlalchemy_database_uri, echo=False)` でエンジンを
  遅延生成する（pr-4-review P3-1。import のみでエンジンは生成されない）。
- 同様に `@lru_cache(maxsize=1)` を付与した `get_session_local()` が
  `sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)` を遅延生成する。
- `class Base(DeclarativeBase)` — 全モデルの宣言的基底クラス（クラス定義のみで
  生成は伴わない）。

## 4. モデル（`app/models.py`）

`requirements.md` セクション4 どおり **2 テーブルのみ**。旧 `app/app.past/` のモデル
（`db.session` / `Attendance` / `StaffJobContract` 等）は流用しない。

### `staff_info`
| カラム | 型 | 制約 |
| :--- | :--- | :--- |
| `staff_id` | Integer | PK（自動採番しない。利用者が入力する業務 ID。pr-4-review P2-1） |
| `start_day` | Date | NOT NULL |

### `contract_type_log`
| カラム | 型 | 制約 |
| :--- | :--- | :--- |
| `id` | Integer | PK（サロゲートキー） |
| `staff_id` | Integer | FK（`staff_info.staff_id`）、NOT NULL |
| `contract_type` | String(5) | NOT NULL（例: `"8h"`, `"7h"`。数値変換はアプリ側） |
| `changed_day` | Date | NOT NULL（初回は `staff_info.start_day` と同値） |

注意点（実装どおり）:
- 初回 `changed_day` = `start_day` の一致は **DB 制約でなくアプリ側の登録処理で担保**する。
- `contract_type` は文字列で保存し、数値への変換はアプリ側で行う。
- `paid_holidays_log` 等は作らない。

## 5. Alembic マイグレーション

- `alembic/env.py`: `target_metadata = Base.metadata` とし、
  `config.set_main_option("sqlalchemy.url", get_settings().sqlalchemy_database_uri)` で
  `.ini` のプレースホルダを上書き（`.ini` の `sqlalchemy.url` はそのまま残す）。
  `from app.models import Base` を import して autogenerate を可能にする。
  - ConfigParser は `%` を補間エスケープとして解釈するため、`set_main_option` に渡す前に
    URI 内の `%` を `%%` に置換する（`get_main_option` 取得時に元の `%` に戻る）。これにより
    パスワードに `%` を含んでも Alembic が起動不能にならない（pr-4-review P1-1）。
- 初期マイグレーション: `alembic/versions/a5496a172f55_create_staff_info_and_contract_type_log.py`
  - `upgrade()`: `staff_info` → `contract_type_log` の順に `op.create_table`。FK は
    `sa.ForeignKey("staff_info.staff_id", name="fk_contract_type_log_staff_id")` と
    **FK 名を明示**する。`nullable=False`。
    MySQL の自動名（`<table>_ibfk_<n>`）ではオフライン生成（--sql）時に FK を特定して
    drop/create できないため、名前を固定する（pr-6-review P2）。
  - `downgrade()`: 逆順で `op.drop_table("contract_type_log")` → `op.drop_table("staff_info")`。
  - 初期リビジョンのため `down_revision = None`。
- 後続リビジョン: `alembic/versions/eb7ea86ea7ef_alter_staff_info_staff_id_no_.py`
  - `staff_info.staff_id` の AUTO_INCREMENT を解除する（pr-4-review P2-1。staff_id は
    利用者が入力する業務 ID のため DB では採番しない）。
  - MySQL では FK 先列の属性変更が `contract_type_log` の FK 制約と衝突するため
    （err 1833）、migration 内で FK を一旦外し、ALTER 後に同じ名前で再作成する。
  - FK 名の解決（pr-6-review P2）: オンライン実行時は `information_schema` で実際の
    FK 名を照会する。オフライン生成（--sql）では DB に接続せず照会できないため、
    初期リビジョンで明示付与した `fk_contract_type_log_staff_id` を使い、オフラインSQLにも
    FK の drop → `staff_info.staff_id` の ALTER → FK の再作成をこの順で出力する
    （生成SQLをそのまま MySQL へ適用可能。回帰テスト:
    `test_offline_ddl_drops_and_recreates_fk_around_staff_info_alter` /
    `test_offline_sql_applies_to_mysql`）。
  - head: `eb7ea86ea7ef`。

## 6. ファイル構成

```
app/
├── config.py        # 新規: DB 接続 Settings（.env / pydantic-settings、get_settings() で遅延生成）
├── database.py      # 編集: get_engine() / get_session_local()（遅延生成）/ Base
├── models.py        # 編集: staff_info / contract_type_log
└── ...
alembic/
├── env.py           # 編集: 自前の DB 設定へ配線
└── versions/a5496a172f55_create_staff_info_and_contract_type_log.py  # 新規
tests/
├── test_config.py        # 新規: URI 組み立て検証
└── test_models_def.py    # 新規: モデル定義（カラム・型・制約）検証
.env.example              # 新規: 接続情報の雛形（実値なし）／ .env は git 管理外
.gitignore                # 編集: .env / *.env を追記
```

## 7. 検証基準（完了条件）と実測結果

| 完了条件 | 実測結果 |
| :--- | :--- |
| DB 接続が `.env` + pydantic-settings で設定済み（`.env` は git 管理外） | `git check-ignore .env` → `.env`、`git status` に `.env` なし |
| 2 モデルが定義済み | `pytest tests/test_models_def.py -q` → 3 passed |
| Alembic マイグレーションで upgrade / downgrade が確認済み | `upgrade head` → `downgrade base` → `upgrade head` で往復成功 |
| テーブル構造が `requirements.md` セクション4 と一致 | inspect で確認（下記） |
| 2 テーブル以外が作られていない | 事業テーブル 2 つのみ（`alembic_version` を除く） |

実接続（MySQL `127.0.0.1:3306`）での実テーブル:
- `staff_info`: columns `staff_id`(INTEGER, NOT NULL) / `start_day`(DATE, NOT NULL)、PK `['staff_id']`
- `contract_type_log`: columns `id`(INTEGER, NOT NULL) / `staff_id`(INTEGER, NOT NULL) /
  `contract_type`(VARCHAR, NOT NULL) / `changed_day`(DATE, NOT NULL)、PK `['id']`、
  FK `(['staff_id'] → staff_info.['staff_id'])`
- `alembic upgrade head` 直後は Alembic 自身の管理テーブル `alembic_version` も存在するため、
  「事業テーブル = 2 つ」判定はこれを含めない。

単体テスト（実DB 不要）: `pytest -q` → 5 passed（config 2 + models 3）。

### 往復の再検証（pr-4-review P2-1 対応時、2026-12-28）

レビュー時点（2026-12-25）で「未検証」だった upgrade / downgrade 往復と採番状態を、
P2-1 対応時に実 MySQL で corder が再検証した（実測結果）:

- `alembic upgrade head` → `alembic downgrade -1` → `alembic upgrade head` の往復が成功。
- `information_schema.columns` を確認し、`staff_info.staff_id` の `EXTRA` が空（AUTO_INCREMENT 無し）、
  自動採番は `contract_type_log.id` のみ（`auto_increment`）であることを確認。

### 再実行手順（検証の再現）
```bash
cd /home/nabu_dvl/workspace/acquisition_holidays/normal
.venv/bin/python -m pytest -q                  # 単体テスト
.venv/bin/python -m alembic upgrade head       # 適用（実DB が必要）
.venv/bin/python -m alembic current            # eb7ea86ea7ef (head)
.venv/bin/python -m alembic downgrade base     # 破棄
.venv/bin/python -m alembic upgrade head       # 再作成
```

## 8. 関連する次フェーズ

- 年休計算ロジック（domain）: マスタ定数・第一週判定・区分判定を外部依存なしの純粋関数/モジュールとして実装。
- UI（htmx 一覧・登録フォーム）: FastAPI + htmx、Pydantic 入力検証。
- 将来: `paid_holidays_log` と期間途中の勤務形態変更（本フェーズでは設計のみ）。