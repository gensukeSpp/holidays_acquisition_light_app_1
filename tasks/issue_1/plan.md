# Issue #1 実装プラン — ライブラリインストールと開発環境の構築

> **For Hermes:** subagent-driven-development スキルでプランどおり実行する。プラン承認・実行は corder の役割。実行時の外部副作用（コミット等）の可否はユーザー事前確認。

**Goal:** Issue #1（【環境整備】ライブラリインストールと開発環境の構築）の完了条件をすべて満たす。uv 環境に必要なライブラリを `pyproject.toml` へ定義し、`uv sync` で同期・確認できる状態にする。

**Reference:** https://github.com/gensukeSpp/holidays_acquisition_light_app_1/issues/1 （書き換え済み uv 版）と、`AGENTS.md`（本リポジトリ規約）を正とする。

**Architecture:** `pyproject.toml` の [project.dependencies]（本番）と [dependency-groups].dev（開発、PEP 735）へ定義し、`uv sync` でインストール。DB 接続・Alembic・FastAPI アプリ本体（app/main.py 等）の実装は Issue #1 の完了条件のうち「app/ ディレクトリ構造が完成」に該当する最小スケルトンまで。

**Tech Stack:** Python 3.13.11 / uv 0.9.18 / FastAPI + uvicorn + jinja2 / SQLAlchemy 2 + PyMySQL + Alembic / Pydantic / pytest + httpx + ruff。

---

## 現状（2026-12-24 時点の実測）

- `pyproject.toml` dependencies: `better-code-review-graph>=3.21.0`, `code-review-graph>=2.4.0.1` のみ（解析ツール用）。
- `.python-version` = `3.13`。`.venv` 存在（cpython-3.13.11）。AGENTS.md の注意どおり、activate 後の VIRTUAL_ENV 問題に留意。
- `.venv` には既に target 依存の多くが入っている（alembic/jinja2/pydantic/pydantic-settings/sqlalchemy/uvicorn/httpx/python-multipart 等）。ただし**これらは解析ツールの推移的依存**であり、pyproject.toml に直接宣言されていない。本 Issue はトップレベル依存として明示する作業。
- `app/` には `app.past/`（読み取り専用）のみ。`app/main.py` 等は未作成。
- ルートに `main.py`（`def main()` の Hello のみ）あり。Issue #1 の「`uv run uvicorn app.main:app` で起動」は `app/main.py` の FastAPI アプリを指す。

## 前提・制約（AGENTS.md の遵守事項）

- パッケージ追加は `uv add` / `uv add --dev` を使う（`uv pip install` は使わない）→ `pyproject.toml` と `uv.lock` が自動更新される。**手書き編集を優先しない。**
- dev 依存は `[dependency-groups]`（PEP 735）の dev グループ。`uv sync` はデフォルトで dev グループをインストール。
- `app/app.past/` は読み取り参考のみ。新コードからの import・修正はしない。
- 永続化テーブルは Issue #1 のスコープ外（次フェーズ）。本 Issue では alembic init と app/ スケルトンのみ。
- `date.today()` 直依存は計算ロジックに入れない（本 Issue はスケルトンのみなので該当なし）。
- 進捗は Issue #1 のチェックボックスを随時更新（corder：外部書き込み）。
- **コミット方針:** タスク毎にファイルを編集した際は、都度 `git add` + `git commit` を実行する（詳細は `tasks.md` 冒頭参照）。コミット・push の可否はユーザー事前確認（外部副作用のため）。

## タスク一覧（実行手順は `tasks.md` 参照）

- **Task 1:** 本番依存を pyproject.toml へ追加
- **Task 2:** dev 依存（dependency-groups）を追加
- **Task 3:** uv sync で環境同期
- **Task 4:** Alembic 初期化
- **Task 5:** app/ ディレクトリ構成と FastAPI 起動確認
- **Task 6:** E2E 検証と Issue #1 完了条件の反映

---

## 変更ファイル一覧（予定）

- Modify: `pyproject.toml`, `uv.lock`
- Create: `alembic.ini`, `alembic/env.py`, `alembic/script.py.mako`, `alembic/versions/`
- Create: `app/__init__.py`, `app/main.py`, `app/schemas.py`, `app/database.py`, `app/models.py`, `app/templates/`
- 更新対象（外部）: GitHub Issue #1 のチェックボックス

## 検証・テスト

- `uv lock --check` が成功（Task 1）。
- `[dependency-groups]` dev に 3 件（Task 2）。
- `uv tree` に本番 8 + dev 3（Task 3）。
- `python -c "import ..."` が成功、`which python` が正しい venv（Task 3）。
- `alembic.ini` / `alembic/env.py` / `alembic/versions/` が存在（Task 4）。
- `uv run uvicorn app.main:app` のヘルスチェックが 200 相当（Task 5）。
- pyproject.toml・AGENTS.md の規約（uv add 使用、app.past 非操作）に違反していないこと。

## リスク・トレードオフ・未確定事項

1. **依存バージョン**: issue 表は `^0.115+` 等の下限表記。uv add では `>=0.115` で指定し、uv が最新を解決する。既に推移的に入っているパッケージとはバージョン衝突が起きうるが、uv.solution が自動で調整。
2. **ルート main.py の扱い**: 現状 Hello, world の `main.py` は Issue #1 の対象外。削除・置換はしない。混乱回避のため依存追加後に残すか、必要なら別 PR で整理（要確認）。
3. **alembic.ini の DB URI**: 今回はプレースホルダのまま。MySQL URI の設定とテーブル作成は次フェーズ（契約型 2 テーブルのマイグレーション）。
4. **app/main.py の /health**: 起動確認用の最小エンドポイント。実際の UI（htmx 一覧・登録フォーム）は次フェーズ。
5. **GitHub チェックボックス更新**: 外部書き込みのため、実行時点でユーザー確認。コミット・push の可否も同様。

---

*本ドキュメントは旧 `implementation_plan.md` を `plan.md`（方針・背景）と `tasks.md`（実行手順）に分割したもの。*