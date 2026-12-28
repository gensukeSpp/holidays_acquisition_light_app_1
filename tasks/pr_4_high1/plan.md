# P1-1 修正実装計画

**対象:** PR #4 レビュー P1-1（SQLAlchemy/Alembic のパスワード・パーセント記号処理）

**方針:** `sqlalchemy.engine.URL.create(...)` で URI を組み立て、`alembic/env.py` の
`config.set_main_option(...)` に渡す前に URL 内の `%` を `%%` に置換する。

## 現状

- `app/config.py` は文字列フォーマットで URI を組み立てている。
- `@`, `#`, `/`, `?`, `:` を含むパスワードは、URL の区切りとして誤認される可能性がある。
- `%` を含むパスワードは、ConfigParser の補間として解釈され、Alembic 起動時に `ValueError` になり得る。
- 現在のテストは通常のパスワードと文字列一致だけで、特殊文字・Alembic の補間を自動検証していない。

## 変更対象

| ファイル | 変更内容 |
| :--- | :--- |
| `app/config.py` | `URL.create` と `render_as_string(hide_password=False)` を使う |
| `alembic/env.py` | URI を `set_main_option` に渡す前に `%` を `%%` に置換する |
| `tests/test_config.py` または同等のテストファイル | 特殊文字のラウンドトリップと ConfigParser/Alembic 回帰テストを追加 |

## 実装方針

1. `Settings.sqlalchemy_database_uri` は公開文字列プロパティとして維持する。
2. SQLAlchemy の `URL.create` に以下を渡す。
   - `drivername="mysql+pymysql"`
   - `username=self.db_user`
   - `password=self.db_password`
   - `host=self.db_host`
   - `port=self.db_port`
   - `database=self.db_name`
   - `query={"charset": "utf8"}`
3. `.render_as_string(hide_password=False)` を返す。
4. `alembic/env.py` はレンダリング済み URI を取得し、`replace("%", "%%")` で ConfigParser 用にエスケープして `set_main_option`へ渡す。
5. ConfigParser の `get_main_option` / Alembic の取得経路では `%%` が元の `%` に戻る前提で、offline/online のどちらも既存 URL を使う。

## テスト方針

- `@` / `#` / `%` / `?` / `:` を1つ以上含むパスワードで設定を生成する。
- `sqlalchemy.engine.make_url(...)` で解析し、`username/password/host/port/database/query` を検証する。
- `ConfigParser` 相当の補間を行うテストで、エスケープ後の設定値を取得すると元の URI に戻ることを検証する。
- `alembic upgrade head --sql` を特殊文字パスワード付きで実行し、起動成功と既存 2 テーブルの DDL を確認する。

## 完了条件

- 特殊文字パスワードを含む URI の host/database が誤認されない。
- Alembic の `%` 補間で `ValueError` が発生しない。
- `charset=utf8` を含む既存の URI 形式を維持する。
- 対象テストと既存テストが passする。
- P1-1 以外のレビュー指摘や永続化テーブル構成は変更しない。

## 対象外

- P2-1〜P2-5、P3-1〜P3-4。
- `staff_info` の `autoincrement` 方針。
- `.env` 読み込み基準の追加変更。
- `app/app.past/` および年度休暇計算ロジック。
