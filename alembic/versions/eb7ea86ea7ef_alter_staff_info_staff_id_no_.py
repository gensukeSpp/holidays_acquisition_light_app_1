"""alter_staff_info_staff_id_no_autoincrement

staff_id は利用者が入力する業務 ID（pr-4-review P2-1）。DB 側の AUTO_INCREMENT を外す。
MySQL では FK 先列の属性変更が制約と衝突するため（err 1833）、
contract_type_log の FK を一旦外して ALTER 後に再作成する。

Revision ID: eb7ea86ea7ef
Revises: a5496a172f55
Create Date: 2026-12-28 11:47:21.850508

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'eb7ea86ea7ef'
down_revision: Union[str, Sequence[str], None] = 'a5496a172f55'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _staff_info_fks() -> list[str]:
    """staff_info.staff_id を参照している contract_type_log 側の FK 名を返す。

    オフライン生成（--sql）では bind が mock のため参照できず、FK の
    drop/create を省いて ALTER のみ出力する。
    """
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT CONSTRAINT_NAME FROM information_schema.KEY_COLUMN_USAGE "
            "WHERE TABLE_SCHEMA = DATABASE() "
            "AND TABLE_NAME = 'contract_type_log' "
            "AND REFERENCED_TABLE_NAME = 'staff_info' "
            "AND REFERENCED_COLUMN_NAME = 'staff_id'"
        )
    )
    if rows is None:  # オフライン生成（--sql）の mock bind
        return []
    return [row[0] for row in rows]


def _alter_autoincrement(autoincrement: bool) -> None:
    fk_names = _staff_info_fks()
    for name in fk_names:
        op.drop_constraint(name, "contract_type_log", type_="foreignkey")
    op.alter_column(
        "staff_info",
        "staff_id",
        existing_type=sa.Integer(),
        existing_nullable=False,
        autoincrement=autoincrement,
    )
    for name in fk_names:
        op.create_foreign_key(
            name, "contract_type_log", "staff_info",
            ["staff_id"], ["staff_id"],
        )


def upgrade() -> None:
    """Upgrade schema."""
    _alter_autoincrement(autoincrement=False)


def downgrade() -> None:
    """Downgrade schema."""
    _alter_autoincrement(autoincrement=True)