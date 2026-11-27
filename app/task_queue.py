import os
from typing import Optional

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
QUEUE_ENABLED = os.getenv("QUEUE_ENABLED", "true").lower() in {
    "1",
    "true",
    "yes",
    "on",
}

JOB_NAME = "process_receipt_job"
JOB_PREFIX = "receipt"


def get_redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(REDIS_URL)


async def create_redis_pool() -> ArqRedis:
    """Crea el pool compartido de la API (se cierra en el lifespan)."""
    return await create_pool(get_redis_settings())


async def enqueue_receipt(pool: Optional[ArqRedis], expense_id: int, image_path: str) -> None:
    """
    Encola el procesamiento con un `job_id` determinista: si el mismo gasto
    se intenta encolar dos veces, ARQ lo ignora (idempotencia).
    """
    if pool is None:
        raise RuntimeError("La cola Redis no está disponible.")

    job = await pool.enqueue_job(
        JOB_NAME,
        expense_id,
        image_path,
        _job_id=f"{JOB_PREFIX}-{expense_id}",
    )
    if job is None:
        raise RuntimeError(f"El gasto {expense_id} ya está en la cola.")
