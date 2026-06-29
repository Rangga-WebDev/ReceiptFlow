"""Service layer: penghubung utama seluruh pipeline ReceiptFlow.

Alur internal :meth:`ReceiptService.process_receipt`::

    image preprocessing -> OCR -> parsing -> categorization -> validation -> hasil

Modul berat (OpenCV & Tesseract) di-*import* secara lazy agar fitur dashboard /
penyimpanan tetap bisa dipakai meski dependency OCR belum terpasang.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from ..core.receipt_parser import ReceiptParser
from ..core.validator import ReceiptValidator, ValidationResult
from ..schemas import ReceiptData
from ..storage.csv_storage import CSVStorage
from ..storage.google_sheet_storage import GoogleSheetStorage
from ..storage.sqlite_storage import SQLiteStorage
from ..utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class ProcessResult:
    """Hasil dari :meth:`ReceiptService.process_receipt`."""

    receipt: ReceiptData
    validation: ValidationResult
    raw_text: str = ""
    processed_image_path: Path | None = None


class ReceiptService:
    """Orkestrasi proses dari gambar struk hingga data tersimpan."""

    def __init__(
        self,
        parser: ReceiptParser | None = None,
        validator: ReceiptValidator | None = None,
        csv_storage: CSVStorage | None = None,
        sqlite_storage: SQLiteStorage | None = None,
        google_sheet_storage: GoogleSheetStorage | None = None,
    ) -> None:
        self.parser = parser or ReceiptParser()
        self.validator = validator or ReceiptValidator()

        # Storage & modul berat diinisialisasi lazy (lihat property di bawah).
        self._csv_storage = csv_storage
        self._sqlite_storage = sqlite_storage
        self._google_sheet_storage = google_sheet_storage
        self._preprocessor = None
        self._ocr_engine = None

    # ------------------------------------------------------------------ #
    # Lazy components
    # ------------------------------------------------------------------ #
    @property
    def csv_storage(self) -> CSVStorage:
        if self._csv_storage is None:
            self._csv_storage = CSVStorage()
        return self._csv_storage

    @property
    def sqlite_storage(self) -> SQLiteStorage:
        if self._sqlite_storage is None:
            self._sqlite_storage = SQLiteStorage()
        return self._sqlite_storage

    @property
    def google_sheet_storage(self) -> GoogleSheetStorage:
        if self._google_sheet_storage is None:
            self._google_sheet_storage = GoogleSheetStorage()
        return self._google_sheet_storage

    def _get_preprocessor(self):
        if self._preprocessor is None:
            from ..core.image_preprocessor import ImagePreprocessor

            self._preprocessor = ImagePreprocessor()
        return self._preprocessor

    def _get_ocr_engine(self):
        if self._ocr_engine is None:
            from ..core.ocr_engine import OCREngine

            self._ocr_engine = OCREngine()
        return self._ocr_engine

    # ------------------------------------------------------------------ #
    # Pipeline utama
    # ------------------------------------------------------------------ #
    def process_receipt(self, image_path: str | Path, save_processed: bool = True) -> ProcessResult:
        """Proses gambar struk dari upload sampai hasil ekstraksi tervalidasi."""
        logger.info("Mulai proses struk: %s", image_path)
        try:
            preprocessor = self._get_preprocessor()
            processed_image, processed_path = preprocessor.preprocess(
                image_path, save=save_processed
            )

            ocr_engine = self._get_ocr_engine()
            raw_text = ocr_engine.extract_text(processed_image)

            receipt = self.parser.parse(raw_text)
            validation = self.validator.validate(receipt)
        except Exception as exc:  # log lalu teruskan agar UI bisa menampilkan pesan
            logger.exception("Gagal memproses struk %s: %s", image_path, exc)
            raise

        logger.info(
            "Proses selesai: %d item, valid=%s", len(receipt.items), validation.is_valid
        )
        return ProcessResult(
            receipt=receipt,
            validation=validation,
            raw_text=raw_text,
            processed_image_path=processed_path,
        )

    # ------------------------------------------------------------------ #
    # Penyimpanan
    # ------------------------------------------------------------------ #
    def save_to_csv(self, receipt: ReceiptData | dict) -> int:
        return self.csv_storage.save(receipt)

    def save_to_sqlite(self, receipt: ReceiptData | dict) -> int:
        return self.sqlite_storage.insert_receipt(receipt)

    def sync_to_google_sheet(self, receipt: ReceiptData | dict) -> int:
        return self.google_sheet_storage.append_receipt(receipt)

    def is_google_sheet_configured(self) -> bool:
        return self.google_sheet_storage.is_configured()

    # ------------------------------------------------------------------ #
    # Pemuatan data (untuk dashboard & riwayat)
    # ------------------------------------------------------------------ #
    def load_receipts(self, source: str = "csv") -> pd.DataFrame:
        """Muat data item-level dari ``"csv"`` (default) atau ``"sqlite"``."""
        if source == "sqlite":
            return self.sqlite_storage.get_items_dataframe()
        return self.csv_storage.load()
