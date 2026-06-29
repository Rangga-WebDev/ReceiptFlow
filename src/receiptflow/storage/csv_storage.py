"""Penyimpanan hasil ekstraksi ke file CSV (spreadsheet lokal).

Setiap item struk disimpan sebagai satu baris. Data baru di-*append* sehingga
data lama tidak terhapus.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from ..config import config
from ..schemas import ReceiptData
from ..utils.file_utils import ensure_directory
from ..utils.logger import get_logger

logger = get_logger(__name__)


class CSVStorage:
    """Simpan & muat data struk dari file CSV."""

    COLUMNS = [
        "input_date",
        "store_name",
        "transaction_date",
        "item_name",
        "quantity",
        "category",
        "price",
        "receipt_total",
    ]

    def __init__(self, csv_path: str | Path | None = None) -> None:
        self.csv_path = Path(csv_path) if csv_path else config.csv_output_path

    def _build_rows(self, receipt: ReceiptData) -> list[dict]:
        input_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        base = {
            "input_date": input_date,
            "store_name": receipt.store_name,
            "transaction_date": receipt.transaction_date or "",
            "receipt_total": receipt.total,
        }
        if not receipt.items:
            # Tetap simpan ringkasan struk agar tidak hilang meski item kosong.
            return [{**base, "item_name": "", "quantity": 0, "category": "Lainnya", "price": 0}]
        return [
            {
                **base,
                "item_name": item.item_name,
                "quantity": item.quantity,
                "category": item.category,
                "price": item.price,
            }
            for item in receipt.items
        ]

    def save(self, receipt: ReceiptData | dict) -> int:
        """Simpan struk ke CSV (append). Mengembalikan jumlah baris yang ditulis."""
        if isinstance(receipt, dict):
            receipt = ReceiptData.from_dict(receipt)

        rows = self._build_rows(receipt)
        frame = pd.DataFrame(rows, columns=self.COLUMNS)

        ensure_directory(self.csv_path.parent)
        write_header = not self.csv_path.exists() or self.csv_path.stat().st_size == 0
        frame.to_csv(
            self.csv_path, mode="a", header=write_header, index=False, encoding="utf-8"
        )
        logger.info("Tersimpan %d baris ke CSV: %s", len(rows), self.csv_path)
        return len(rows)

    def load(self) -> pd.DataFrame:
        """Muat seluruh data CSV sebagai DataFrame (kosong bila file belum ada)."""
        if not self.csv_path.exists() or self.csv_path.stat().st_size == 0:
            return pd.DataFrame(columns=self.COLUMNS)
        try:
            return pd.read_csv(self.csv_path)
        except (pd.errors.ParserError, OSError) as exc:
            logger.error("Gagal membaca CSV %s: %s", self.csv_path, exc)
            return pd.DataFrame(columns=self.COLUMNS)
