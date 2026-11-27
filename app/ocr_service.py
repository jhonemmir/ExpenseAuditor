import re

import pytesseract
from PIL import Image

from . import currency_service, models
from .database import SessionLocal
from .logger import logger

KNOWN_MERCHANTS = [
    "OLIMPICA",
    "EXITO",
    "JUMBO",
    "METRO",
    "D1",
    "ARA",
    "HOMECENTER",
    "FALABELLA",
    "CARULLA",
    "ALKOSTO",
    "KTRONIX",
    "DOLLAR CITY",
    "CREPES & WAFFLES",
    "EL CORRAL",
]

# Líneas que contienen "total" pero NO son el total a pagar
TOTAL_EXCLUDE = re.compile(
    r"\b(sub\s*total|subtotal|iva|impuesto|descuento|ahorro|cambio|" r"efectivo|tarjeta|propina)\b",
    re.IGNORECASE,
)

# "SUBTOTAL" siempre se descarta, incluso si dice "a pagar"
SUBTOTAL_ONLY = re.compile(r"\bsub\s*total\b", re.IGNORECASE)

# Totales con mayor prioridad (suelen ser el valor final del recibo)
TOTAL_PRIORITY = re.compile(
    r"(total\s*a\s*pagar|total\s*neto|neto\s*a\s*pagar|valor\s*a\s*pagar|"
    r"gran\s*total|total\s*compra|total\s*final)",
    re.IGNORECASE,
)

TOTAL_KEYWORD = re.compile(r"\b(total|neto|pagar|monto)\b", re.IGNORECASE)

# Años que suelen aparecer en la cabecera y se confunden con montos
YEAR_LIKE = {2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027}


class ReceiptProcessingError(RuntimeError):
    """Fallo transitorio de procesamiento; el worker puede reintentar."""


def extract_merchant_name(text: str) -> str:
    """
    Busca una cadena conocida en todo el texto; si no hay, usa la primera
    línea "útil" (sin NIT, factura, fecha ni teléfonos).
    """
    lines = text.split("\n")

    upper_text = text.upper()
    for merchant in KNOWN_MERCHANTS:
        if merchant in upper_text:
            return merchant

    for line in lines[:5]:
        clean_line = line.strip()
        if len(clean_line) <= 3:
            continue
        if re.search(r"\b(NIT|FACTURA|FECHA|TEL|CEL)\b", clean_line, re.IGNORECASE):
            continue
        return clean_line[:50]

    return "Comercio Desconocido"


def parse_price(text_fragment: str) -> float:
    """
    Convierte un fragmento numérico a float respetando convenciones es-CO:
      "45.000"    -> 45000.0
      "1.234,56"  -> 1234.56
      "12,50"     -> 12.5
      "1.234.567" -> 1234567.0
      "12.50"     -> 12.5
    """
    clean_str = re.sub(r"[^\d.,]", "", text_fragment)
    if not clean_str:
        return 0.0

    has_dot = "." in clean_str
    has_comma = "," in clean_str

    try:
        if has_dot and has_comma:
            # El separador más a la derecha es el decimal
            if clean_str.rfind(",") > clean_str.rfind("."):
                clean_str = clean_str.replace(".", "").replace(",", ".")
            else:
                clean_str = clean_str.replace(",", "")
        elif has_comma:
            # "12,50" decimal | "12,500" miles
            if re.search(r",\d{3}$", clean_str) and not re.search(r",\d{1,2}$", clean_str):
                clean_str = clean_str.replace(",", "")
            else:
                clean_str = clean_str.replace(",", ".")
        elif has_dot and (clean_str.count(".") > 1 or re.search(r"\.\d{3}$", clean_str)):
            # "1.234.567" | "45.000" se interpretan como miles
            # "12.50" se deja como decimal
            clean_str = clean_str.replace(".", "")

        return float(clean_str)
    except ValueError:
        return 0.0


def _amounts_in_line(line: str) -> list:
    """Devuelve los montos válidos de una línea, en orden de aparición."""
    amounts = []
    for match in re.findall(r"\d[\d.,]*", line):
        value = parse_price(match)
        if 0 < value < 50_000_000 and int(value) not in YEAR_LIKE:
            amounts.append(value)
    return amounts


def extract_intelligent_total(text: str) -> float:
    """
    Prioriza "TOTAL A PAGAR / NETO", ignora subtotales e impuestos y toma el
    último monto de la línea (los totales van alineados a la derecha).
    """
    lines = [line for line in text.split("\n") if line.strip()]

    # 1) Totales explícitos de alta prioridad (aunque digan "IVA incluido")
    for line in reversed(lines):
        if SUBTOTAL_ONLY.search(line):
            continue
        if TOTAL_PRIORITY.search(line):
            amounts = _amounts_in_line(line)
            if amounts:
                return amounts[-1]

    # 2) Cualquier línea con palabra de total, sin exclusiones
    for line in reversed(lines):
        if TOTAL_KEYWORD.search(line) and not TOTAL_EXCLUDE.search(line):
            amounts = _amounts_in_line(line)
            if amounts:
                return amounts[-1]

    # 3) Fallback: el monto más alto del recibo (ignora ruido tipo día/mes)
    all_amounts = [a for line in lines for a in _amounts_in_line(line) if a >= 100]
    return max(all_amounts) if all_amounts else 0.0


def _confidence(text: str, merchant: str, total: float, used_keyword: bool) -> float:
    """Score honesto basado en señales reales de la extracción."""
    score = 0.0
    if total > 0:
        score += 0.45
    if used_keyword:
        score += 0.25
    if merchant != "Comercio Desconocido":
        score += 0.15
    if len(text.strip()) > 50:
        score += 0.10
    return round(min(score, 0.99), 2)


def process_receipt(expense_id: int, image_path: str) -> None:
    """
    Procesa un recibo con su propia sesión de BD. Es síncrona porque el OCR
    y Pillow son bloqueantes; el worker la ejecuta en un thread
    (`asyncio.to_thread`).

    Lanza `ReceiptProcessingError` ante fallos transitorios para que ARQ
    reintente el trabajo.
    """
    logger.info(f"🔍 [Auditoría V2] Procesando gasto ID: {expense_id}...")
    db = SessionLocal()

    try:
        gasto = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
        if not gasto:
            logger.warning(f"⚠️ Gasto {expense_id} no existe; se omite.")
            return

        user_currency = (gasto.original_currency or "COP").upper()

        with Image.open(image_path) as img:
            extracted_text = pytesseract.image_to_string(img, lang="spa+eng", config="--psm 6")

        merchant_name = extract_merchant_name(extracted_text)
        total_monto = extract_intelligent_total(extracted_text)
        used_keyword = bool(
            TOTAL_KEYWORD.search(extracted_text) or TOTAL_PRIORITY.search(extracted_text)
        )

        if user_currency == "COP":
            tasa = 1.0
            monto_convertido = total_monto
        else:
            tasa = currency_service.get_exchange_rate(user_currency)
            monto_convertido = total_monto * tasa if total_monto else 0.0

        gasto.extracted_merchant = merchant_name
        gasto.original_amount = total_monto
        gasto.exchange_rate = tasa
        gasto.converted_amount_cop = monto_convertido
        gasto.confidence_score = _confidence(
            extracted_text, merchant_name, total_monto, used_keyword
        )

        if total_monto > 0:
            gasto.status = "approved"
            gasto.rejection_reason = None
        else:
            gasto.status = "manual_review"
            gasto.rejection_reason = "Monto no detectado en el recibo."

        db.commit()
        logger.info(
            f"✅ ID {expense_id}: {merchant_name} | {total_monto} {user_currency} "
            f"-> {monto_convertido} COP (confianza {gasto.confidence_score})"
        )

    except Exception as exc:
        db.rollback()
        logger.exception(f"❌ Error procesando gasto ID {expense_id}: {exc}")
        raise ReceiptProcessingError(str(exc)) from exc
    finally:
        db.close()


def mark_receipt_failed(expense_id: int, reason: str) -> None:
    """Marca el gasto como failed (último intento de la cola o fallback)."""
    db = SessionLocal()
    try:
        gasto = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
        if gasto and gasto.status == "processing":
            gasto.status = "failed"
            gasto.rejection_reason = (reason or "")[:500]
            db.commit()
            logger.error(f"❌ Gasto {expense_id} marcado como failed: {reason}")
    except Exception:
        db.rollback()
        logger.exception(f"No se pudo marcar como failed el gasto {expense_id}")
    finally:
        db.close()


def process_receipt_inline(expense_id: int, image_path: str) -> None:
    """
    Fallback con `BackgroundTasks` para desarrollo/tests cuando
    `QUEUE_ENABLED=false`. En producción el procesamiento va por ARQ.
    """
    try:
        process_receipt(expense_id, image_path)
    except Exception as exc:
        mark_receipt_failed(expense_id, f"Error de procesamiento: {exc}")
