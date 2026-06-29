"""Konfigurasi logging terpusat untuk ReceiptFlow.

Semua modul sebaiknya memakai :func:`get_logger` agar log konsisten dan tercatat
ke ``logs/app.log`` (dengan rotasi) sekaligus tampil di console.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from ..config import config

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_DEFAULT_NAME = "receiptflow"


def get_logger(
    name: str = _DEFAULT_NAME,
    log_file: str | Path | None = None,
    level: int = logging.INFO,
) -> logging.Logger:
    """Kembalikan logger yang sudah terkonfigurasi (idempotent).

    Memanggil fungsi ini berkali-kali dengan ``name`` yang sama tidak akan
    menambah handler ganda.
    """
    logger = logging.getLogger(name)
    if logger.handlers:  # sudah dikonfigurasi sebelumnya
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)

    # --- File handler (dengan rotasi agar log tidak membengkak) ---
    log_path = Path(log_file) if log_file else config.log_file
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:  # bila folder log tidak bisa dibuat, tetap lanjut dengan console saja
        pass

    # --- Console handler ---
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    logger.propagate = False
    return logger


# Logger default siap pakai: ``from receiptflow.utils.logger import logger``
logger = get_logger()
