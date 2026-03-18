"""
Configuração de logging estruturado para o robô.
"""

import logging
from pathlib import Path

LOG_DIR = Path("logs")
LOG_FILE = LOG_DIR / "trading.log"


def setup_logging(level: int = logging.INFO) -> None:
    """Configura logging para arquivo e console."""
    LOG_DIR.mkdir(exist_ok=True)
    fmt = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    logging.basicConfig(
        level=level,
        format=fmt,
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
