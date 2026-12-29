# P1-1 実装タスク

> 実行前提: ユーザー承認後に corder が実施する。

## Task 1: URI 組み立てを SQLAlchemy URL APIへ変更

**Objective:** パスワード内の予約文字を SQLAlchemy に安全にエンコードさせる。

**Files:**
- Modify: `app/config.py`

**Steps:**
1. `from sqlalchemy.engine import URL` を追加する。
2. `sqlalchemy_database_uri` プロパティを `URL.create(...)` で組み立てる。
3. `render_as_string(hide_password=False)` を返す。
4. 既存のユーザー名・ホスト・ポート・DB 名・`charset=utf8` 指定を維持する。

**Acceptance:** URI が文字列として生成され、特殊文字が URL 内で安全に表現される。

## Task 2: Alembic の ConfigParser `%` 補間を `%%` で安全化

**Objective:** `%` を含むレンダリング済み URI を Alembic に渡しても起動できるようにする。

**Files:**
- Modify: `alembic/env.py`

**Steps:**
1. `settings.sqlalchemy_database_uri` を取得する。
2. `.replace("%", "%%")` を適用した値を `config.set_main_option("sqlalchemy.url", ...)`へ渡す。
3. offline/online の両方で既存の取得経路を維持する。
4. 文字列置換以外の設定処理は変更しない。

**Acceptance:** ConfigParser の補間エラーが発生せず、取得時に元の `%` が戻る。

## Task 3: 特殊文字パスワードの単体回帰テストを追加

**Objective:** P1-1 の誤接続・起動不能を将来の変更から守る。

**Files:**
- Modify: `tests/test_config.py`

**Steps:**
1. パスワード `"p@ss/w#rd%1?x:y"` を設定する。
2. `_env_file=None` を指定して `Settings` を生成する。
3. `sqlalchemy.engine.make_url(s.sqlalchemy_database_uri)` で解析する。
4. 以下を検証する。
   - `url.password == password`
   - `url.host == configured_host`
   - `url.port == configured_port`
   - `url.database == configured_database`
5. ConfigParser または Alembic `Config` の方式で、`set_main_option` に `%%` エスケープした URI を渡し、`get_main_option` が元の URI を返すことを検証する。

**Acceptance:** 設定文字列を解析しても host/database がパスワード記号に巻き込まれない。

## Task 4: Alembic offline 起動回帰を検証

**Objective:** `%` を含む URI でも Alembic 自体が起動し、DDL を生成できることを確認する。

**Files:** なし（テスト実行のみ）

**Steps:**
1. リポジトリルートで venv を有効化する。
2. 特殊文字パスワードを環境変数で指定し、以下を実行する。
   ```bash
   DB_PASSWORD='p@ss/w#rd%1?x:y' .venv/bin/alembic upgrade head --sql
   ```
3. コマンドが終了コード 0 で完了し、`staff_info` と `contract_type_log` の作成 DDL を含むことを確認する。
4. 必要ならテストに subprocess として組み込み、単独で再現可能にする。

**Acceptance:** Alembic が ConfigParser/URL エラーで停止しない。

## Task 5: 回帰テストと品質検証

**Objective:** 修正が既存機能を壊していないことを確認する。

**Files:** なし（検証のみ）

**Steps:**
1. 対象テスト:
   ```bash
   source .venv/bin/activate
   pytest tests/test_config.py -q
   ```
2. 全テスト:
   ```bash
   pytest
   ```
3. Ruff:
   ```bash
   ruff check .
   ruff format --check .
   ```
4. 必要な場合は作業前に `.venv/bin/python` の起動先を確認し、`python` が venv 外を指すなら `.venv/bin/python -m pytest` を使う。

**Acceptance:**
- 対象テスト、全 pytest、Ruff check/format check が成功する。
- P1-1 の修正のみが差分の主内容である。
