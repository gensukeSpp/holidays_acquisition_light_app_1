# PR #6 レビュー記録

- 対象: fix PR #4: レビュー指摘事項に対応。再 PR
- URL: https://github.com/gensukeSpp/holidays_acquisition_light_app_1/pull/6
- ブランチ: `feature/db-table-and-migration/2` → `main`
- 関連: PR #4、Issue #2
- 比較基準: `main`（PR #6 の差分）
- レビュー日: 2026-12-29

## 0. 参照資料の確認

- `.github/reports/pr-4-review.md` の指摘事項と §8「P2-1 修正案」。
- Issue #2「staff_info / contract_type_log テーブル実装と Alembic マイグレーション」。
- PR #6 の説明・差分。確認した主な対象: `app/config.py`、`app/models.py`、`alembic/env.py`、追加マイグレーション、`tests/`、`specs/`。
- 知識グラフ: `query(action="impact", repo_root="/home/nabu_dvl/workspace/acquisition_holidays/normal", base="origin/main", max_depth=1, max_payload_bytes=100000)` を実行。24 ファイル・51 ノードが直接変更、深さ 1 の影響ノードは 0。グラフ結果は構造的な影響が出なかったことを示すのみで、差分レビューの代替とはしていない。

## 1. 実施した確認

- PR #6 の本文とパッチを確認し、PR #4 レポートの各指摘および §8 の修正案と照合した。
- Issue #2 の要求（環境変数等によるDB接続設定、2テーブル、FK、Alembic upgrade/downgrade）と照合した。
- PR本文には `21 passed, 3 skipped`、MySQL 8.0.46 での往復、`information_schema` の確認等が記載されている。これらの実測は PR 作成者の報告であり、本レビューでは再実行していない。

## 2. 総評

PR #4 の接続URI、`staff_id` の採番、`.env` 解決、設定の遅延生成、型検証などの指摘に対して、実装・テスト・仕様を更新している。`staff_id` をアプリ入力の業務IDとし、DBでは自動採番しないという §8 の方針も実装に反映されている。Issue #2 の2テーブルとFKを維持しており、機能スコープも概ね一致する。

ただし、MySQL統合テストの `downgrade base` は、`TEST_DB_NAME` を通常の `DB_NAME` と同じ値にした場合にそのDBのテーブルを削除する。また、新マイグレーションはオフラインSQL生成時にFK操作を省略するため、生成SQLをMySQLへ適用できない。さらに、遅延生成への変更が仕様書の記述に反映されていない。以下の3点を修正してからマージすることを推奨する。

## 3. 指摘事項

優先度: P1 = データ損失等の重大リスク／P2 = 機能・運用上の問題／P3 = 文書・保守性の問題

### P1 [High] 統合テストが通常DBを削除する可能性

- 対象: `tests/test_migrations.py:91-98`
- 内容: `test_migration_upgrade_downgrade_round_trip` は `upgrade head` の後に `downgrade base` を実行し、対象DBのテーブルを削除する。`_run_alembic()` は `TEST_DB_NAME` を Alembic の `DB_NAME` に設定するが、`TEST_DB_NAME` と通常の `DB_NAME` が異なることを確認していない。
- 影響: 誤って同じDB名を指定すると、統合テストが本番・開発用DBのテーブルとデータを破壊し得る。
- 修正方針: 統合テスト実行時に `TEST_DB_NAME` と `DB_NAME` の一致を拒否する。必要ならホスト等の接続先も検証し、専用テストDB以外では開始できないようにする。

### P2 [Medium] オフライン生成SQLでFKを外さずに列を変更する

- 対象: `alembic/versions/eb7ea86ea7ef_alter_staff_info_staff_id_no_.py` (`_staff_info_fks` / `_alter_autoincrement`)、`tests/test_migrations.py:72-88`
- 内容: オフライン生成時はFK名を取得できないとして、マイグレーションがFKのdrop/createを省略する。ところが、初期リビジョンは `contract_type_log.staff_id` から `staff_info.staff_id` へのFKを作成した後に、同じ `staff_info.staff_id` をALTERする。生成SQLをそのままMySQLへ適用すると、FKが残った状態での列変更となり失敗する可能性がある。テストはテーブル・FK等の文字列を確認するだけで、生成SQL全体が適用可能かは確認していない。
- 影響: `alembic upgrade ... --sql` を適用用スクリプトとして使う場合、PR #4 の初期リビジョンからの一括適用が失敗し得る。
- 修正方針: オフラインモードでもFK drop/createを出力できるようにする。サポートしない方針なら、オフライン出力が適用可能なSQLであるかのような扱いを避け、非サポートであることと制約を仕様・手順に明記する。

### P3 [Low] 仕様書の生成タイミングが実装と不一致

- 対象: `specs/database-and-migration-spec.md:49-55`
- 内容: 実装は `get_settings()` / `get_engine()` 等による遅延生成だが、仕様書は `settings = Settings()`、`create_engine()`、`SessionLocal` をモジュールロード時に生成する記述のまま。
- 修正方針: 設定・エンジン・セッションの生成方法を現在の遅延生成APIに合わせて更新する。

## 4. PR #4 レポートとの照合

| PR #4 レポート項目 | PR #6 の対応状況 |
| :--- | :--- |
| P1-1 URIの特殊文字・Alembicの `%` 補間 | `URL.create()` と `%` の二重化、回帰テストが追加されている。方針に沿う。 |
| P2-1 `staff_id` の自動採番 | モデルに `autoincrement=False` と新リビジョンを追加。§8 の業務ID方針に沿う。PR本文では実DB検証も報告されているが、オフラインSQLの適用性は上記P2のとおり未解決。 |
| P2-2 `.env` のcwd依存 | プロジェクトルート基準のパスとテストが追加されている。方針に沿う。 |
| P2-3 環境変数リーク | 既定値テストで環境変数・`.env` の影響を遮断する変更が説明されている。 |
| P2-4 マイグレーション・設定のテスト不足 | オフラインDDL、DB定義、MySQL統合テスト等が追加されている。ただし統合テストのDB誤指定による破壊リスクと、オフラインSQL全体の適用性確認が残る。 |
| P2-5 仕様・計画の整合 | v0.3.0を追加し、URI・採番・`.env` 方針等を記録している。一方、遅延生成の説明は現行仕様書に反映されていない（P3）。 |
| P3-1 import時の副作用 | 遅延生成へ変更されているが、仕様書の更新が必要（P3）。 |
| P3-2 空のDB_PASSWORD | 未設定・空文字を拒否する変更とテストが追加されている。 |
| P3-3 SQL型での検証 | `Integer` / `Date` / `String` と長さの検証に変更されている。 |
| P3-4 末尾改行 | `.env.example` の改行追加がPR差分に含まれる。 |
| P3-5 作業ツリーとPR HEADの差 | PR #6 の修正事項ではなく、今回の指摘対象外。 |

## 5. Issue #2 との整合

- `staff_info` と `contract_type_log` の2テーブル、FK、DB設定、AlembicマイグレーションというIssueの範囲に沿っている。
- `staff_id` を利用者が入力する業務IDとして扱い、自動採番しない方針はIssueの「スタッフID」要件と整合する。
- DB接続情報を環境変数または `.env` から読み、空のDB_PASSWORDを拒否する変更もIssueの接続設定・認証情報管理に沿う。
- ただし、統合テストが専用DB以外を破壊しない保証を追加する必要がある。

## 6. 結論

P1の統合テストDB保護と、P2のオフライン生成SQLのFK処理を修正してからマージすることを推奨する。P3の仕様書更新も併せて行う。その他の主要なPR #4指摘と §8 の採番方針は、PR差分上は概ね反映されている。
