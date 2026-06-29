"""Mesin OCR berbasis Tesseract (via ``pytesseract``).

Membaca teks dari gambar struk (idealnya gambar hasil :class:`ImagePreprocessor`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytesseract
from pytesseract import TesseractError, TesseractNotFoundError

from ..config import config
from ..utils.logger import get_logger

logger = get_logger(__name__)


class OCRError(RuntimeError):
    """Dilempar ketika proses OCR gagal."""


class OCREngine:
    """Wrapper Tesseract dengan konfigurasi yang cocok untuk struk belanja."""

    def __init__(
        self,
        language: str | None = None,
        psm: int = 6,
        oem: int = 3,
        tesseract_cmd: str | None = None,
    ) -> None:
        # ``--psm 6`` = anggap teks sebagai satu blok seragam (cocok untuk struk).
        self.language = language or config.ocr_language
        self.psm = psm
        self.oem = oem

        cmd = tesseract_cmd or config.tesseract_cmd
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd

    @property
    def tesseract_config(self) -> str:
        return f"--oem {self.oem} --psm {self.psm}"

    @staticmethod
    def _to_ocr_input(image: Any) -> Any:
        """Normalisasi input ke bentuk yang diterima pytesseract."""
        if isinstance(image, (str, Path)):
            path = Path(image)
            if not path.exists():
                raise OCRError(f"File gambar untuk OCR tidak ditemukan: {path}")
            return str(path)
        return image  # ndarray / PIL.Image langsung didukung

    def extract_text(self, image: str | Path | np.ndarray) -> str:
        """Jalankan OCR dan kembalikan raw text.

        Raises
        ------
        OCRError
            Bila Tesseract tidak terpasang atau proses OCR gagal.
        """
        ocr_input = self._to_ocr_input(image)
        try:
            text = pytesseract.image_to_string(
                ocr_input, lang=self.language, config=self.tesseract_config
            )
        except TesseractNotFoundError as exc:  # binary tesseract belum terpasang / tidak di PATH
            logger.error("Tesseract tidak ditemukan: %s", exc)
            raise OCRError(
                "Tesseract OCR tidak ditemukan. Pastikan sudah terpasang dan ada di PATH, "
                "atau set TESSERACT_CMD pada .env."
            ) from exc
        except TesseractError as exc:
            logger.error("Proses OCR gagal: %s", exc)
            raise OCRError(f"Proses OCR gagal: {exc}") from exc

        text = (text or "").strip()
        logger.info("OCR selesai (%d karakter).", len(text))
        return text

    def extract_data(self, image: str | Path | np.ndarray) -> dict[str, list[Any]]:
        """Kembalikan data OCR detail (kata + confidence) sebagai dict.

        Berguna untuk fitur lanjutan seperti confidence score.
        """
        ocr_input = self._to_ocr_input(image)
        try:
            return pytesseract.image_to_data(
                ocr_input, lang=self.language, config=self.tesseract_config,
                output_type=pytesseract.Output.DICT,
            )
        except (TesseractNotFoundError, TesseractError) as exc:
            logger.error("OCR (image_to_data) gagal: %s", exc)
            raise OCRError(str(exc)) from exc
