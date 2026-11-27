import logging
import os
import sys
from pathlib import Path

LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"

# Directorio de logs configurable; por defecto <raíz del proyecto>/logs
LOG_DIR = Path(os.getenv("LOG_DIR", Path(__file__).resolve().parent.parent / "logs"))


def setup_app_logger():
    logger = logging.getLogger("auditoria_app")
    logger.setLevel(logging.INFO)

    # Evita handlers duplicados cuando uvicorn recarga el módulo (--reload)
    if logger.handlers:
        return logger

    shell_handler = logging.StreamHandler(sys.stdout)
    shell_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(shell_handler)

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(LOG_DIR / "sistema.log", encoding="utf-8")
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(file_handler)

    return logger


logger = setup_app_logger()
