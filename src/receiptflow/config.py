"""Application configuration loaded from environment variables (.env).

Konfigurasi dipusatkan di sini agar modul lain tidak perlu membaca ``os.environ``
secara langsung. Semua path relatif akan diubah menjadi path absolut berdasarkan
root project sehingga aplikasi tetap berjalan dari direktori kerja mana pun.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # python-dotenv bersifat opsional saat import (mis. ketika menjalankan unit test murni)
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - fallback bila dependency belum terpasang
    def load_dotenv(*_args, **_kwargs) -> bool:  # type: ignore
        return False


# Root project = .../receiptflow (3 level di atas file ini: config.py -> receiptflow -> src -> root)
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]


def _resolve_path(value: str) -> Path:
    """Ubah path (relatif/absolut) menjadi ``Path`` absolut terhadap root project."""
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


@dataclass(frozen=True)
class Config:
    """Snapshot konfigurasi aplikasi yang sudah ter-resolve."""

    app_name: str
    csv_output_path: Path
    database_path: Path
    google_credentials_path: Path
    google_sheet_name: str
    ocr_language: str
    tesseract_cmd: str | None = None
    project_root: Path = field(default=PROJECT_ROOT)

    # ----- Path turunan yang sering dipakai -----
    @property
    def logs_dir(self) -> Path:
        return self.project_root / "logs"

    @property
    def log_file(self) -> Path:
        return self.logs_dir / "app.log"

    @property
    def raw_dir(self) -> Path:
        return self.project_root / "data" / "raw"

    @property
    def processed_dir(self) -> Path:
        return self.project_root / "data" / "processed"

    @property
    def exports_dir(self) -> Path:
        return self.csv_output_path.parent

    def ensure_directories(self) -> None:
        """Pastikan seluruh folder yang dibutuhkan aplikasi sudah ada."""
        for directory in (
            self.raw_dir,
            self.processed_dir,
            self.exports_dir,
            self.database_path.parent,
            self.logs_dir,
            self.google_credentials_path.parent,
        ):
            directory.mkdir(parents=True, exist_ok=True)


def load_config(env_file: str | os.PathLike[str] | None = None) -> Config:
    """Baca konfigurasi dari ``.env`` lalu kembalikan objek :class:`Config`.

    Parameters
    ----------
    env_file:
        Lokasi file ``.env`` khusus. Bila ``None`` maka dicari ``.env`` di root project.
    """
    dotenv_path = Path(env_file) if env_file else PROJECT_ROOT / ".env"
    if dotenv_path.exists():
        load_dotenv(dotenv_path)
    else:  # tetap muat dari environment proses bila .env tidak ada
        load_dotenv()

    tesseract_cmd = os.getenv("TESSERACT_CMD", "").strip()

    return Config(
        app_name=os.getenv("APP_NAME", "ReceiptFlow"),
        csv_output_path=_resolve_path(os.getenv("CSV_OUTPUT_PATH", "data/exports/receipts.csv")),
        database_path=_resolve_path(os.getenv("DATABASE_PATH", "data/database/receiptflow.db")),
        google_credentials_path=_resolve_path(
            os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials/google_service_account.json")
        ),
        google_sheet_name=os.getenv("GOOGLE_SHEET_NAME", "ReceiptFlow Data"),
        ocr_language=os.getenv("OCR_LANGUAGE", "eng"),
        tesseract_cmd=tesseract_cmd or None,
    )


# Instance default yang bisa diimpor langsung: ``from receiptflow.config import config``
config: Config = load_config()
