"""Utility untuk membersihkan & memformat nominal uang (Rupiah).

OCR sering keliru membaca angka, misalnya:

* ``"Rp 12.000"``  -> 12000
* ``"12,000"``     -> 12000
* ``"12.OOO"``     -> 12000  (huruf O dibaca sebagai angka 0)
* ``"I2.5OO"``     -> 12500  (huruf I dibaca sebagai angka 1)

Modul ini mengubah teks "kotor" tersebut menjadi integer Rupiah yang bersih,
serta menyediakan formatter ke format Rupiah Indonesia.
"""

from __future__ import annotations

import re

# Pemetaan kesalahan OCR huruf -> angka yang umum terjadi pada nominal uang.
_OCR_DIGIT_MAP = str.maketrans(
    {
        "O": "0",
        "o": "0",
        "D": "0",
        "Q": "0",
        "I": "1",
        "i": "1",
        "l": "1",
        "L": "1",
        "|": "1",
        "!": "1",
        "S": "5",
        "s": "5",
        "B": "8",
        "Z": "2",
        "z": "2",
    }
)

# Hapus penanda mata uang sebelum parsing.
_CURRENCY_PATTERN = re.compile(r"(?i)\b(rp|idr|rupiah)\b\.?")


def clean_money(value: object) -> int:
    """Ubah teks nominal yang "kotor" menjadi integer Rupiah.

    Mengembalikan ``0`` bila tidak ada angka yang bisa diparse.
    """
    if value is None:
        return 0
    if isinstance(value, bool):  # hindari True/False ikut terkonversi
        return 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(round(value))

    text = str(value).strip()
    if not text:
        return 0

    # Tangani tanda negatif (mis. diskon) — termasuk notasi kurung (1.000).
    negative = text.lstrip().startswith("-") or (text.startswith("(") and text.endswith(")"))

    # 1) Buang penanda mata uang.
    text = _CURRENCY_PATTERN.sub("", text)
    # 2) Perbaiki kesalahan OCR huruf -> angka.
    text = text.translate(_OCR_DIGIT_MAP)
    # 3) Sisakan hanya digit, pemisah, dan minus.
    text = re.sub(r"[^0-9.,-]", "", text)
    if not text:
        return 0

    # 4) Buang desimal gaya Indonesia (koma diikuti 1-2 digit di akhir), mis. "12.000,50".
    text = re.sub(r",\d{1,2}$", "", text)
    # 5) Hilangkan seluruh pemisah ribuan ('.' dan ',').
    digits = re.sub(r"[.,]", "", text)
    digits = digits.replace("-", "")
    if not digits:
        return 0

    result = int(digits)
    return -result if negative else result


def format_rupiah(value: object) -> str:
    """Ubah integer menjadi format Rupiah Indonesia, mis. ``12000`` -> ``"Rp 12.000"``."""
    if isinstance(value, str):
        number = clean_money(value)
    elif isinstance(value, bool) or value is None:
        number = 0
    else:
        try:
            number = int(round(float(value)))
        except (TypeError, ValueError):
            number = 0

    negative = number < 0
    formatted = f"{abs(number):,}".replace(",", ".")
    return f"-Rp {formatted}" if negative else f"Rp {formatted}"
