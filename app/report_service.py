import pandas as pd
from io import BytesIO
from sqlalchemy.orm import Session
from . import models

def generate_excel_report(db: Session) -> BytesIO:
    """
    Genera un archivo Excel en memoria con todos los gastos registrados.
    """
    expenses = db.query(models.Expense).order_by(models.Expense.created_at.desc()).all()
    
    data = []
    for exp in expenses:
        data.append({
            "ID": exp.id,
            "Fecha Subida": exp.created_at.strftime("%Y-%m-%d %H:%M"),
            "Comercio Detectado": exp.extracted_merchant,
            "Moneda Original": exp.original_currency,
            "Monto Original": exp.original_amount,
            "Tasa de Cambio": exp.exchange_rate,
            "Monto Final (COP)": exp.converted_amount_cop,
            "Estado": exp.status,
            "Motivo Rechazo": exp.rejection_reason
        })
    
    df = pd.DataFrame(data)
    
    output = BytesIO()
    
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name="Auditoria_Gastos")
        
        worksheet = writer.sheets["Auditoria_Gastos"]
        for column_cells in worksheet.columns:
            length = max(len(str(cell.value)) for cell in column_cells)
            worksheet.column_dimensions[column_cells[0].column_letter].width = length + 2

    output.seek(0)
    
    return output