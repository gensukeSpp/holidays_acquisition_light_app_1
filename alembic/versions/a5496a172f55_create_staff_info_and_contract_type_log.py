"""create staff_info and contract_type_log

Revision ID: a5496a172f55
Revises:
Create Date: 2026-12-24 16:34:54.080618

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "a5496a172f55"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "staff_info",
        sa.Column("staff_id", sa.Integer(), primary_key=True),
        sa.Column("start_day", sa.Date(), nullable=False),
    )
    op.create_table(
        "contract_type_log",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "staff_id",
            sa.Integer(),
            # FK 名を明示する（pr-6-review P2）。MySQL の自動名 <table>_ibfk_<n> では、
            # 後続リビジョン eb7ea86ea7ef がオフライン生成（--sql）時に FK を特定して
            # drop/create できないため。
            sa.ForeignKey("staff_info.staff_id", name="fk_contract_type_log_staff_id"),
            nullable=False,
        ),
        sa.Column("contract_type", sa.String(length=5), nullable=False),
        sa.Column("changed_day", sa.Date(), nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("contract_type_log")
    op.drop_table("staff_info")
