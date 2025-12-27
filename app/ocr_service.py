import pytesseract
from PIL import Image
from sqlalchemy.orm import Session
from . import models
import re

def process_receipt(expense_id: int, image_path: str, db: Session):
    """
    Función que corre en segundo plano.
    1. Abre la imagen.
    2. Extrae texto con Tesseract.
    3. Busca un monto total aproximado (Lógica simple por ahora).
    4. Actualiza la Base de Datos.
    """
    print(f"🔄 Iniciando OCR para gasto ID: {expense_id}")
    
    try:
        img = Image.open(image_path)
        
        extracted_text = pytesseract.image_to_string(img, lang='spa+eng')
        
        total_amount = extract_total_amount(extracted_text)
        
        expense = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
        if expense:
            expense.extracted_merchant = extracted_text[:50] 
            expense.original_amount = total_amount
            expense.status = "approved" if total_amount else "manual_review"
            
            db.commit()
            print(f"✅ OCR Finalizado. Monto detectado: {total_amount}")
            
    except Exception as e:
        print(f"❌ Error en OCR: {str(e)}")

def extract_total_amount(text: str):
    """
    Intenta encontrar montos monetarios usando Expresiones Regulares (Regex).
    Busca patrones como: $10.00, 10,000.00, 50.50
    """
    matches = re.findall(r'\d+[.,]\d{2}', text)
    if matches:
        try:
            amounts = [float(m.replace(',', '.')) for m in matches]
            return max(amounts)
        except:
            return None
    return None