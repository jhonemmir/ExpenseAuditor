from datetime import datetime
from io import BytesIO

from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models
from app.report_service import generate_excel_report


def _session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    models.Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _add_user(db, email):
    user = models.User(
        email=email,
        full_name="Usuario Test",
        hashed_password="hash-de-prueba",
        role="employee",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _add_expense(db, user_id, image_hash, merchant="EXITO"):
    expense = models.Expense(
        user_id=user_id,
        image_path=f"/app/uploads/{image_hash}.png",
        image_hash=image_hash,
        status="approved",
        extracted_merchant=merchant,
        original_amount=10,
        original_currency="USD",
        exchange_rate=4000,
        converted_amount_cop=40000,
        confidence_score=0.85,
        created_at=datetime(2026, 11, 27, 10, 30),
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def test_report_has_headers_even_without_data():
    report = generate_excel_report(_session())
    sheet = load_workbook(BytesIO(report.read()))["Auditoria_Gastos"]

    assert sheet.cell(row=1, column=1).value == "ID"
    assert sheet.cell(row=1, column=3).value == "Usuario"
    assert sheet.cell(row=1, column=8).value == "Monto Final (COP)"
    assert sheet.max_row == 1


def test_report_includes_expense_data():
    db = _session()
    user = _add_user(db, "ana@example.com")
    _add_expense(db, user.id, "abc")

    report = generate_excel_report(db)
    sheet = load_workbook(BytesIO(report.read()))["Auditoria_Gastos"]

    assert sheet.max_row == 2
    assert sheet.cell(row=2, column=3).value == "ana@example.com"
    assert sheet.cell(row=2, column=4).value == "EXITO"
    assert sheet.cell(row=2, column=8).value == 40000
    assert sheet.cell(row=2, column=9).value == "APPROVED"


def test_report_filters_by_user():
    db = _session()
    ana = _add_user(db, "ana@example.com")
    luis = _add_user(db, "luis@example.com")
    _add_expense(db, ana.id, "hash-ana", merchant="EXITO")
    _add_expense(db, luis.id, "hash-luis", merchant="D1")

    report = generate_excel_report(db, user_id=ana.id)
    sheet = load_workbook(BytesIO(report.read()))["Auditoria_Gastos"]

    assert sheet.max_row == 2  # cabecera + solo el gasto de Ana
    assert sheet.cell(row=2, column=3).value == "ana@example.com"
    assert sheet.cell(row=2, column=4).value == "EXITO"
