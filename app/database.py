"""データベース接続（SQLAlchemy エンジン / セッション）。

次フェーズで実装:
- MySQL 接続（pymysql ドライバ、pydantic-settings で接続設定）
- 永続化テーブルは staff_info と contract_type_log の 2 つのみ（AGENTS.md セクション5）
"""