# P2-4 テスト不足 追加タスク

> 実行前提: ユーザー承認後に corder が実施する。

## Task 1: pytest の integration マーカーを設定

**Objective:** 実DB統合テストを通常テストと選択可能に分離する。

**Files:**
- Modify: `pyproject.toml`

**Steps:**
1. pytest 設定が未定義なら `[tool.pytest.ini_options]` を追加する。
2. `integration` マーカーと説明を登録する。
3. 実DB統合テストの選択例をコメントなしで有効な設定として残す。

**Acceptance:** pytest 起動時に integration マーカー未登録警告が出ない。

## Task 2: オフライン DDL テストを追加

**Objective:** MySQL なしでマイグレーション SQL とテーブル定義を検証する。

**Files:**
- Add: `tests/test_migrations.py`

**Steps:**
1. `alembic.config.Config("alembic.ini")` を作成する。
2. `alembic.command.upgrade(config, "head", sql=True)` を呼ぶ。
3. 出力に以下を検証する。
   - `staff_info`
   - `contract_type_log`
   - `staff_id`
   - `contract_type`
   - FK または `REFERENCES`
   - `VARCHAR(5)`
4. 実DB接続を開始せずにテストが完了することを確認する。

**Acceptance:** オフライン DDLテストが単独で成功し、テーブル2つと主要制約を検出する。

## Task 3: 実DBの upgrade/downgrade 往復テストを追加

**Objective:** マイグレーションの適用・巻き戻し・再適用を自動検証する。

**Files:**
- Modify: `tests/test_migrations.py`

**Steps:**
1. `@pytest.mark.integration` を付ける。
2. 明示フラグ `RUN_MYSQL_INTEGRATION=1` がない場合は `skip`する。
3. 専用テストDBまたは明示設定がない場合は `skip`する。
4. 接続の生成に失敗した場合は接続不能として `skip`する。
5. `upgrade head -> downgrade base -> upgrade head` の順で実行する。
6. 往復後に inspectorで業務テーブルを確認する。
7. テスト失敗時は downgrade/upgrade の途中状態ではなく、例外内容をテストログに残す。

**Acceptance:** 実DB利用時は往復が成功し、利用不可時は明確な理由で skipされる。

## Task 4: モデルとマイグレーションのドリフト検査を追加

**Objective:** Python モデルと最新マイグレーションスキーマの乖離を検出する。

**Files:**
- Modify: `tests/test_migrations.py`

**Steps:**
1. `@pytest.mark.integration` を付ける。
2. テスト用接続で `upgrade head` を実行する。
3. `MigrationContext.configure(connection)` を生成する。
4. `compare_metadata(context, Base.metadata)` の差分を取得する。
5. 差分が空であることを検証し、差分があればテストに表示する。

**Acceptance:** モデルと最新マイグレーションに差分がある場合、統合テストが失敗する。

## Task 5: database.py の生成オブジェクトテストを追加

**Objective:** engine / SessionLocal / Base の構成を回帰テストで固定する。

**Files:**
- Add: `tests/test_database_def.py`

**Steps:**
1. `engine` が `sqlalchemy.Engine`であることを検証する。
2. `SessionLocal.kw["bind"] is engine`を検証する。
3. `SessionLocal` が `sessionmaker`であることを検証する。
4. `Base` が `DeclarativeBase`の派生であることを検証する。
5. engine URLのdriver/host/port/databaseを検証する。
6. テスト実行中に実接続を開かない。

**Acceptance:** database.py の主要オブジェクトの型・紐付け・URL構成が検証される。

## Task 6: 実DB制約テストを追加

**Objective:** P2-4で不足とされた実DB制約を検証する。

**Files:**
- Modify: `tests/test_migrations.py`

**Steps:**
1. 統合テストに含める。
2. 有効な staff_idを指定した staff_info INSERTが成功することを確認する。
3. staff_id未指定の staff_info INSERTが失敗することを確認する。
4. 存在しないstaff_idを参照するcontract_type_log INSERTがFK違反で失敗することを確認する。
5. contract_typeが5文字以内なら成功し、6文字以上なら拒否されることを確認する。
6. テスト終了後にトランザクションまたは明示削除でテストデータを片付ける。

**Acceptance:** DB制約の正常系・異常系がテストで分離され、テストデータを残さない。

## Task 7: 既存テストの正本と重複を整理

**Objective:** P2-4を追加しつつ、既存P1-1/P2-1/P2-2/P2-3のテストを重複管理しない。

**Files:**
- Review: `tests/test_config.py`
- Review: `tests/test_models_def.py`

**Steps:**
1. 特殊文字パスワード・.env基準・環境変数遮断は`test_config.py`を正本として維持する。
2. staff_id・contract id・VARCHARモデル定義は`test_models_def.py`を正本として維持する。
3. 統合テストでは重複コピーせず、マイグレーション適用後の実DB状態を補完検証する。

**Acceptance:** 同じ回帰を異なるテストファイルで重複実装していない。

## Task 8: 対象テストと全テストを実行

**Objective:** P2-4の追加テストが既存機能を壊していないことを確認する。

**Files:** なし（検証のみ）

**Steps:**
1. DB不要テストを実行する。
2. 統合テストを明示フラグなしで実行し、接続条件がない場合にskipされることを確認する。
3. 全テストを実行する。
4. Ruff check / format check を実行する。
5. 実DB統合テストが実行可能な場合は専用テストDBで往復・ドリフト・制約を実施する。

**Acceptance:** DB不要テストはpassし、統合テストはskipまたは実測success、Ruffも成功する。
