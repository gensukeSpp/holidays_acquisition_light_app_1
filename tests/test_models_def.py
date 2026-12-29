from sqlalchemy import CreateTable, Date, Integer, String
from sqlalchemy.dialects import mysql

from app.models import ContractTypeLog, StaffInfo


def test_staff_id_is_not_autoincrement():
    # pr-4-review P2-1: staff_id は利用者が入力する業務 ID。DB では採番しない。
    assert StaffInfo.__table__.c.staff_id.autoincrement is False


def test_staff_info_ddl_has_no_auto_increment():
    ddl = str(CreateTable(StaffInfo.__table__).compile(dialect=mysql.dialect()))
    assert "AUTO_INCREMENT" not in ddl


def test_contract_type_log_id_is_autoincrement():
    # サロゲートキーは AUTO_INCREMENT のままでよい（回帰防止）。
    # 未指定（None）の場合、Integer PK はコンパイル時に AUTO_INCREMENT と推論される。
    assert ContractTypeLog.__table__.c.id.autoincrement is not False
    ddl = str(CreateTable(ContractTypeLog.__table__).compile(dialect=mysql.dialect()))
    assert "AUTO_INCREMENT" in ddl


def test_staff_info_columns_match_requirement():
    assert StaffInfo.__tablename__ == "staff_info"
    c = StaffInfo.__table__.columns["staff_id"]
    assert c.primary_key is True
    # pr-4-review P3-3: python_type でなく SQL 型として検証する。
    assert isinstance(c.type, Integer)


def test_start_day_not_null_date():
    c = StaffInfo.__table__.columns["start_day"]
    assert c.nullable is False
    assert isinstance(c.type, Date)


def test_contract_type_log_columns_and_fk():
    assert ContractTypeLog.__tablename__ == "contract_type_log"
    id_col = ContractTypeLog.__table__.columns["id"]
    assert id_col.primary_key is True
    assert isinstance(id_col.type, Integer)
    c = ContractTypeLog.__table__.columns["staff_id"]
    assert c.nullable is False
    assert isinstance(c.type, Integer)
    assert next(iter(c.foreign_keys)).target_fullname == "staff_info.staff_id"
    ct = ContractTypeLog.__table__.columns["contract_type"]
    assert ct.nullable is False
    # pr-4-review P3-3: 文字列比較でなく SQL 型の属性で検証する。
    assert isinstance(ct.type, String)
    assert ct.type.length == 5
    changed_day = ContractTypeLog.__table__.columns["changed_day"]
    assert changed_day.nullable is False
    assert isinstance(changed_day.type, Date)
