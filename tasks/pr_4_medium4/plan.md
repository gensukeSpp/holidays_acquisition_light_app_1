# P2-4 テスト不足 修正計画

**対象:** PR #4 レビュー P2-4（マイグレーション往復、モデルドリフト、オフライン DDL、
特殊文字・環境・database モジュール・実DB制約のテスト不足）

**方針:** DB 不要テストを先に追加し、MySQL が利用可能で明示的に有効化された場合のみ
実DB統合テストを実行する。既存の単体テストを壊さず、P2-4 に限定したファイル追加・
テスト設定変更に留める。

## 現状

- `tests/test_config.py` に URI・.env・特殊文字パスワードの回帰テストがある。
- `tests/test_models_def.py` にモデル定義と一部の DDL 検証がある。
- Alembic の DB なし DDL、upgrade/downgrade 往復、
  `compare_metadata`、実DB制約、`app/database.py` の公開オブジェクトは自動検証されていない。
- `pyproject.toml` に pytest マーカー登録がなく、統合テストの選択実行基準がない。

## 変更対象

| ファイル | 変更内容 |
| :--- | :--- |
| `pyproject.toml` | pytest の `integration` マーカーを登録する |
| `tests/test_migrations.py` | オフライン DDL、往復、`compare_metadata`、実DB制約のテストを追加する |
| `tests/test_database_def.py` | engine / `SessionLocal` / `Base` のテストを追加する |
| `tests/test_config.py` | 既存の特殊文字・.env テストを不足ケースと整合させる（重複追加しない） |
| `.env` / `.env.example` を直接変更しない | テストは環境変数または明示設定で制御する |

テスト実装後に生成される差分は上記テストファイルと pytest 設定だけを主対象とする。

## 実装方針

1. **pytest の統合マーカーを定義する**
   - `[tool.pytest.ini_options]` に `markers = ["integration: ..."]` を追加する。
   - 通常の `python -m pytest` は単体テストと実装された統合テストを対象にする。
   - 実DB条件がない統合テストは接続前に `pytest.skip(...)` する。

2. **オフライン DDL テストを追加する**
   - `alembic.config.Config("alembic.ini")` を生成し、既存の
     `alembic upgrade head --sql` と同じ SQL 出力経路をテストする。
   - `alembic.command.upgrade(config, "head", sql=True)` または同等の API を使う。
   - 出力に `staff_info` と `contract_type_log` が含まれることを検証する。
   - staff/contract の列・NOT NULL・PK・FK・`contract_type VARCHAR(5)` を文字列または
     SQLAlchemy の DDL 解析で検証する。
   - 実 MySQL 接続がなくても終了コード相当で成功することを確認する。

3. **実DB往復テストを追加する**
   - `@pytest.mark.integration` を付ける。
   - 実行には明示的な環境フラグとテスト用DB設定を要求する。
   - 推奨条件:
     - `RUN_MYSQL_INTEGRATION=1`
     - 専用の `TEST_DB_NAME` または既存テストDBを示す設定
   - 接続不可時はフェイルではなく `pytest.skip(...)` とする。
   - 成功時の順序は `upgrade head -> downgrade base -> upgrade head -> current/head`。
   - 往復後にテーブル名が業務テーブル2つだけであることを検査する。
   - `alembic_version` は Alembic 管理テーブルとして業務テーブルの比較対象外にする。

4. **モデルとマイグレーションのドリフト検査を追加する**
   - `@pytest.mark.integration` を付ける。
   - 接頭部で `upgrade head` を実行し、最新スキーマへ揃える。
   - SQLAlchemy `MigrationContext.configure(connection)` と
     `alembic.autogenerate.compare_metadata(context, Base.metadata)` を使う。
   - 差分が空であることを検証する。
   - ドリフトはテスト失敗として報告し、テスト専用データは変更しない。

5. **database.py の生成物を検証する**
   - `engine` が `sqlalchemy.Engine`、`SessionLocal` が `sessionmaker`、
     `Base` が `DeclarativeBase` の派生であることを検証する。
   - `engine.url.database`、`engine.url.host`、`SessionLocal.kw["bind"] is engine`
     を検証する。
   - このテストは実接続を開かず、オブジェクトと URL の構成だけを検証する。

6. **実DB制約テストを追加する**
   - contract_type に 6文字以上を設定した INSERT が拒否されることを検証する。
   - `staff_id` を指定せずに `staff_info`へINSERTすると NOT NULL/PK 制約で拒否されることを検証する。
   - 存在しない staff_id を参照する `contract_type_log` INSERTが FK 制約で拒否されることを検証する。
   - 有効な staff_id を指定した INSERTは成功することを回帰確認する。
   - 例外は `SQLAlchemyError` を基底にし、MySQL の具体的な例外クラスにテストを過剰依存させない。

7. **既存テストとの重複を避ける**
   - P1-1 修正済みの特殊文字パスワード URI・`@/#/%/?/:`のラウンドトリップは
     `tests/test_config.py` の既存テストを正本とする。
   - P2-2 修正済みの `env_file`絶対パス・cwd非依存は既存テストを正本とする。
   - P2-1 修正済みの staff_id 無自動採番・contract id自動採番は既存
     `tests/test_models_def.py` を正本とし、統合テストとドリフトテストで補完する。

## テスト方針

### DB 不要テスト

- オフライン DDL
- engine / SessionLocal / Base の構成
- モデル DDL の既存検証
- URI・.env・特殊文字パスワードの既存検証

### MySQL 統合テスト

- upgrade / downgrade / upgrade 往復
- `alembic.autogenerate.compare_metadata`
- 2テーブル以外の不在
- VARCHAR(5) 超過拒否
- staff_id 未指定拒否
- staff_id 指定成功
- 孤立 FK 拒否

## 完了条件

- 通常環境で P2-4 の DB不要テストが実行可能であり、passする。
- 実DB統合テストはフラグなし・接続不可の場合に明確な skip理由を返す。
- `alembic upgrade head --sql` 相当のテストが DBなしで2テーブルとFKを検証できる。
- モデルとマイグレーションの差分がゼロであることを統合テストで検証できる。
- 往復テストが downgrade/upgrade の両方向を実行できる。
- database.py と実DB制約の回帰テストが追加できる。
- P2-4 以外の機能変更を含めない。

## 対象外

- P1-1 / P2-1 / P2-2 の実装変更（テスト正本の整理のみ）
- 年休計算ロジック、old implementation、paid_holidays_log
- 本番DBへの無制限の破壊的テスト
- `P3-1`〜`P3-5` の任意改善

## 承認後の検証コマンド案

```bash
source .venv/bin/activate
python -m pytest tests/test_config.py tests/test_models_def.py tests/test_database_def.py -q
python -m pytest tests/test_migrations.py -q -m "not integration"
python -m pytest -q
ruff check .
ruff format --check .
```

実DB統合テストは別途明示的に実行する。
