# 開発環境セットアップ仕様（environment-setup-spec）

- **対応 Issue:** [#1 【環境整備】ライブラリインストールと開発環境の構築](https://github.com/gensukeSpp/holidays_acquisition_light_app_1/issues/1)
- **実装済み:** 2026-12-24（コミット 3f0a2a8 / e26ec8d / e9b01bf / cb5fa99）
- **正本:** `AGENTS.md`（リポジトリ規約）、`requirements.md`（要件）

## 1. 目的・スコープ

年休付与計算アプリ（FastAPI + htmx）の開発に必要なライブラリを `uv` で
`pyproject.toml` に定義し、`uv sync` で同期できる開発環境 plus、
Alembic 初期化と `app/` ディレクトリの最小スケルトンを提供する。

スコープ外（次フェーズ）: DB 接続・テーブル作成（マイグレーション）、
年休計算ロジック、UI（htmx 一覧・登録フォーム）。

## 2. 依存関係（pyproject.toml）

パッケージの追加・変更は `uv add` / `uv add --dev` で行う
（`uv pip install` は不使用。`pyproject.toml` と `uv.lock` が自動更新される）。

### 2.1 本番依存（`[project.dependencies]`）

| パッケージ | 下限バージョン | 用途 |
|------------|---------------|------|
| fastapi | >=0.115 | Web フレームワーク |
| uvicorn | >=0.34 | ASGI サーバー |
| jinja2 | >=3.1 | テンプレートエンジン（htmx） |
| python-multipart | >=0.0.20 | Form データ解析 |
| sqlalchemy | >=2.0 | ORM |
| pymysql | >=1.1 | MySQL ドライバー |
| alembic | >=1.14 | データベースマイグレーション |
| pydantic | >=2.10 | バリデーション |
| pydantic-settings | >=2.7 | 設定管理 |

既存の解析ツール依存（`better-code-review-graph`, `code-review-graph`）は
そのまま維持する。

### 2.2 開発依存（`[dependency-groups]` の dev グループ、PEP 735）

| パッケージ | 用途 |
|------------|------|
| pytest | テストフレームワーク |
| httpx | テスト用 HTTP クライアント |
| ruff | リンター・フォーマッター |

`uv sync` はデフォルトで dev グループもインストールするため、追加フラグは不要。

### 2.3 ロックファイルの扱い

`uv.lock` は本リポジトリの `.gitignore` で除外されており、git 管理対象外
（既存の規約）。`uv lock --check` で整合性を確認する。

## 3. venv 環境

- Python 3.13.11（`.python-version` = `3.13`）、venv 作成は `uv venv --python 3.13`。
- `source .venv/bin/activate` 後、`which python` が
  `.../acquisition_holidays/normal/.venv/bin/python` を指すこと。
  - 注意: 過去に activate スクリプトの `VIRTUAL_ENV` が親ディレクトリの
    存在しない `.venv` を指す stale 状態が発生した。再発時は
    `rm -rf .venv && uv venv --python 3.13 && uv sync` で作り直す
    （AGENTS.md セクション2 参照）。
- 環境の同期・実行は `uv sync` / `uv run` を使う。

## 4. Alembic

- `uv run alembic init alembic` により以下を生成済み:
  - `alembic.ini`（プロジェクト直下）
  - `alembic/env.py`, `alembic/script.py.mako`, `alembic/versions/`
- `sqlalchemy.url` はプレースホルダのまま。MySQL 接続先の実設定と
  テーブル作成マイグレーションは次フェーズ（DB 実装 Issue）で行う。

## 5. app/ ディレクトリ構成

```
app/
├── __init__.py      # パッケージマーカー
├── main.py          # FastAPI アプリ（/health エンドポイント）
├── schemas.py       # Pydantic スキーマ（次フェーズ実装・現状はコメントのみ）
├── database.py      # DB 接続（次フェーズ実装・現状はコメントのみ）
├── models.py        # SQLAlchemy モデル（次フェーズ実装・現状はコメントのみ）
└── templates/       # Jinja2 テンプレート（空、.gitkeep で保持）
```

- `app/main.py` は `FastAPI(title="acquisition-holidays")` と
  `GET /health` → `{"status": "ok"}` のみを提供する。
- 次フェーズ実装分はコメントで明示し、未使用機能は import しない（YAGNI）。
- `app/app.past/` は読み取り参考専用。新コードから import・修正しない。
- ルートの `main.py`（Hello, world）は対象外として現状維持。

## 6. 起動方法

```bash
cd /home/nabu_dvl/workspace/acquisition_holidays/normal
source .venv/bin/activate
uv run uvicorn app.main:app --port 8000
# 別シェル: curl http://127.0.0.1:8000/health  → {"status":"ok"}
```

## 7. 検証基準（完了条件）

1. `pyproject.toml` に本番依存 9 件＋解析ツール 2 件、dev グループ 3 件が定義され、
   `uv lock --check` が成功する。
2. `source .venv/bin/activate` でアクティベートでき、`which python` が
   プロジェクト内 `.venv/bin/python` を指す。`import fastapi, sqlalchemy,
   pydantic, alembic, ...` が成功する。
3. `uv tree` に本番・dev の主要パッケージが現れる。
4. `alembic.ini` / `alembic/env.py` / `alembic/versions/` が存在する。
5. `uv run uvicorn app.main:app` で起動し、`GET /health` が HTTP 200
   `{"status":"ok"}` を返す。

## 8. 関連する次フェーズ

- DB テーブル実装: `staff_info` / `contract_type_log` の 2 テーブルのみ
  （`requirements.md` セクション4、`AGENTS.md` セクション5）。
  `paid_holidays_log` 等は現フェーズで作らない。