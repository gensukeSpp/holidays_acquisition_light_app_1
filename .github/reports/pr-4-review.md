# PR #4 レビュー記録

- 対象: [DB] staff_info / contract_type_log テーブル実装と Alembic マイグレーション
- URL: https://github.com/gensukeSpp/holidays_acquisition_light_app_1/pull/4
- ブランチ: feature/db-table-and-migration/2 → main（Closes #2）
- 比較基準: origin/main（PR HEAD は pr-4 としてローカル取得。作業ツリーは変更していない）
- 規模: 14 ファイル, +928 / -21
- レビュー日: 2026-12-25

## 0. 参照資料の確認

- Issue #2 の task ディレクトリ: tasks/issue_2/ に存在。
  - implementation-plan.md（設計。Architecture 節あり）
  - implementation-tasks.md（Task 1〜5）
  - test-plan.md（Task 6〜8、実DB検証）
- architecture.md: 存在しない（tasks/issue_2/ にも specs/ にも無い）。代替として implementation-plan.md の「Architecture」節と §2〜4（設定・モデル・マイグレーション設計）を抽出して照合した。
- overview.md: 存在しない。同じく計画ファイルの「Goal / 現状」節で代替。
- 仕様: specs/database-and-migration-spec.md（本 PR で追加）、specs/versions/v0.2.0-db-connection-and-migration.md（リリース方針のスナップショット）。
- 正本: requirements.md §4（データモデル）、AGENTS.md §3〜5。
- 関連 Issue #1 の task（tasks/issue_1/）は本 PR の対象外として参照のみ。
- 知識グラフ: review(action=context, base=origin/main, max_depth=1, include_source=false) を実行。影響ノード 0、未テスト関数 5（run_migrations_offline / run_migrations_online / upgrade / downgrade / sqlalchemy_database_uri）。グラフは 2026-12-25 10:18 更新。結果は全ソースを読んだ上での補助として扱った。
- レビュー範囲外（指摘対象外）: .github/, .hermes/, AGENTS.md 等の AI 運用ファイル。

## 1. 実施した検証（実測）

- PR HEAD を scratch に展開して pytest 実行: 5 passed（config 2 / models 3）。
- alembic upgrade head --sql（DB 不要のオフライン生成）: staff_info / contract_type_log の DDL が要件と一致。staff_id は AUTO_INCREMENT 付きで出力される（指摘 P2-1）。
- 特殊文字パスワードでの URI 解析: パスワードに @ / # % を含むと接続先が壊れることを確認（指摘 P1-1）。
- alembic の set_main_option に % を含む URL を渡すと ValueError で落ちることを確認（指摘 P1-1）。
- .env の読み込み基準: cwd が project root 以外だと .env が読まれず既定値になることを確認（指摘 P2-2）。
- DB_NAME を環境変数に設定した状態で pytest → test_default_db_name が失敗することを確認（指摘 P2-3）。
- 旧コード（app/app.past）への参照: PR 内に無いことを確認。
- 仕様書に書かれたコミットハッシュ 7 件: すべて実在。
- 未確認: 実 MySQL への upgrade / downgrade 往復。PR 本文の実測結果は作成者の報告であり、本レビューでは再現していない。

## 2. 総評

年休計算ではなく永続化基盤だけを切り出した、スコープの絞られた PR。AGENTS.md の制約（テーブルは 2 つのみ、旧モデル非流用、.env の git 管理外）を守っており、モデル定義・マイグレーション DDL・要件 §4 の型・NOT NULL・FK・String(5) は一致している。計画・タスク・テスト計画・仕様の 4 文書間も整合している。

一方で、接続 URI の組み立てに認証情報のエスケープが無く、記号を含むパスワードで接続先が誤認される、または Alembic が起動しない問題がある。これは実運用前に直すべき。テストも URI の正常系と定義内容の確認にとどまり、マイグレーションの往復・モデルとの差分・特殊文字パスワードは自動テストで守られていない。

## 3. 良い点

- 層の分離が計画どおり: config / database / models / alembic/env.py が役割ごとに分かれ、models は database にのみ依存する。
- マイグレーションに downgrade が実装され、逆順で drop されている。
- target_metadata を Base.metadata に接続しており、将来の autogenerate が使える。
- offline 生成の DDL が要件 §4 と一致（型、NOT NULL、FK、VARCHAR(5)）。
- .gitignore に .env / *.env を追加し、.env.example は実値なし。git check-ignore で .env が無視されることを確認。
- 仕様書・計画・テスト計画・PR 本文が同じ構成（2 テーブル、検証手順、完了条件）で一貫している。
- 設計の判断が文書化されている（初回 changed_day の整合は DB 制約でなくアプリ側、contract_type の数値変換はアプリ側）。
- 旧 app/app.past/ への参照が無い。

## 4. 指摘事項

優先度: P1 = 修正必須（実運用で誤接続・起動不能）／ P2 = 修正推奨（仕様逸脱・テスト不足）／ P3 = 改善（任意）

P1-1 [High] app/config.py:22-33 / alembic/env.py:17
- 内容: sqlalchemy_database_uri がパスワードを URL エンコードせずに format で埋め込んでいる。
  - 実測: DB_PASSWORD に "p@ss/w#rd%1" を設定すると、URI 解析結果の host が "ss"、database が "w#rd%1@127.0.0.1:3306/holidays_acquisition" になり、接続先が誤認される。
  - 実測: Alembic の set_main_option に % を含む URL を渡すと configparser の補間で ValueError になり、alembic コマンドそのものが起動しない。
- 影響: パスワードに記号を含む利用者は接続できない、または意図しないホストへ接続しようとする。% の場合は alembic が全面的に使えなくなる。
- 修正方針: sqlalchemy.engine.URL.create(drivername="mysql+pymysql", username=..., password=..., host=..., port=..., database=..., query={"charset": "utf8"}) で組み立て、render_as_string(hide_password=False) を返す。alembic/env.py では ini の sqlalchemy.url を経由せず url を直接渡すか、set_main_option に渡す前に % を %% へ置換する。
- テスト追加: @ / # % / ? / : を含むパスワードで、parse 結果の password・host・database が入力どおりになることを確認するテスト。

P2-1 [Medium] app/models.py:12 / alembic/versions/a5496a172f55_*.py:31
- 内容: staff_info.staff_id が Integer PK のため、MySQL DDL で AUTO_INCREMENT が付く（実測: `staff_id INTEGER NOT NULL AUTO_INCREMENT`）。
- 仕様との差: requirements.md §5 の登録フォームは「スタッフID」を利用者が入力する設計。AUTO_INCREMENT だと、ID を省略した INSERT が DB 側で採番され、業務 ID と乖離するおそれがある。仕様書 database-and-migration-spec.md §4 にも自動採番の記述は無い。
- 修正方針: StaffInfo.staff_id に autoincrement=False を付与し、マイグレーションの該当カラムにも autoincrement=False を反映する。contract_type_log.id（サロゲートキー）は AUTO_INCREMENT のままで妥当。
- 判断依頼: staff_id をアプリ入力の業務 ID とする前提で良いか。未マージ・未適用のため今なら初期マイグレーションを書き換えられる。

P2-2 [Medium] app/config.py:5
- 内容: SettingsConfigDict(env_file=".env") は cwd 基準で解決される。実測では、サブディレクトリから起動すると .env の DB_HOST が読まれず既定値 127.0.0.1 になった。
- 影響: pytest / alembic をプロジェクト外や別ディレクトリから実行すると、既定の root / 空パスワード / 127.0.0.1 で接続を試み、原因が分かりにくい失敗になる。既定の空パスワードで誤接続するおそれもある。
- 修正方針: env_file を Path(__file__).resolve().parent.parent / ".env" とする。併せて、DB_PASSWORD 未設定時に警告またはエラーにするかを決める（P3-2 と関連）。

P2-3 [Medium] tests/test_config.py:24-33
- 内容: test_default_db_name_is_holidays_acquisition は patch.dict(clear=False) を使うため、呼び出し元の環境変数（実測では DB_NAME=other）が残り、テストが失敗する（実測で再現）。test_uri_matches_required_format も、Settings(_env_file=None) と組み合わせて既定値の検証をしていない。
- 修正方針: 既定値を検証するテストでは DB 関連の環境変数を明示的に削除する（monkeypatch.delenv で各キーを消す、または clear=True）。_env_file=None に加えて、テスト中の .env の影響も遮断する。

P2-4 [Medium] テストの不足（テスト計画・PR 本文の検証手順に対する自動化の欠落）
- (a) マイグレーションの往復が自動テストに無い。upgrade / downgrade は test-plan の手作業のみ。run_migrations_online / upgrade / downgrade は graph でも未テスト判定。
  - 提案: pytest マーカー integration を付け、MySQL 接続時のみ upgrade head → downgrade base → upgrade head を実行するテストを追加（接続不可なら skip）。
- (b) モデルと最新マイグレーションのドリフトを検出するテストが無い。
  - 提案: integration テストで alembic.autogenerate.compare_metadata を使い、差分が空であることを確認する。
- (c) オフライン DDL の検証を自動化できる。`alembic upgrade head --sql` は DB 不要で動作した（実測）。出力に 2 テーブルと FK が含まれることを確認するテストを、DB なしで実行できる。
- (d) 次のケースが未テスト: 特殊文字パスワード（P1-1 の回帰）、.env の読み込み（env_file の基準、P2-2 の回帰）、database.py の engine / SessionLocal / Base、contract_type の VARCHAR(5) 超過が DB で拒否されること（integration）、staff_id への FK 違反の拒否（integration）。
- (e) graph の未テスト判定（upgrade / downgrade / run_migrations_* / sqlalchemy_database_uri）と一致。

P2-5 [Medium] 仕様・計画の記述と実装の不一致（文書の整合）
- specs/versions/v0.2.0-db-connection-and-migration.md:10-12 は URI を "/holidays_acquisition?charset=utf8" に固定と記述している一方、実装と database-and-migration-spec.md §2 は DB_NAME 変数化（既定 holidays_acquisition）。v0.2.0 は「内容は今後変更しない」スナップショットなので、本 PR で書き換える必要は無い。ただし、v0.2.0 の内容が現行仕様と異なることを明記する注記（または次版への追記）が望ましい。
- database-and-migration-spec.md §2 / §4 に、パスワードのエスケープ方針・staff_id の採番方針・.env の解決基準が無い。P1-1 / P2-1 / P2-2 の修正後に追記する。
- database-and-migration-spec.md §7 の「upgrade → downgrade → upgrade 往復成功」は作成者の実測報告。本レビューでは再現していないため、本記録では「未検証」扱いとする。

P3-1 [Low] app/config.py:27 / app/database.py:7
- 内容: モジュール import 時に Settings() と create_engine() が実行される。import app.models（テストや alembic から）だけで .env の読み込みとエンジン生成が起きる。
- 影響: 現時点では実害は小さいが、テストで設定を差し替えにくい。
- 提案: get_settings() / get_engine() のような遅延生成に分けるか、少なくとも現状を仕様書に明記する。

P3-2 [Low] app/config.py:11
- 内容: db_password の既定値が空文字。.env 未作成時に警告なしで root / 空パスワードで接続を試みる。
- 提案: ローカル開発用の既定値なのか明示する。本番想定なら必須項目にする。

P3-3 [Low] tests/test_models_def.py:9-25
- 内容: 型の検証が python_type 経由（c.type.python_type is int, __name__ == "date"）で、SQL 型としての検証が無い。contract_type も str(ct.type).startswith("VARCHAR(5)") の文字列比較。
- 提案: isinstance(c.type, sa.String) と c.type.length == 5 で検証する。

P3-4 [Low] .env.example
- 内容: 末尾に改行が無い（\ No newline at end of file）。.gitignore 等の他ファイルも同様。
- 提案: 改行を付ける（軽微）。

P3-5 [Low] 運用上の注意（指摘ではなく確認事項）
- 本 PR のローカル作業ツリー（feature/db-table-and-migration/2）は、PR HEAD（pr-4）と .gitignore の 1 行が異なる（未コミット変更）。レビューは PR HEAD を基準にした。

## 5. 改善提案（優先順）

1. P1-1: URI を URL.create で組み立て、alembic/env.py の % 問題を解消する。特殊文字パスワードの回帰テストを追加する。
2. P2-1: staff_id の採番方針を決め（業務 ID なら autoincrement=False）、マイグレーションを修正する。未適用の今が修正コストが最も低い。
3. P2-2: env_file をプロジェクトルート基準に変更する。
4. P2-3: 既定値テストで環境変数を遮断する。
5. P2-4: DB 不要のテスト（offline DDL・URI・.env 読み込み）を先に追加し、MySQL 接続時のみ実行する integration テスト（往復・compare_metadata）を追加する。
6. P2-5: 仕様書へ、エスケープ方針・採番方針・.env 解決基準を追記する。v0.2.0 の DB 名の扱いに注記を入れる。
7. P3 項目は次フェーズ前にまとめて対応。

## 6. タスク割り当て用サマリ

| ID | 優先度 | 対象ファイル | 概要 | 修正の種類 |
| :--- | :--- | :--- | :--- | :--- |
| P1-1 | High | app/config.py, alembic/env.py | URI 未エンコード・alembic の % 補間 | 修正必須 |
| P2-1 | Medium | app/models.py, migration | staff_id の AUTO_INCREMENT（仕様判断要） | 判断後に修正 |
| P2-2 | Medium | app/config.py | .env の cwd 依存 | 修正推奨 |
| P2-3 | Medium | tests/test_config.py | 環境変数漏れで既定値テストが失敗 | テスト修正 |
| P2-4 | Medium | tests/ | 往復・ドリフト・特殊文字・DDL の自動テスト不足 | テスト追加 |
| P2-5 | Medium | specs/ | エスケープ・採番・.env 基準の記述、v0.2.0 の注記 | 文書修正 |
| P3-1 | Low | app/config.py, app/database.py | import 時の副作用 | 任意 |
| P3-2 | Low | app/config.py | DB_PASSWORD 既定値が空 | 任意（方針確認） |
| P3-3 | Low | tests/test_models_def.py | SQL 型での検証不足 | 任意 |
| P3-4 | Low | .env.example | 末尾改行 | 任意 |
| P3-5 | Low | - | ローカル作業ツリーと PR HEAD の差（.gitignore 1 行） | 確認のみ |

## 7. 結論

マージ前に P1-1 を修正することを推奨する。P2-1 は仕様判断が必要。P2-2 から P2-5 は本 PR 内で対応可能な範囲。P1-1 と P2-2 は、パスワード・.env 周りの回帰テストを先に書いてから修正すると安全。

## 8. 追記: P2-1 修正案（staff_info.staff_id の AUTO_INCREMENT 解消）

### 8.1 問題の確認

- 現状の DDL（オフライン生成で実測）: `staff_id INTEGER NOT NULL AUTO_INCREMENT`。
- 要件（requirements.md §5）: 登録フォームでスタッフ ID を利用者が入力する。自動採番されると、ID 省略の INSERT が業務 ID と無関係な番号を生成する。
- 判断: staff_id はアプリ入力の業務 ID とし、DB では採番しない。contract_type_log.id（サロゲートキー）は AUTO_INCREMENT のままで妥当。

### 8.2 修正案

(1) app/models.py（StaffInfo）
- 変更: staff_id の定義に autoincrement=False を付与する。
  - 変更前: `staff_id: Mapped[int] = mapped_column(Integer, primary_key=True)`
  - 変更後: `staff_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)`

(2) マイグレーション（既存の初期リビジョンか、新リビジョンか）
- 作成者のローカル DB は既に a5496a172f55（head）が適用済みと PR 本文にある。適用済みのリビジョンを書き換えても、そのDBには反映されない。
- 推奨: 新しいリビジョンを追加する（例: `alter_staff_info_staff_id_no_autoincrement`）。
  - upgrade: `op.alter_column("staff_info", "staff_id", existing_type=sa.Integer(), existing_nullable=False, autoincrement=False)`
  - downgrade: `op.alter_column("staff_info", "staff_id", existing_type=sa.Integer(), existing_nullable=False, autoincrement=True)`
  - 実測（オフライン生成）: upgrade の SQL は `ALTER TABLE staff_info MODIFY staff_id INTEGER NOT NULL;`。AUTO_INCREMENT が外れることを確認した。
- 代替: テーブルが空で作り直して良いなら、初期リビジョンを書き換えて `downgrade base` → `upgrade head` で再作成する。ただしデータが入っている DB では使えない。
- 注意: 外部キー `contract_type_log.staff_id` は親列 `staff_info.staff_id` を参照する。MySQL で親列の属性だけを変える ALTER が FK 制約と衝突しないか、実 MySQL で upgrade/downgrade を確認すること（本レビューでは未実施）。

(3) テスト（tests/test_models_def.py に追加）
- `StaffInfo.__table__.c.staff_id.autoincrement is False` を検証する。
- `CreateTable(StaffInfo.__table__)` を MySQL 方言でコンパイルし、出力に `AUTO_INCREMENT` が含まれないことを検証する（DB 不要）。
- `ContractTypeLog.__table__.c.id` は autoincrement が有効であることを検証する（回帰防止）。
- integration テスト（MySQL 接続時のみ）: staff_id を指定しない INSERT が失敗し、指定した値で INSERT できることを確認する。

(4) 仕様書の更新（specs/database-and-migration-spec.md §4）
- staff_id 行の制約に「自動採番しない（アプリ入力の業務 ID）」を追記する。
- 完了条件のテーブル構造確認（test-plan Task 6 Step 3）の期待値に、staff_id が AUTO_INCREMENT でないことを加える。

### 8.3 修正後の確認手順

1. 単体: `pytest tests/test_models_def.py -q`（新規テストが通ること）
2. オフライン DDL: `alembic upgrade head --sql` で staff_info に AUTO_INCREMENT が無いこと（初期リビジョンを書き換えた場合）。新リビジョン方式では `alembic upgrade a5496a172f55:head --sql` で ALTER 文が出ること。
3. 実 MySQL（作成者の環境）: `alembic upgrade head` → `alembic downgrade -1` → `alembic upgrade head` の往復成功。
4. 実 MySQL: information_schema.columns で staff_info.staff_id の EXTRA が空であることを確認する。

### 8.4 リスク

- 既存データへの影響: 現時点では業務データは無い前提（未マージ・未運用）。データがある場合、AUTO_INCREMENT 解除は既存値を変えないが、以後の採番は手動になる。
- 決定（作成者確認済み）: staff_id はアプリ側で必ず指定して運用する。DB では採番しない（上記 8.2 の方針で確定）。
- 未決: P1-1 の修正と同じ PR で行うか、別コミットにするか。
