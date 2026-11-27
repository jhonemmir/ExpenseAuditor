import asyncio

from . import ocr_service
from .logger import logger

MAX_TRIES = 3


async def process_receipt_job(ctx, expense_id: int, image_path: str) -> None:
    """
    Trabajo de ARQ. Ejecuta el OCR bloqueante en un thread y reintenta con
    backoff exponencial (gestionado por ARQ) hasta `MAX_TRIES`.

    En el último intento marca el gasto como `failed` y termina sin lanzar
    excepción, para que ARQ no lo reintente indefinidamente.
    """
    attempt = int(ctx.get("job_try", 1))

    try:
        await asyncio.to_thread(ocr_service.process_receipt, expense_id, image_path)
    except Exception as exc:
        if attempt >= MAX_TRIES:
            logger.error(f"❌ Gasto {expense_id}: {attempt} intentos agotados ({exc})")
            await asyncio.to_thread(
                ocr_service.mark_receipt_failed,
                expense_id,
                f"Error tras {attempt} intentos: {exc}",
            )
            return

        logger.warning(
            f"⚠️ Gasto {expense_id}: intento {attempt}/{MAX_TRIES} falló "
            f"({exc}); ARQ lo reintentará."
        )
        raise
