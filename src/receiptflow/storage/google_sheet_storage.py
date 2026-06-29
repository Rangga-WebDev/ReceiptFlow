"""Sinkronisasi data struk ke Google Sheets (opsional).

==============================================================================
CARA SETUP GOOGLE SHEETS API
==============================================================================
1.  Buka https://console.cloud.google.com/ lalu buat / pilih sebuah **Project**.
2.  Aktifkan dua API berikut pada project tersebut:
        - "Google Sheets API"
        - "Google Drive API"
3.  Masuk ke menu **APIs & Services -> Credentials -> Create Credentials ->
    Service account**. Beri nama, lalu selesaikan pembuatannya.
4.  Buka service account yang baru dibuat -> tab **Keys -> Add Key ->
    Create new key -> JSON**. File JSON kredensial akan terunduh.
5.  Ganti nama file JSON tersebut menjadi ``google_service_account.json`` dan
    letakkan di folder ``credentials/`` (lihat ``GOOGLE_CREDENTIALS_PATH`` di .env).
6.  Buka file JSON, salin nilai ``client_email``
    (mis. ``receiptflow@my-project.iam.gserviceaccount.com``).
7.  Buat sebuah Google Spreadsheet (mis. beri nama "ReceiptFlow Data" sesuai
    ``GOOGLE_SHEET_NAME``), lalu **Share** spreadsheet itu ke ``client_email``
    di atas dengan akses **Editor**.
8.  Selesai. Aplikasi kini bisa melakukan append data ke spreadsheet tersebut.
==============================================================================
"""

from __future__ import annotations

from pathlib import Path

from ..config import config
from ..schemas import ReceiptData
from ..utils.logger import get_logger

logger = get_logger(__name__)

# Scope minimal yang dibutuhkan untuk membaca/menulis spreadsheet.
_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

HEADER = [
    "Store Name",
    "Transaction Date",
    "Item Name",
    "Quantity",
    "Category",
    "Price",
    "Receipt Total",
]


class GoogleSheetError(RuntimeError):
    """Dilempar ketika operasi Google Sheets gagal."""


class GoogleSheetStorage:
    """Append data item struk ke Google Sheet menggunakan service account."""

    def __init__(
        self,
        credentials_path: str | Path | None = None,
        sheet_name: str | None = None,
    ) -> None:
        self.credentials_path = (
            Path(credentials_path) if credentials_path else config.google_credentials_path
        )
        self.sheet_name = sheet_name or config.google_sheet_name
        self._client = None  # lazy

    # ------------------------------------------------------------------ #
    # Koneksi
    # ------------------------------------------------------------------ #
    def is_configured(self) -> bool:
        """True bila file kredensial service account tersedia."""
        return self.credentials_path.exists()

    def _get_client(self):
        if self._client is not None:
            return self._client

        if not self.is_configured():
            raise GoogleSheetError(
                f"File kredensial tidak ditemukan: {self.credentials_path}. "
                "Ikuti panduan setup pada docstring modul ini."
            )

        try:  # import lazy agar app tetap jalan walau dependency Google belum dipakai
            import gspread
            from google.oauth2.service_account import Credentials
        except ImportError as exc:  # pragma: no cover
            raise GoogleSheetError(
                "Library 'gspread' / 'google-auth' belum terpasang. "
                "Jalankan: pip install gspread google-auth"
            ) from exc

        try:
            creds = Credentials.from_service_account_file(
                str(self.credentials_path), scopes=_SCOPES
            )
            self._client = gspread.authorize(creds)
        except (OSError, ValueError) as exc:
            raise GoogleSheetError(f"Gagal memuat kredensial: {exc}") from exc
        return self._client

    def _get_worksheet(self):
        client = self._get_client()
        try:
            spreadsheet = client.open(self.sheet_name)
        except Exception as exc:  # gspread.SpreadsheetNotFound dan turunannya
            raise GoogleSheetError(
                f"Spreadsheet '{self.sheet_name}' tidak ditemukan / tidak bisa diakses. "
                "Pastikan spreadsheet sudah dibuat dan di-share ke email service account "
                "dengan akses Editor."
            ) from exc

        worksheet = spreadsheet.sheet1
        self._ensure_header(worksheet)
        return worksheet

    @staticmethod
    def _ensure_header(worksheet) -> None:
        existing = worksheet.row_values(1)
        if existing != HEADER:
            if not existing:
                worksheet.append_row(HEADER, value_input_option="USER_ENTERED")
            else:
                worksheet.update("A1", [HEADER])

    # ------------------------------------------------------------------ #
    # Append
    # ------------------------------------------------------------------ #
    def append_receipt(self, receipt: ReceiptData | dict) -> int:
        """Append seluruh item struk ke Google Sheet. Mengembalikan jumlah baris."""
        if isinstance(receipt, dict):
            receipt = ReceiptData.from_dict(receipt)

        rows = [
            [
                receipt.store_name,
                receipt.transaction_date or "",
                item.item_name,
                item.quantity,
                item.category,
                item.price,
                receipt.total,
            ]
            for item in receipt.items
        ]
        if not rows:
            logger.warning("Tidak ada item untuk di-sync ke Google Sheet.")
            return 0

        worksheet = self._get_worksheet()
        worksheet.append_rows(rows, value_input_option="USER_ENTERED")
        logger.info("Tersinkron %d baris ke Google Sheet '%s'.", len(rows), self.sheet_name)
        return len(rows)
