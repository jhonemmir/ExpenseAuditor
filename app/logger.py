import logging
import sys

LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"

def setup_app_logger():
    logger = logging.getLogger("auditoria_app")
    logger.setLevel(logging.INFO)

    shell_handler = logging.StreamHandler(sys.stdout)
    shell_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(shell_handler)

    file_handler = logging.FileHandler("/app/logs/sistema.log")
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(file_handler)

    return logger

logger = setup_app_logger()