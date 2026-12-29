"""SQLAlchemy モデル。永続化は staff_info と contract_type_log の 2 テーブルのみ（AGENTS.md セクション5）。"""
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class StaffInfo(Base):
    __tablename__ = "staff_info"

    # staff_id は利用者が入力する業務 ID（requirements.md §5）。DB 側では採番しない。
    staff_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=False
    )
    start_day: Mapped[date] = mapped_column(Date, nullable=False)


class ContractTypeLog(Base):
    __tablename__ = "contract_type_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    staff_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("staff_info.staff_id"), nullable=False
    )
    contract_type: Mapped[str] = mapped_column(String(5), nullable=False)
    changed_day: Mapped[date] = mapped_column(Date, nullable=False)