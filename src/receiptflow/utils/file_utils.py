"""Utility terkait file & direktori.

Termasuk penyimpanan file upload dari Streamlit dengan nama unik dan aman
(mencegah *path traversal* dari nama file yang dikirim user).
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .logger import get_logger

logger = get_logger(__name__)

# Karakter yang diizinkan pada nama file hasil sanitasi.
_SAFE_CHAR_PATTERN = re.compile(r"[^A-Za-z0-9._-]+")


def ensure_directory(path: str | Path) -> Path:
    """Pastikan direktori ``path`` ada (buat bila belum) lalu kembalikan ``Path``-nya."""
    directory = Path(path)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _sanitize_filename(filename: str) -> str:
    """Bersihkan nama file agar aman dipakai (cegah path traversal & karakter aneh)."""
    # Ambil komponen nama saja, buang direktori apa pun yang menyusup.
    base = Path(str(filename)).name
    base = _SAFE_CHAR_PATTERN.sub("_", base).strip("._")
    return base or "file"


def generate_unique_filename(filename: str) -> str:
    """Hasilkan nama file unik dengan menambahkan timestamp + token acak.

    Contoh: ``"struk.jpg"`` -> ``"struk_20260629_103015_a1b2c3d4.jpg"``.
    """
    safe = _sanitize_filename(filename)
    stem = Path(safe).stem
    suffix = Path(safe).suffix
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    token = uuid.uuid4().hex[:8]
    return f"{stem}_{timestamp}_{token}{suffix}"


def save_uploaded_file(uploaded_file: Any, target_dir: str | Path) -> Path:
    """Simpan file upload (Streamlit ``UploadedFile`` atau objek file-like) ke ``target_dir``.

    Nama file disanitasi & dibuat unik. Mengembalikan path file yang tersimpan.
    """
    directory = ensure_directory(target_dir)

    original_name = getattr(uploaded_file, "name", "upload.bin")
    unique_name = generate_unique_filename(original_name)

    # Bangun path target lalu pastikan tetap berada di dalam ``directory`` (anti traversal).
    destination = (directory / unique_name).resolve()
    if directory.resolve() not in destination.parents and destination.parent != directory.resolve():
        raise ValueError("Path file tidak valid (terindikasi path traversal).")

    # Ambil byte dari berbagai jenis objek upload.
    if hasattr(uploaded_file, "getbuffer"):
        data = uploaded_file.getbuffer()
    elif hasattr(uploaded_file, "read"):
        data = uploaded_file.read()
    elif isinstance(uploaded_file, (bytes, bytearray)):
        data = uploaded_file
    else:
        raise TypeError("Objek upload tidak didukung: tidak punya .getbuffer()/.read().")

    with open(destination, "wb") as out_file:
        out_file.write(data)

    logger.info("File upload disimpan: %s", destination)
    return destination
