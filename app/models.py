"""SQLAlchemy モデル。

次フェーズで実装:
- staff_info(staff_id PK, start_day NOT NULL)
- contract_type_log(id PK, staff_id FK, contract_type String(5) NOT NULL, changed_day NOT NULL)
  - 初回 changed_day は start_day と同値
  - contract_type は "8h" → "8" のように数値へ変換して扱う
"""