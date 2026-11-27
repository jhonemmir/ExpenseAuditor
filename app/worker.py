from .task_queue import get_redis_settings
from .tasks import MAX_TRIES, process_receipt_job


class WorkerSettings:
    """Configuración del worker: `arq app.worker.WorkerSettings`."""

    functions = [process_receipt_job]
    redis_settings = get_redis_settings()

    # OCR es CPU-intensivo: pocos trabajos concurrentes por worker
    max_jobs = 2
    job_timeout = 180
    max_tries = MAX_TRIES
    keep_result = 3600
    health_check_interval = 30
