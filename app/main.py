import os
import shutil
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from .database import get_db, engine
from . import models, schemas, utils 

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Sistema de Auditoría de Gastos", version="1.0.0")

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
    file: UploadFile = File(...), 
    db: Session = Depends(get_db)
):
    """
    Recibe una imagen de recibo, verifica si es duplicada y la guarda.
    """
    # 1. Leer el contenido del archivo para calcular el hash
    content = await file.read()
    image_hash = utils.calculate_image_hash(content)
    
    # 2. Verificar duplicados (Lógica Senior: Detección de Fraude)
    existing_expense = db.query(models.Expense).filter(models.Expense.image_hash == image_hash).first()
    if existing_expense:
        # Si el hash existe, devolvemos error 409 (Conflict)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Este recibo ya fue subido anteriormente (ID: {existing_expense.id}). Fraude potencial detectado."
        )

    # 3. Si es nuevo, guardamos el archivo en disco
    await file.seek(0)
    
    file_location = f"{UPLOAD_DIR}/{image_hash}.jpg" # Usamos el hash como nombre para evitar colisiones
    with open(file_location, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # 4. Guardar registro en Base de Datos
    new_expense = models.Expense(
        image_path=file_location,
        image_hash=image_hash,
        status="processing"
    )
    db.add(new_expense)
    db.commit()
    db.refresh(new_expense)

    return new_expense