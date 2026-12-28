# Issue #2 検証・テスト計画（test-plan）— 実DB 統合検証と仕上げ

> **For Hermes:** `tasks/issue_2/implementation-tasks.md`（Task 1〜5: コーディング）の続き。本ファイルは Task 6〜8。承認後に corder が実行。corder は報告の際、本ファイルの実測出力（ターミナルログ）を必ず添付する（捏造しない）。

前提: `.env` はユーザーが手動用意済み（`DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` / `DB_NAME`）。マイグレーション Task 5 が完了済み。

**コミット規約（必須）:** コード生成を伴う Task（6 の単体テスト追加等）は完了ごとに随時コミットする。状態確認のみの Task（8）ではコミットせず、集めた実測ログをそのまま報告材料とする。原則 1 タスク = 1 コミット。

---

## Task 6: 実DB での統合検証（upgrade / downgrade 往復）

**Objective:** `.env` の実値で MySQL に接続し、Issue #2 の完了条件を実測で満たす。

**Step 1:** `.env` が存在することを確認。

```bash
cd /home/nabu_dvl/workspace/acquisition_holidays/normal
ls -la .env
```

Expected: `.env` が存在（無ければ実DB検証はブロック。corder はユーザーに `.env` 作成を依頼する）。

**Step 2:** `alembic upgrade head` を実行。

```bash
.venv/bin/python -m alembic upgrade head
```

Expected: 成功（INFO ログに migration 適用が表示される）。

**Step 3:** 事業テーブルが**ちょうど 2 つ**であることと構造を確認（`alembic_version` は Alembic の管理テーブルで対象外のため除く。`alembic upgrade head` 実行後には常に存在する）。

```bash
.venv/bin/python - <<'PY'
from sqlalchemy import inspect
from app.database import engine

insp = inspect(engine)
all_names = set(insp.get_table_names())
business = sorted(all_names - {"alembic_version"})
print("all tables:", sorted(all_names))
print("business tables:", business)
assert business == ["contract_type_log", "staff_info"], business
for name in business:
    cols = insp.get_columns(name)
    print(name, [(c["name"], c["type"].__class__.__name__, c["nullable"]) for c in cols])
    print(name, "pk:", insp.get_pk_constraint(name)["constrained_columns"])
print("fks:", [(f["constrained_columns"], f["referred_table"], f["referred_columns"]) for f in insp.get_foreign_keys("contract_type_log")])
print("VERIFY_OK")
PY
```

Expected:
- `business tables: ['contract_type_log', 'staff_info']`（`alembic_version` を除いて 2 つのみ）
- `staff_info`: `staff_id`(INTEGER PK)/`start_day`(DATE)、pk `['staff_id']`
- `contract_type_log`: `id`(INTEGER PK)/`staff_id`(INTEGER)/`contract_type`(VARCHAR)/`changed_day`(DATE)、pk `['id']`
- `fks`: `[(['staff_id'], 'staff_info', ['staff_id'])]`

**Step 4:** ダウングレードで破棄できることを確認。

```bash
.venv/bin/python -m alembic downgrade base
```

その後 Step 3 の inspect で `get_table_names()` が `[]` であることを確認。

**Step 5:** 再アップグレード（往復確認）。

```bash
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m alembic current
```

Expected: `current` が `<rev> (head)` を表示。

**Step 6:** 全単体テストのパスを確認。

```bash
cd /home/nabu_dvl/workspace/acquisition_holidays/normal
.venv/bin/python -m pytest -q
```

Expected: all passed（`test_config.py` + `test_models_def.py`）。

## Task 7: `.env` を git 管理外にし、`.env.example` を追加

**Objective:** 認証情報がコミットされないことを担保する。

**Files:**
- Modify: `.gitignore`
- Create: `.env.example`

**Step 1:** `.gitignore` に追記:

```
# Local environment variables (manual, never commit)
.env
*.env
```

**Step 2:** `.env.example`（コミット可、実値なし）:

```
# コピーして .env を作成し、実際の値を設定（.env は git 管理外）
DB_USER=root
DB_PASSWORD=your_password
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=holidays_acquisition
```

**Step 3:** 追跡対象外の確認。

```bash
git check-ignore .env
git status --porcelain
```

Expected: `check-ignore` が `.env` を返し、`status` に `.env` が現れない。

**Step 4:** `git add .gitignore .env.example && git commit -m "chore: gitignore .env and add .env.example"`

## Task 8: 最終確認・報告材料

**Objective:** すべての完了条件を満たし、実測結果を揃えて user に報告する。

**Step 1:** Issue #2 の完了条件を機械的に照合:

- [ ] DB 接続が `.env`（手動）+ pydantic-settings で設定済み（`.env` は git 管理外）
- [ ] `staff_info` / `contract_type_log` のモデルが定義済み（`pytest tests/test_models_def.py` が通る）
- [ ] Alembic マイグレーションが実装済みで `upgrade head` / `downgrade base` が往復確認済み
- [ ] テーブル構造が `requirements.md` セクション4 と一致（Task 6 Step 3 の inspect 出力）
- [ ] 2 テーブル以外が作られていない（`get_table_names() == ["contract_type_log", "staff_info"]`）

**Step 2:** 報告用に実測ログを集める。

```bash
cd /home/nabu_dvl/workspace/acquisition_holidays/normal
git log --oneline -6
git status --porcelain
.venv/bin/python -m pytest -q
.venv/bin/python -m alembic current
```

**Step 3:** コミット＆プッシュなどは corder が行う（planner は実行しない）。ユーザーへは、上記の実測出力（upgrade/downgrade ログ・inspect 出力・pytest 結果・git log）を添えて完了報告する。

---

## 検証で使うコマンド集（corder 用クイックリファレンス）

```bash
# マイグレーション適用 / 巻き戻し / 状態
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m alembic downgrade base
.venv/bin/python -m alembic current

# 単体テスト（MySQL 不要）
.venv/bin/python -m pytest tests/test_config.py tests/test_models_def.py -q

# 全テスト
.venv/bin/python -m pytest -q
```