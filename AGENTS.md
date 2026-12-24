# AGENTS.md — 年休付与計算アプリ

AI が実装・テスト時に守るルール。詳細な要件は `requirements.md`、付与基準表は `holidays_acquisition_table.md` を正とする。

## 1. 禁止事項（必ず守る）

- `app/app.past/` は**読み取り参考のみ**。import・コピペ移植・リファクタリング・修正・テスト対象化は禁止。旧 DB モデル（`db.session` / `Attendance` / `StaffJobContract` 等）も流用しない。
- `../年休付与一覧.png` を実行時・実装時に再読込（OCR・画像参照）しない。マスタは `holidays_acquisition_table.md` を SSOT としてコード内に定数化し、単体テストで固定する。
- 永続化テーブルは `staff_info` と `contract_type_log` の 2 つのみ。`paid_holidays_log` 等の将来テーブルは現フェーズで作らない（拡張を妨げない設計だけ意識する）。
- 繰り越し・使用済み年休・残日数計算は実装しない（非スコープ）。
- `date.today()` に計算ロジックを直接依存させない。基準日（`today`）は引数で注入し、テストで固定日付を渡せるようにする（旧コードは `date.today()` 直参照でテスト困難だった）。
- `app/app.past/` の挙動をそのまま正とみなさない。要件と矛盾する箇所は下記「落とし穴」を確認し、要件側を優先する。

## 2. コマンド

`uv` / `pytest` 等は必ず venv をアクティベートしてから実行する。

```bash
cd /home/nabu_dvl/workspace/acquisition_holidays/normal
source .venv/bin/activate

uv add <package>            # 通常の依存追加（uv pip install は使わない）
uv add --dev <dev-package>
pytest                      # 全テスト
pytest tests/test_xxx.py -q
```

- パッケージ追加は `uv add ...` を優先（`pyproject.toml` と `uv.lock` を更新するため）。
- 実環境メモ（検証済み）:
  - 現時点の `.venv` には `pytest` / `fastapi` / `pydantic` / `alembic` 等が未インストール。着手時に `uv add` で追加する。
  - `.venv/bin/activate` の `VIRTUAL_ENV` が親ディレクトリ（`.../acquisition_holidays/.venv`）を指しており、activate 後に `python` が pyenv の shim を拾って `pyenv: version 3.13 is not installed` で落ちる。activate 後に `which python` が `.../normal/.venv/bin/python` を指すことを確認し、指さない場合は `.venv/bin/python -m pytest` で実行するか、`uv venv --python 3.13` で作り直す。

## 3. ドメインの落とし穴

- **付与日**: 毎年 4/1・10/1。入職月が 10,11,12,1,2,3 → 4月付与、4〜9月 → 10月付与。
- **第一週判定**: 入職日がその月の第一週でなければ**翌月入職扱い**。3月・9月は付与月（4月/10月）が切り替わるため境界テスト必須。旧コードの判定が2種類あり不整合（`get_calendar_nth_dow(...) != 1` で翌月扱い／`cure_base_day` は `>= 5` で翌月扱い）。実装前に「第一週」の定義を1つに確定し、テストで明文化する。旧 `new_calendar.py` の週番号計算は週始まりを日曜（`firstweekday=6`）としている。
- **付与日と日数更新日は別物**。混同しない。
- **入職日付与（入職〜初回付与の間隔）**: 1ヶ月以内 → 0日、2〜3ヶ月 → 1日、4ヶ月以上 → 2日。旧コードは月初に丸めた月数差（`monthmod`）で判定していた。
- **入職半年未満の換算**: 実績勤務日数 × 12 ÷（入職月〜基準月の月数）を四捨五入して A〜E 判定へ。丸めは Python の `round()`（銀行丸め、2.5→2）なので、四捨五入ルールを明示してテストで固定する。月数が 0 のゼロ除算扱いも決める。
- **3月・9月の途中入職**: 旧コードは初回付与を A 区分の初回日数（10日）固定にする特例あり（`holiday_day_count.py:244-247`）。要件に明記がないため実装前に確認。
- **有効期間**: 年休は2年で消滅。過去2年分の付与期間を入力可能にする。2026年12月時点なら、10月付与は `2024-10-01〜2025-09-30` 以降、4月付与は `2024-04-01〜2025-03-31` 以降。選択期間リストは対象者の付与月と現在日から動的に生成。
- **次回付与の見込み**: 直近の付与月（2026年12月時点なら4月付与）のみ、3/31 または 9/30 時点を想定した見込み勤務日数で算出。
- **`acquisition_type.py` の扱い**: 旧実装の `AcquisitionType` は A〜E の日数表、`divide_acquire_type` は区分判定に対応しているが、`WorkdayType` に A が無く別判定、`AcquisitionType` の値は列名（0年6ヶ月〜6年6ヶ月）を持たない。流用せず、実装時に表との一致を検証した上で新規定数化する。6年6ヶ月超は最右列の値で頭打ち、48日未満は F/該当なし（0日）。

## 4. テスト必須項目（pytest）

年休計算ロジックは DB・FastAPI から分離した純粋関数/モジュールにし、以下の境界値テストを必須とする。

1. **マスタ表の全セル一致**: `holidays_acquisition_table.md` の A〜E × 全勤続列（0年6ヶ月〜6年6ヶ月）をそのまま期待値にした網羅テスト。定数と md が乖離したら落ちること。
2. **区分の下限・上限境界**: 47/48（F/E）、72/73（E/D）、120/121（D/C）、168/169（C/B）、216/217（B/A）、および 6年6ヶ月超の頭打ち。
3. **3月・9月の境界日**: 付与月の切り替わり（3月入職→4月付与、9月入職→10月付与）と第一週/第二週以降の扱い。月末・月初（3/1, 3/31, 9/1, 9/30 等）を含める。
4. **第一週判定**: 週始まりの定義、第1週・第2週・第5週などの境界。
5. **入職半年未満の12ヶ月換算**: 実績日数 × 12 ÷ 月数、丸め境界（.5 の扱い）、1ヶ月以内〜5ヶ月の各パターン、0除算ケース。
6. **入職日付与**: 1ヶ月以内 / 2ヶ月 / 3ヶ月 / 4ヶ月の各境界。
7. **有効期間の生成**: 基準日を固定して、4月付与・10月付与それぞれの過去2年分の選択リストと次回見込み対象を検証。
8. **区分判定と日数取得の分離**: 区分（A〜E/F）と、勤続年数列からの日数取得を別々に検証する。

`date.today()` をモックせずに済むよう、関数引数で基準日を受け取る設計にする。

## 5. 構成・実装方針

- スタック: Python 3.13.11 / uv / FastAPI + htmx / Pydantic / MySQL / Alembic / pytest。
- 層を分ける: `domain`（年休計算・マスタ定数・第一週判定、外部依存なし）／`models`・`repository`（SQLAlchemy、2テーブルのみ）／`web`（FastAPI + htmx、Pydantic で入力検証）。
- `staff_info(staff_id PK, start_day NOT NULL)`、`contract_type_log(id PK, staff_id FK, contract_type String(5) NOT NULL, changed_day NOT NULL)`。初回 `changed_day` は `start_day` と同値。`contract_type` は `"8h"`→`8` のように数値へ変換して扱う。
- Alembic マイグレーションは上記 2 テーブル分のみ。
- UI: 上 70% が一覧・算出、下 30% が登録フォーム。一覧の ID クリックで htmx により該当行直下に期間選択・勤務日数・算出ボタンをインライン展開。結果は付与年月日・付与日数・付与タイプ（A〜E）を表示。
- 将来の `paid_holidays_log` と勤務形態途中変更は現フェーズ非実装。ただし計算ロジックは期間・形態を引数で受け取れる形にしておき、後から差し込めるようにする。

---

## 6. 役割分担（planner / corder）

本リポジトリの作業は「planner（計画）」と「corder（実行）」の 2 役で分担する。守らなければならない境界は以下の通り。

### planner（計画のみ）

- 責務: 環境調査（読み取り・検索）、要件整理、承認用プラン（`.hermes/plans/`）の作成。
- 禁止: コード変更・mutating 系コマンド・外部アクション。GitHub への書き込み（issue 起票・編集）はもちろん、`git commit` / `git push` / デプロイ等も実行しない。
- 完了条件: プランを作成・保存し、ユーザーに内容を報告して実行可否を確認 → 承認されたら corder へ引き継ぐ。

### corder（実行）

- 責務: 承認されたプランの実装・テスト・検証、および外部副作用を伴う操作すべて。
- **issue の起票・編集は常に corder の役割**。planner は起票しない。
- 外部書き込み（gh issue create/edit、コミット、push、デプロイ等）の成功報告には、必ず実測した確認結果（取得した本文・URL・git 出力等）を添える。

### ハンドオフの流れ

1. ユーザーの依頼 → planner がプラン作成・保存。
2. planner がプラン概要を報告し、ユーザーに承認を仰ぐ。
3. 承認後、corder がプランに沿って実行（issue 起票・コード変更を含む）。
4. corder が検証結果を実測付きで報告。

---

## ツール選択ルール

このプロジェクトには4つのコード解析ツールが入っている。質問の種類で使い分ける

better-code-review-graph はアクション型の統合ツール構成。`query` / `review` / `security` に `action` パラメータを渡して使う

| 質問の種類 | 使うツール | 例 |
|-----------|-----------|-----|
| 意味・目的でコードを探す | better-code-review-graph `query`（`action=search`） | 「認証してる処理ある？」「エラーハンドリングどこ？」 |
| 変更の影響範囲 | better-code-review-graph `query`（`action=impact`） | 「この変更どこに影響する？」「blast radiusは？」 |
| 呼び出し元・依存の追跡 | better-code-review-graph `query`（`action=query`、pattern=callers_of 等） | 「verifyTokenの呼び出し元は？」「何に依存してる？」 |
| 定義元・実装クラス（行番号つき） | Serena `find_symbol` で位置を出し、必要なら `find_implementations` | 「NotificationChannelの定義元は？」「実装クラス一覧」 |
| 参照先の一覧（行番号つき） | Serena `find_symbol` → `find_referencing_symbols` | 「getConnectionを参照してるファイルは？」 |
| リネーム・シンボル編集 | Serena `rename_symbol` / `replace_symbol_body` | 「関数名を変えたい」「メソッドの中身を書き換えて」 |
| リポジトリ全体の構造・横断質問 | `/graphify query` | 「全体構成は？」「設計書とコードの関係は？」 |
| コード変更のレビュー | better-code-review-graph `review` | 「直近の変更をレビューして」 |
| セキュリティスキャン | better-code-review-graph `security`（`action=scan`） | 「脆弱性ない？」「セキュリティチェックして」 |

### 競合回避

- **「〜の処理ある？」「〜してるコードどこ？」にSerenaの `find_symbol` を使わない**。意味での検索は better-code-review-graph の `query`（`action=search`）を最初に使う
- Serena は **シンボル名が特定できている質問**（定義元・参照先・実装クラス・リネーム）にだけ使う
- **code-review-graph のツールは質問に使わない**。担当は pre-commit フックでレビュー用のコンテキストを供給すること
- 検索・影響範囲・レビューは code-review-graph と better-code-review-graph で機能が重複するが、**better-code-review-graph 側を使う**（重複する範囲ではセマンティック検索が強化されているため）
- Grep / Glob / Read はグラフツールで見つからないときの最終手段

### フォールバック

better-code-review-graph の `query`（`action=search`）が0件 ~~→ `/graphify query` で広域検索~~ → Serena `find_symbol`（部分一致）→ Grep / Glob / Read

### グラフの鮮度

- グラフは手動ビルド。ソース変更後は `graph(action="update", base="origin/main")` で差分更新する。初期化やスキーマ変更時のみ `graph(action="build", full_rebuild=true)`。
- `graph(action="stats")` の `Last updated` が作業時点より古い場合は更新してから使う。
- レビュー対象が未コミットの作業ツリーなら、base を指定して差分を明示する。
- **better-CRG の実 DB は `<repo>/.crg/graph.db`**（自前の `.gitignore` が `*` を無視するため git 追跡対象外。`graph.build`/`graph stats` が読み書きするのはこのファイルで、`.code-review-graph/` は参照しない）。CLI での更新・確認:
  ```bash
  # 差分更新（ソース変更後に実行。no git hooks のため手動）
  uvx --python 3.13 better-code-review-graph graph build --repo-root .
  # 全再構築（初回・大規模リファクタ・不整合時のみ）
  uvx --python 3.13 better-code-review-graph graph build --full-rebuild --repo-root .
  # 鮮度確認（Last updated を確認）
  uvx --python 3.13 better-code-review-graph graph stats --repo-root .
  ```
  stats の `Last updated` が作業時点より古い場合、または DB mtime と整合しない場合は更新してから使う。

### repo_root の明示（必須）

better-CRG の MCP ツール（`review` / `query` / `graph`）**すべてに `repo_root="<このリポジトリへの絶対パス>"` を必ず明示する**。
MCP stdio サーバは DB の場所を「サーバ自身の起動時 cwd」から決め（`find_repo_root(cwd)` → 無ければ `Path.cwd()`）、Hermes はそのサーバをプロファイルホームを cwd に起動するため、repo_root を省略するとサーバは `~/.crg/graph.db`（ホームの空 DB）を参照してしまう。リポジトリの `.crg/graph.db` には到達せず、ランの鮮度は無関係。
