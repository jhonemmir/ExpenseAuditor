from io import BytesIO
from typing import Optional

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from . import models

COLUMNS = [
    "ID",
    "Fecha Subida",
    "Usuario",
    "Comercio Detectado",
    "Moneda Original",
    "Monto Original",
    "Tasa de Cambio",
    "Monto Final (COP)",
    "Estado",
    "Confianza",
    "Motivo Rechazo",
]


def generate_excel_report(db: Session, user_id: Optional[int] = None) -> BytesIO:
    """
    Genera un Excel en memoria. Si `user_id` se especifica, solo incluye los
    gastos de ese usuario (vista de empleado); si es None, incluye todos
    (vista de administrador).
    """
    query = db.query(models.Expense)
    if user_id is not None:
        query = query.filter(models.Expense.user_id == user_id)

    expenses = query.order_by(models.Expense.created_at.desc()).all()
    emails = {user.id: user.email for user in db.query(models.User).all()}

    data = []
    for exp in expenses:
        data.append(
            {
                "ID": exp.id,
                "Fecha Subida": (
                    exp.created_at.strftime("%Y-%m-%d %H:%M") if exp.created_at else ""
                ),
                "Usuario": emails.get(exp.user_id, ""),
                "Comercio Detectado": exp.extracted_merchant or "",
                "Moneda Original": exp.original_currency or "",
                "Monto Original": float(exp.original_amount or 0),
                "Tasa de Cambio": float(exp.exchange_rate or 1),
                "Monto Final (COP)": float(exp.converted_amount_cop or 0),
                "Estado": (exp.status or "").upper(),
                "Confianza": float(exp.confidence_score or 0),
                "Motivo Rechazo": exp.rejection_reason or "",
            }
        )

    # columns= garantiza cabeceras aunque no haya gastos
    df = pd.DataFrame(data, columns=COLUMNS)

    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Auditoria_Gastos")
        worksheet = writer.sheets["Auditoria_Gastos"]

        header_fill = PatternFill("solid", fgColor="1E293B")
        for cell in worksheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center")

        for index, column in enumerate(df.columns, start=1):
            values = [len(str(v)) for v in [column] + df[column].tolist()]
            worksheet.column_dimensions[get_column_letter(index)].width = max(values) + 3

        worksheet.freeze_panes = "A2"
        if len(df) > 0:
            worksheet.auto_filter.ref = worksheet.dimensions

    output.seek(0)
    return output
