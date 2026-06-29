"""Parsing teks hasil OCR menjadi data struk terstruktur.

Pendekatan: *rule-based* + *regex*. Karena format struk sangat beragam, modul ini
memakai heuristik yang pragmatis:

* Nama toko  -> ambil dari baris teratas yang bermakna.
* Tanggal    -> cocokkan beragam format lalu normalisasi ke ISO ``YYYY-MM-DD``.
* Item+harga -> baris yang diakhiri token harga, dengan teks nama di depannya.
* Subtotal / pajak / diskon / total -> dicari dari baris berlabel terkait.

Output utama berupa :class:`ReceiptData` (panggil ``.to_dict()`` untuk mendapatkan
dictionary sesuai kontrak).
"""

from __future__ import annotations

import re
from datetime import datetime

from ..schemas import ReceiptData, ReceiptItem
from ..utils.logger import get_logger
from ..utils.money_utils import clean_money
from .categorizer import ExpenseCategorizer

logger = get_logger(__name__)

# Token harga di akhir baris: "3.500", "11.000", "1.234.567", atau angka polos >=3 digit.
_PRICE_AT_END = re.compile(
    r"(?P<price>\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{2})?|\d{3,}(?:[.,]\d{2})?)\s*$"
)

# Pola kuantitas: "2 x 3.500", "2x3500", "1.5 x 10000", "3 @ 2.000".
_QTY = re.compile(r"(?P<qty>\d+(?:[.,]\d+)?)\s*[xX@]\s*\d")

# Baris yang hanya berisi "qty x harga" (tanpa nama item) -> milik item sebelumnya.
_QTY_ONLY_LINE = re.compile(r"^\s*\d+(?:[.,]\d+)?\s*[xX@]\s*[\d.,]+\s*$")

# Kata kunci baris ringkasan / non-item (memakai batas kata agar tidak salah cocok).
_SUMMARY_WORDS = [
    "subtotal", "sub total", "total", "grand total", "tunai", "cash", "kembali",
    "kembalian", "change", "ppn", "pajak", "tax", "pb1", "diskon", "discount",
    "potongan", "hemat", "npwp", "kasir", "cashier", "terima kasih", "thank",
    "struk", "faktur", "invoice", "nota", "telp", "telepon", "jalan", "alamat",
    "www", "http", "member", "point", "poin", "bayar", "hutang", "qris", "debit",
    "kredit", "kartu", "visa", "master", "emoney", "saldo", "approval", "batch",
    "trace", "harga", "qty", "jumlah", "item", "ref", "no.", "npwp",
]
_SUMMARY_RE = re.compile(r"(?i)(?:" + "|".join(re.escape(w) for w in _SUMMARY_WORDS) + r")")

# Penanda alamat/baris non-toko saat mendeteksi nama toko.
_ADDRESS_RE = re.compile(r"(?i)\b(jl|jalan|alamat|telp|telepon|no\.?|rt|rw|kel|kec|ph)\b")

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "mei": 5, "jun": 6,
    "jul": 7, "aug": 8, "agu": 8, "ags": 8, "sep": 9, "oct": 10, "okt": 10,
    "nov": 11, "dec": 12, "des": 12,
}

# Pola tanggal yang didukung.
_DATE_NUMERIC = re.compile(r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b")
_DATE_ISO = re.compile(r"\b(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})\b")
_DATE_TEXT = re.compile(r"\b(\d{1,2})\s+([A-Za-z]{3,})\.?\s+(\d{4})\b")


class ReceiptParser:
    """Ekstraksi data terstruktur dari raw text OCR."""

    def __init__(self, categorizer: ExpenseCategorizer | None = None) -> None:
        self.categorizer = categorizer or ExpenseCategorizer()

    # ------------------------------------------------------------------ #
    # Entry point
    # ------------------------------------------------------------------ #
    def parse(self, raw_text: str) -> ReceiptData:
        """Parse raw OCR text menjadi :class:`ReceiptData`."""
        lines = self.clean_text(raw_text)

        store_name = self._extract_store_name(lines)
        transaction_date = self._extract_date(lines)
        items = self._extract_items(lines)

        subtotal = self._extract_amount(lines, ["subtotal", "sub total", "sub-total"]) or 0
        tax = self._extract_amount(lines, ["ppn", "pajak", "tax", "pb1", "pb 1"]) or 0
        discount = self._extract_amount(
            lines, ["diskon", "discount", "potongan", "disc", "hemat"]
        ) or 0
        total = self._extract_total(lines)

        items_total = sum(item.price for item in items)
        if not subtotal:
            subtotal = items_total
        if not total:
            total = subtotal + tax - discount if subtotal else items_total

        receipt = ReceiptData(
            store_name=store_name,
            transaction_date=transaction_date,
            items=items,
            subtotal=subtotal,
            tax=tax,
            discount=discount,
            total=total,
            raw_text=raw_text or "",
        )
        logger.info(
            "Parsing selesai: toko=%s, %d item, total=%s",
            store_name, len(items), total,
        )
        return receipt

    # ------------------------------------------------------------------ #
    # Pembersihan teks
    # ------------------------------------------------------------------ #
    @staticmethod
    def clean_text(raw_text: str) -> list[str]:
        """Pecah raw text menjadi baris-baris bersih (buang baris kosong)."""
        if not raw_text:
            return []
        lines: list[str] = []
        for raw_line in raw_text.splitlines():
            line = raw_line.replace("\t", " ").strip()
            line = re.sub(r"[ ]{2,}", " ", line)
            if line:
                lines.append(line)
        return lines

    # ------------------------------------------------------------------ #
    # Nama toko
    # ------------------------------------------------------------------ #
    def _extract_store_name(self, lines: list[str]) -> str:
        for line in lines[:6]:
            if self._is_summary_line(line) or _ADDRESS_RE.search(line):
                continue
            letters = re.sub(r"[^A-Za-z]", "", line)
            if len(letters) < 3:
                continue
            if self._looks_like_date(line):
                continue
            return re.sub(r"\s{2,}", " ", line).strip().upper()
        return "UNKNOWN"

    # ------------------------------------------------------------------ #
    # Tanggal
    # ------------------------------------------------------------------ #
    def _extract_date(self, lines: list[str]) -> str | None:
        text = "\n".join(lines)
        for line in lines:
            parsed = self._parse_date_from_text(line)
            if parsed:
                return parsed
        return self._parse_date_from_text(text)

    def _parse_date_from_text(self, text: str) -> str | None:
        m = _DATE_ISO.search(text)
        if m:
            iso = self._build_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            if iso:
                return iso

        m = _DATE_NUMERIC.search(text)
        if m:
            day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
            year = self._normalize_year(year)
            iso = self._build_date(year, month, day)
            if iso:
                return iso

        m = _DATE_TEXT.search(text)
        if m:
            day = int(m.group(1))
            month = _MONTHS.get(m.group(2)[:3].lower())
            year = int(m.group(3))
            if month:
                iso = self._build_date(year, month, day)
                if iso:
                    return iso
        return None

    @staticmethod
    def _normalize_year(year: int) -> int:
        return year + 2000 if year < 100 else year

    @staticmethod
    def _build_date(year: int, month: int, day: int) -> str | None:
        try:
            return datetime(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            return None

    def _looks_like_date(self, text: str) -> bool:
        return bool(
            _DATE_ISO.search(text) or _DATE_NUMERIC.search(text) or _DATE_TEXT.search(text)
        )

    # ------------------------------------------------------------------ #
    # Item & harga
    # ------------------------------------------------------------------ #
    def _extract_items(self, lines: list[str]) -> list[ReceiptItem]:
        items: list[ReceiptItem] = []
        for line in lines:
            if self._is_summary_line(line):
                continue

            # Baris "2 x 3.500" tanpa nama -> set kuantitas item sebelumnya.
            if _QTY_ONLY_LINE.match(line):
                qty_match = _QTY.search(line)
                if qty_match and items:
                    items[-1].quantity = self._to_float(qty_match.group("qty"))
                continue

            price_match = _PRICE_AT_END.search(line)
            if not price_match:
                continue

            price = clean_money(price_match.group("price"))
            name_part = line[: price_match.start()].strip(" .-_:|")

            quantity = 1.0
            qty_match = _QTY.search(name_part)
            if qty_match:
                quantity = self._to_float(qty_match.group("qty"))
                name_part = name_part[: qty_match.start()].strip(" .-_:|")

            # Nama harus mengandung minimal 2 huruf agar dianggap item valid.
            if len(re.sub(r"[^A-Za-z]", "", name_part)) < 2:
                continue

            name = re.sub(r"\s{2,}", " ", name_part).strip().upper()
            category = self.categorizer.categorize(name)
            items.append(
                ReceiptItem(item_name=name, quantity=quantity, category=category, price=price)
            )
        return items

    # ------------------------------------------------------------------ #
    # Subtotal / pajak / diskon / total
    # ------------------------------------------------------------------ #
    def _extract_amount(
        self, lines: list[str], keywords: list[str], exclude: tuple[str, ...] = ()
    ) -> int | None:
        # Pakai batas kata agar "discount" tidak salah cocok dengan "discovery", dll.
        pattern = re.compile(
            r"(?i)\b(?:" + "|".join(re.escape(k) for k in keywords) + r")\b"
        )
        found: int | None = None
        for line in lines:
            low = line.lower()
            if exclude and any(token in low for token in exclude):
                continue
            if pattern.search(line):
                price_match = _PRICE_AT_END.search(line)
                if price_match:
                    found = clean_money(price_match.group("price"))
        return found

    def _extract_total(self, lines: list[str]) -> int:
        # \btotal\b tidak akan cocok dengan "subtotal" (tak ada batas kata sebelum 'total').
        pattern = re.compile(r"(?i)\b(?:grand total|total belanja|total bayar|total|jumlah)\b")
        exclude = ("sub", "item", "qty", "disc", "hemat", "kuantitas", "kembali")
        found = 0
        for line in lines:
            low = line.lower()
            if any(token in low for token in exclude):
                continue
            if pattern.search(line):
                price_match = _PRICE_AT_END.search(line)
                if price_match:
                    found = clean_money(price_match.group("price"))
        return found

    # ------------------------------------------------------------------ #
    # Helper
    # ------------------------------------------------------------------ #
    @staticmethod
    def _is_summary_line(line: str) -> bool:
        return bool(_SUMMARY_RE.search(line))

    @staticmethod
    def _to_float(value: str) -> float:
        try:
            return float(value.replace(",", "."))
        except ValueError:
            return 1.0
