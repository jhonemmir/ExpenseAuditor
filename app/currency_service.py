import os
import time

import httpx

from .logger import logger

# API pública sin clave; soporta COP (Frankfurter/ECB no lo incluye).
EXCHANGE_API_URL = os.getenv("EXCHANGE_API_URL", "https://open.er-api.com/v6/latest").rstrip("/")

# Último recurso si la API no responde (valores de referencia, no "tiempo real")
FALLBACK_RATES = {"USD": 3950.0, "EUR": 4200.0}

CACHE_TTL_SECONDS = 60 * 60  # 1 hora
_cache: dict[str, tuple[float, float]] = {}


def get_exchange_rate(base_currency: str) -> float:
    """
    Tasa base_currency -> COP. Síncrona a propósito: se ejecuta dentro del
    threadpool de las tareas en segundo plano, nunca en el event loop.
    """
    base = (base_currency or "COP").upper()
    if base == "COP":
        return 1.0

    cached = _cache.get(base)
    if cached and (time.time() - cached[0]) < CACHE_TTL_SECONDS:
        return cached[1]

    try:
        with httpx.Client(timeout=5.0) as client:
            response = client.get(f"{EXCHANGE_API_URL}/{base}")
            response.raise_for_status()
            rate = float(response.json()["rates"]["COP"])

        _cache[base] = (time.time(), rate)
        logger.info(f"💱 Tasa {base}->COP obtenida: {rate}")
        return rate
    except Exception as exc:
        logger.warning(
            f"⚠️ No se pudo obtener la tasa {base}->COP ({exc}); "
            f"usando fallback {FALLBACK_RATES.get(base, 1.0)}"
        )
        return FALLBACK_RATES.get(base, 1.0)
