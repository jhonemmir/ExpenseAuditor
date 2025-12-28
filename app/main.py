import os
import shutil
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException, status, Form, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import text
from .database import get_db, engine
from . import models, schemas, utils 
from . import ocr_service
from typing import List
from . import report_service
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Sistema de Auditoría de Gastos", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"estado_bd": "conectado", "status": "ok"}
    except Exception as e:
        return {"estado_bd": "error", "detalle": str(e)}

@app.post("/expenses/", response_model=schemas.ExpenseResponse, status_code=201)
async def upload_expense(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...), 
    currency: str = Form(...),
    db: Session = Depends(get_db)
):
    content = await file.read()
    image_hash = utils.calculate_image_hash(content)
    
    existing_expense = db.query(models.Expense).filter(models.Expense.image_hash == image_hash).first()
    if existing_expense:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicado detectado (ID: {existing_expense.id})."
        )

    await file.seek(0)
    file_location = f"{UPLOAD_DIR}/{image_hash}.jpg"
    with open(file_location, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    new_expense = models.Expense(
        image_path=file_location,
        image_hash=image_hash,
        status="processing",
        original_currency=currency, # 
        exchange_rate=1.0 if currency == "COP" else 0.0 
    )
    db.add(new_expense)
    db.commit()
    db.refresh(new_expense)

    background_tasks.add_task(
        ocr_service.process_receipt, 
        new_expense.id, 
        file_location, 
        db
    )

    return new_expense

@app.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int, db: Session = Depends(get_db)):
    """
    Elimina un gasto de la base de datos y su imagen asociada del disco.
    """
    # 1. Buscar el gasto
    expense = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
    if not expense:
        raise HTTPException(status_code=404, detail="Gasto no encontrado")
    
    # 2. Borrar archivo físico
    try:
        if os.path.exists(expense.image_path):
            os.remove(expense.image_path)
    except Exception as e:
        logger.error(f"No se pudo borrar el archivo {expense.image_path}: {e}")

    # 3. Borrar registro de la BD
    db.delete(expense)
    db.commit()
    
    return None

@app.get("/expenses/", response_model=List[schemas.ExpenseResponse])
def read_expenses(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """
    Obtiene el listado histórico de gastos (ordenado por el más reciente).
    """
    expenses = db.query(models.Expense).order_by(models.Expense.id.desc()).offset(skip).limit(limit).all()
    return expenses

@app.get("/expenses/export/excel")
def export_expenses_excel(db: Session = Depends(get_db)):
    """
    Genera y descarga el reporte en Excel.
    """
    # Generamos el archivo en memoria
    excel_file = report_service.generate_excel_report(db)

    # Definimos el nombre del archivo que verá el usuario
    filename = "reporte_gastos_auditados.xlsx"

    # Enviamos el stream como respuesta
    headers = {
        'Content-Disposition': f'attachment; filename="{filename}"'
    }

    return StreamingResponse(
        excel_file, 
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 
        headers=headers
    )