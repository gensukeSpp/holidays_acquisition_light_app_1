# Issue #1 実装タスク — ライブラリインストールと開発環境の構築

> **For Hermes:** 実行手順書。方針・背景・検証・リスクの全体像は `plan.md` を参照。タスクは corder が順に実行する。

> **コミット方針（必須）:** タスク毎にファイルを編集した際は、そのタスク完了時に**都度** `git add` + `git commit` を行う。1 タスク＝1 コミットを基本とし、コミットメッセージは `type: 概要`（例 `feat: add runtime dependencies to pyproject.toml`）とし、issue 対応なら先頭に `Issue #1:` を添える。コミット・push の実行可否はユーザー事前確認（外部副作用のため）。

---

## タスク

### Task 1: 本番依存を pyproject.toml へ追加

**Objective:** Issue #1 セクション1の本番依存 8 件を `[project.dependencies]` へ uv add で追加する。

**Files:**
- Modify: `pyproject.toml`（uv add が自動更新）
- Modify: `uv.lock`（uv add が自動更新）

**Steps:**
1. venv を正しく有効化：
   ```bash
   cd /home/nabu_dvl/workspace/acquisition_holidays/normal
   source .venv/bin/activate
   which python   # `.../normal/.venv/bin/python` を指すことを確認。
   # 親ディレクトリ .venv を拾う場合は .venv/bin/python -m ... で実行するか、`uv venv --python 3.13` で作り直す（AGENTS.md 2.参照）
   ```
2. 依存追加（バージョンは issue 表の下限を尊重し、uv が許容する最新を解決）：
   ```bash
   uv add "fastapi>=0.115" "uvicorn>=0.34" "jinja2>=3.1" "python-multipart>=0.0.20" \
     "sqlalchemy>=2.0" "pymysql>=1.1" "alembic>=1.14" "pydantic>=2.10" "pydantic-settings>=2.7"
   ```
3. 検証：
   ```bash
   grep -A20 "\[project.dependencies\]" pyproject.toml   # 9件（解析2件＋本番8件）が並ぶ
   uv lock --check                                        # ロック整合
   ```
   期待: pyproject.toml の dependencies に上記 8 パッケージが追加され、`uv lock --check` が成功。
4. **commit:** 本タスクで編集した `pyproject.toml`, `uv.lock` を `git add` して commit（コミット方針参照）。

### Task 2: dev 依存（dependency-groups）を追加

**Objective:** Issue #1 セクション2の開発依存 3 件（pytest / httpx / ruff）を dev グループとして追加。

**Files:**
- Modify: `pyproject.toml`
- Modify: `uv.lock`

**Steps:**
1. 追加：
   ```bash
   cd /home/nabu_dvl/workspace/acquisition_holidays/normal
   source .venv/bin/activate
   uv add --dev pytest httpx ruff
   ```
2. 検証：
   ```bash
   grep -A8 "\[dependency-groups\]" pyproject.toml   # dev = ["pytest", "httpx", "ruff"] が入る
   ```
   期待: `[dependency-groups]` に dev グループが定義され、中身に pytest/httpx/ruff が含まれる。
3. **commit:** 本タスクで編集した `pyproject.toml`, `uv.lock` を `git add` して commit。

### Task 3: uv sync で環境同期

**Objective:** `uv sync` により pyproject.toml / uv.lock どおりに依存を解決・インストールし、`uv tree` で確認できる状態にする。

**Files:** `.venv`（uv sync が更新・作成。コミット対象外）

**Steps:**
1. 同期：
   ```bash
   cd /home/nabu_dvl/workspace/acquisition_holidays/normal
   source .venv/bin/activate
   uv sync
   ```
   期待: 0 exit。依存解決メッセージ、なしで完了（もしくはインストール進行）。
2. 確認：
   ```bash
   uv tree | grep -E "fastapi|uvicorn|jinja2|sqlalchemy|pymysql|alembic|pydantic|pytest|httpx|ruff"
   ```
   期待: 本番 8 件と dev 3 件がツリーに現れる。
3. 検証（venv activate 後の VIRTUAL_ENV 問題への対処も確認）：
   ```bash
   which python
   python -c "import fastapi, sqlalchemy, pydantic, alembic; print('imports OK')"
   ```
   期待: `imports OK` と表示。`which python` が `.../normal/.venv/bin/python` を指す。
4. **commit:** `.venv` はコミット対象外（gitignore）。このタスクで追加コミットが必要なファイルが無ければ commit 不要（Task 1・2 の依存変更を反映した検証のみ）。

### Task 4: Alembic 初期化

**Objective:** `alembic init alembic` で alembic ディレクトリと alembic.ini を生成し、versions/ を作る。

**Files:**
- Create: `alembic.ini`（ルート）
- Create: `alembic/env.py`, `alembic/script.py.mako`, `alembic/versions/.gitkeep`（または空相当）

**Steps:**
1. 初期化：
   ```bash
   cd /home/nabu_dvl/workspace/acquisition_holidays/normal
   source .venv/bin/activate
   uv run alembic init alembic
   ```
   期待: `alembic.ini` と `alembic/env.py` が生成される。
2. `versions/` の存在確認（alembic 1.20 は自動生成）：
   ```bash
   ls alembic/versions/ 2>/dev/null || mkdir -p alembic/versions
   ```
   期待: `alembic/versions/` が存在（空でも可。.gitkeep で保持を推奨）。
3. DB URI は今回設定しない（Issue #1 は「後ほど設定（MySQL）」のため、alembic.ini の sqlalchemy.url プレースホルダのままで良い）。env.py の DB 接続実装は次フェーズ。
4. **commit:** 生成された `alembic.ini`, `alembic/`, `alembic/versions/.gitkeep` を `git add` して commit。

### Task 5: app/ ディレクトリ構成と FastAPI 起動確認

**Objective:** Issue #1 セクション5に示す app/ スケルトンを作成し、`uv run uvicorn app.main:app` で起動確認できる最小構成にする。

**Files:**
- Create: `app/__init__.py`（空）
- Create: `app/main.py` — FastAPI 最小アプリ
- Create: `app/templates/`（空、Jinja2 用。.gitkeep 推奨）
- Create: `app/schemas.py` — Pydantic スキーマ（今回は最小 Placeholder、将来的に input 検証）
- Create: `app/database.py` — DB 接続（今回は接続しない設定プレースホルダ。次フェーズ実装）
- Create: `app/models.py` — SQLAlchemy モデル（今回は定義なし/コメントのみ。次フェーズで staff_info 等を実装）

**app/main.py 実装例（最小、corder が実装）：**
```python
from fastapi import FastAPI

app = FastAPI(title="acquisition-holidays")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
```

**Steps:**
1. `app/main.py` を上記で作成。`app/__init__.py`, `app/templates/.gitkeep`, `app/schemas.py`, `app/database.py`, `app/models.py` を最小プレースホルダで作成（次フェーズ実装分はコメントで明示し、未使用機能は YAGNI のため import しない）。
2. `app/app.past/` には触れない（読み取り参考のみ）。
3. 起動確認（タイムアウト付きでヘルス確認）：
   ```bash
   cd /home/nabu_dvl/workspace/acquisition_holidays/normal
   source .venv/bin/activate
   uv run uvicorn app.main:app --port 8000 &
   curl -s http://127.0.0.1:8000/health
   ```
   期待: `{"status":"ok"}` または同等の JSON が返る。確認後プロセス停止（テストに使う場合のみ。常駐は不要）。
4. ルートの `main.py`（Hello, world）は Issue #1 の対象外。現状のまま維持（置き換えない）。
5. **commit:** 作成した `app/` 配下のファイルを `git add` して commit。

### Task 6: E2E 検証と Issue #1 完了条件の反映

**Objective:** 完了条件をすべて確認し、Issue #1 のチェックボックスを更新して完了報告する。

**Steps:**
1. 検証コマンド：
   ```bash
   cd /home/nabu_dvl/workspace/acquisition_holidays/normal
   source .venv/bin/activate
   # 1 pyproject.toml に全依存
   grep -cE "fastapi|uvicorn|jinja2|sqlalchemy|pymysql|alembic|pydantic-settings" pyproject.toml
   # 2 .venv activate 可能（Task 3 の which python / import 確認を再実行）
   # 3 uv tree で主要パッケージ確認（Task 3 を実行）
   # 4 Alembic 初期化済み（alembic.ini 存在）
   ls alembic.ini alembic/versions >/dev/null && echo "alembic OK"
   # 5 app/ 構造と起動（Task 5 で確認済み）→ ヘルスチェック再実行
   ```
   期待: 全 5 項目が pass。
2. Issue #1 のチェックボックスを完了状態へ（**corder の承認後**）：
   ```bash
   cd /home/nabu_dvl/workspace/acquisition_holidays/normal
   gh issue view 1 --json body --jq .body   # 現行本文を取得して編集の可否を確認
   ```
   チェックボックス更新は本文編集（外部書き込み）のため、ユーザーに実行の事前確認を取ってから `gh issue edit 1 --body-file ...` で更新。コミット・push が不要なら行わない。
3. **commit:** 検証の過程で修正したファイルがあれば `git add` して commit（新規コード変更が無ければ不要）。