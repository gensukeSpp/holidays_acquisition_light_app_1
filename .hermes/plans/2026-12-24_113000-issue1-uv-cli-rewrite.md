# Issue #1（環境整備）パッケージ扱いの uv 一本化リライト計画

> **For Hermes:** 実行時は subagent-driven-development スキルに従い、タスク単位で対応する。今回は GitHub 上の issue 本文の書き換えなので、承認後に corder 経由で `gh issue edit` を実行する。

**Goal:** `gh issue view 1`（gensukeSpp/holidays_acquisition_light_app_1）の「パッケージの扱い」から `pip` / `uv pip` を完全に除き、`uv`（`uv add` / `uv sync` / `uv run` / `uv tree`）に統一した本文へ書き換える。

**Architecture:** issue 本文（Markdown）の書き換えのみ。リポジトリのソースコード・pyproject.toml は変更しない。pyproject.toml のパッケージ定義そのもの（インストール作業）は本 issue のスコープであり、本文修正とは別に後続タスクで実施される。

**Tech Stack:** gh CLI（キーリング認証済み: gensukeSpp でログイン確認済み）、uv 0.9.18（本リポジトリで採用）。

---

## 現状（変更対象の正確な箇所）

`gh issue view 1` の本文（パッケージ関連のみ抜粋）:

1. セクション3「venv 環境の構築」:
   ```bash
   uv venv
   source .venv/bin/activate
   # 依存関係インストール
   uv pip install -e ".[dev]"
   ```
   → `uv pip install -e ".[dev]"` が **uv の pip 互換インターフェース**。除く対象。

2. セクション2「開発用依存関係」: `[project.optional-dependencies]` として追加と明記。

3. 完了条件に `pip list` で主要パッケージのインストール確認。→ `pip` コマンドそのもの。除く対象。

4. 完了条件: `main.py` から `uv run uvicorn app.main:app` で起動確認（既に uv なので維持）。

補足（リポジトリ事情、AGENTS.md より）:
- AGENTS.md が「パッケージ追加は `uv add ...` を優先（`uv pip install` は使わない）」「`uv add --dev <dev-package>`」と規定。
- uv 0.9.18 では `uv add --dev` は `[dependency-groups]` の dev グループ（PEP 735）に書く。`[project.optional-dependencies]`（extras）には書かないため、本文の定義箇所も dependency-groups に揃える。
- `uv sync` はデフォルトで dev グループも含めてインストールするので `--extra dev` フラグが不要になる。

## 提案アプローチ

rewritten issue 本文を一時ファイル `$TMPDIR/issue1-body.md` に書き、`gh issue edit 1 --body-file` で全差し替えする。`git` リポジトリへの変更・コミットは不要（issue 本文のみが成果物）。

## ステップバイステップ

### Step 1: 書き換え後の issue 本文を用意する

以下をそのまま `$TMPDIR/issue1-body.md` に保存する（実行時は write_file で作成）。

```markdown
## 概要

FastAPI + HTMX アプリケーションの開発に必要なライブラリのインストールと、venv 環境の整備を行います。
パッケージ管理は `uv`（`uv add` / `uv sync` / `uv run` / `uv tree`）に統一し、`pip` / `uv pip` は使用しません。

## やること

### 1. pyproject.toml の依存関係定義（本番依存）

以下を `pyproject.toml` の `[project.dependencies]` に追加:

| パッケージ | バージョン | 用途 |
|------------|-----------|------|
| fastapi | ^0.115+ | Web フレームワーク |
| uvicorn | ^0.34+ | ASGI サーバー |
| jinja2 | ^3.1+ | テンプレートエンジン (HTMX) |
| python-multipart | ^0.0.20+ | Form データ解析 |
| sqlalchemy | ^2.0+ | ORM |
| pymysql | ^1.1+ | MySQL ドライバー |
| alembic | ^1.14+ | データベースマイグレーション |
| pydantic | ^2.10+ | バリデーション |
| pydantic-settings | ^2.7+ | 設定管理 |

追加は `uv add <package>` で行う（`pyproject.toml` と `uv.lock` が自動更新される）。

### 2. 開発用依存関係

`[dependency-groups]` の dev グループ（PEP 735）として追加。追加は `uv add --dev <package>` で行う:

| パッケージ | 用途 |
|------------|------|
| pytest | テストフレームワーク |
| httpx | テスト用 HTTP クライアント |
| ruff | リンター・フォーマッター |

`uv sync` はデフォルトで dev グループもインストールするため、別途フラグは不要。

### 3. venv 環境の構築

```bash
# venv 作成
uv venv
source .venv/bin/activate

# 依存関係を pyproject.toml / uv.lock から同期インストール
uv sync
```

※ activate 後に `which python` が `.../normal/.venv/bin/python` を指すことを確認する（親ディレクトリの .venv を拾う問題への対策。AGENTS.md 参照）。

### 4. Alembic 初期化

```bash
alembic init alembic
```

- `alembic.ini` をプロジェクト直下に生成
- `versions/` ディレクトリの作成
- DB URI は後ほど設定（MySQL）

### 5. ディレクトリ構成の初期化

```
app/
├── __init__.py
├── main.py          # FastAPI アプリケーション
├── templates/       # Jinja2 HTML テンプレート
├── schemas.py       # Pydantic スキーマ
├── database.py      # データベース接続
└── models.py        # SQLAlchemy モデル
```

## 完了条件

- [ ] `pyproject.toml` に全依存関係が記載済み（`uv.lock` も更新済み）
- [ ] `.venv` が構築され、`source .venv/bin/activate` でアクティベート可能
- [ ] `uv tree` で主要パッケージがインストールされていることを確認
- [ ] Alembic が初期化済み
- [ ] `app/` ディレクトリ構造が完成し、`main.py` から `uv run uvicorn app.main:app` で起動できることを確認
```

変更点の要約:
- セクション2: `[project.optional-dependencies]` → `[dependency-groups]` の dev グループ（`uv add --dev` の実挙動に合わせる）
- セクション3: `uv pip install -e ".[dev]"` → `uv sync`（dev グループ込みで同期）
- 完了条件: `pip list` → `uv tree`
- 概要に「`pip` / `uv pip` は使用しません」を明記
- セクション1に `uv add` で追加する旨を明記

### Step 2: issue 本文を差し替える

```bash
cd /home/nabu_dvl/workspace/acquisition_holidays/normal
gh issue edit 1 --body-file "$TMPDIR/issue1-body.md"
```

### Step 3: 検証

```bash
# 差し替え後の本文を取得し、pip 系の文字列が残っていないことを確認
gh issue view 1

# pip / uv pip が本文から消えていることの機械的確認
gh issue view 1 --json body --jq .body | grep -nE "pip|uv pip" || echo "OK: pip は本文に存在しない"
```

期待結果: セクション3は `uv sync`、完了条件は `uv tree` になっている。`uv pip` の文字列が0件。

## 変更ファイル

- GitHub issue #1 の本文（リポジトリ外のリモートデータ。ローカルファイル変更なし）

## 検証・テスト

- `gh issue view 1` で本文全体を目視確認
- `grep -E "pip"` が0件であること
- `uv sync` / `uv tree` / `uv add --dev` の文言が存在すること

## リスク・トレードオフ・未確定事項

1. **dev 依存の定義方式**: 本プランは `[dependency-groups]`（PEP 735）へ変更する案。最小変更（`[project.optional-dependencies]` のまま `uv sync --extra dev`）も可能だが、AGENTS.md の `uv add --dev` と uv 0.9.18 の実挙動が dependency-groups のため、乖離を避けるなら本プランが正。
2. **完了条件の `uv tree`**: 表示はツリー形式（インストール済みパッケージの一覧）。`pip list` と等価なフラット一覧を見たい場合は `uv pip list` も存在するが、`pip` の文字を完全に除く方針に合わせ `uv tree` を採用。`uv tree` で出ない場合は `uv run python -c "import fastapi"` でも代替可能。
3. **本文のみ変更か**: issue 本文の書き換えのみをスコープとする。pyproject.toml への依存追加そのもの（issue の本来のタスク）は本変更の対象外。