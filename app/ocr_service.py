import pytesseract
from PIL import Image
from sqlalchemy.orm import Session
from . import models, currency_service
import re
import asyncio
from .logger import logger

KNOWN_MERCHANTS = [
    "OLIMPICA", "EXITO", "JUMBO", "METRO", "D1", "ARA", 
    "HOMECENTER", "FALABELLA", "CARULLA", "ALKOSTO", 
    "KTRONIX", "DOLLAR CITY", "CREPES & WAFFLES", "EL CORRAL"
]

def extract_merchant_name(text: str) -> str:
    """
    Busca el nombre del comercio en las primeras líneas o usa una lista conocida.
    """
    lines = text.split('\n')
    
    upper_text = text.upper()
    for merchant in KNOWN_MERCHANTS:
        if merchant in upper

    # Fallback: Si no encuentra, toma la primera línea que no esté vacía
    # y que no sea "NIT" o "FACTURA"
    for line in lines[:5]: # Solo miramos las primeras 5 líneas
        clean_line = line.strip()
        if len(clean_line) > 3 and "NIT" not in clean_line.upper():
            return clean_line[:50] # Retornamos lo que haya encontrado 
            
    return "Comercio Desconocido"

def parse_price(text_fragment: str) -> float:
    try:
        clean_str = re.sub(r'[^\d.,]', '', text_fragment)
        if ',' in clean_str:
            if re.search(r',\d{3}$', clean_str) or re.search(r',\d{3}[^\d]', clean_str):
                clean_str = clean_str.replace(',', '')
            else:
                clean_str = clean_str.replace(',', '.')
        if clean_str.count('.') > 1:
            clean_str = clean_str.replace('.', '', clean_str.count('.') - 1)
        return float(clean_str)
    except ValueError:
        return 0.0

def extract_intelligent_total(text: str) -> float:
    lines = text.split('\n')
    keyword_pattern = re.compile(r'(total|neto|pagar|monto)', re.IGNORECASE)
    for line in lines:
        if keyword_pattern.search(line):
            matches = re.findall(r'[\d.,]+', line)
            for m in matches:
                val = parse_price(m)
                if 0 < val < 50000000 and val not in [2017, 2018, 2024, 2025]:
                    return val
    
    all_matches = re.findall(r'[\d.,]+', text)
    valid_amounts = []
    for m in all_matches:
        val = parse_price(m)
        if 100 < val < 50000000 and val not in [2017, 2018, 2024, 2025]:
            valid_amounts.append(val)
    return max(valid_amounts) if valid_amounts else 0.0

def process_receipt(expense_id: int, image_path: str, db: Session):
    logger.info(f"🔍 [Auditoría V2] Procesando gasto ID: {expense_id}...")
    
    try:
        gasto = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
        if not gasto:
            return

        user_currency = gasto.original_currency 

        img = Image.open(image_path)
        extracted_text = pytesseract.image_to_string(img, lang='spa+eng', config='--psm 6')

        merchant_name = extract_merchant_name(extracted_text)
        total_monto = extract_intelligent_total(extracted_text)

        tasa = 1.0
        monto_convertido = total_monto

        if user_currency == "COP":
            tasa = 1.0
            monto_convertido = total_monto
        else:
            tasa = asyncio.run(currency_service.get_exchange_rate(user_currency))
            monto_convertido = total_monto * tasa if total_monto else 0.0

        gasto.extracted_merchant = merchant_name
        gasto.original_amount = total_monto
        gasto.exchange_rate = tasa
        gasto.converted_amount_cop = monto_convertido
        
        if total_monto > 0:
            gasto.status = "approved"
            gasto.confidence_score = 0.95
        else:
            gasto.status = "manual_review"
            gasto.rejection_reason = "Monto no detectado."
        
        db.commit()
        logger.info(f"✅ ID {expense_id}: {merchant_name} | {total_monto} {user_currency} -> {monto_convertido} COP")

    except Exception as e:
        logger.error(f"❌ ID {expense_id}: {str(e)}")
