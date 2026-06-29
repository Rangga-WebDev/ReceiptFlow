"""Kategorisasi otomatis item belanja berdasarkan keyword nama item.

Pendekatan rule-based sederhana: cocokkan nama item (lowercase) dengan kamus
keyword per kategori. Item yang tidak cocok masuk ke kategori ``"Lainnya"``.
"""

from __future__ import annotations

import re

# Urutan kategori = urutan prioritas pengecekan (yang lebih spesifik lebih dulu).
# Hindari keyword yang terlalu pendek (<=2 huruf) agar tidak salah cocok.
DEFAULT_KEYWORDS: dict[str, list[str]] = {
    "Tagihan": [
        "pulsa", "token", "listrik", "pln", "voucher", "paket data", "kuota",
        "internet", "wifi", "tagihan", "pdam", "bpjs", "indihome", "telkom",
    ],
    "Transportasi": [
        "bensin", "pertalite", "pertamax", "solar", "parkir", "tol", "grab",
        "gojek", "ojek", "bbm", "oli", "busway", "mrt", "krl", "tiket", "transport",
    ],
    "Kesehatan": [
        "obat", "vitamin", "masker", "sanitizer", "betadine", "paracetamol",
        "panadol", "tolak angin", "bodrex", "kayu putih", "plester", "hansaplast",
        "koyo", "promag", "antimo", "minyak telon", "antis", "sirup obat",
    ],
    "Kebutuhan Rumah": [
        "sabun", "shampoo", "sampo", "detergen", "deterjen", "pewangi", "tissue",
        "tisu", "pasta gigi", "odol", "sikat gigi", "pembersih", "sunlight",
        "rinso", "molto", "baygon", "pel", "sapu", "plastik", "kantong", "lampu",
        "baterai", "battery", "pengharum", "kapur barus", "pembalut", "popok",
    ],
    "Cemilan": [
        "snack", "chiki", "chitato", "biskuit", "wafer", "coklat", "chocolate",
        "permen", "keripik", "kerupuk", "oreo", "beng", "taro", "qtela", "cemilan",
        "kacang", "pilus", "momogi", "lays", "richeese", "nabati", "astor", "tango",
    ],
    "Minuman": [
        "susu", "kopi", "teh", "aqua", "juice", "jus", "soda", "cola", "coca",
        "sprite", "fanta", "pocari", "ultra", "milk", "energen", "sirup", "minuman",
        "le minerale", "floridina", "nutrisari", "milo", "yakult", "frestea", "air mineral",
    ],
    "Makanan": [
        "nasi", "mie", "mi goreng", "indomie", "ayam", "telur", "roti", "beras",
        "daging", "ikan", "sayur", "tahu", "tempe", "bakso", "sosis", "nugget",
        "rendang", "sarden", "kornet", "bumbu", "garam", "gula", "minyak goreng",
        "tepung", "mentega", "keju", "saus", "kecap", "makanan", "margarin",
    ],
}

DEFAULT_CATEGORY = "Lainnya"

# Semua kategori yang tersedia (untuk dropdown UI, dsb).
ALL_CATEGORIES: list[str] = [
    "Makanan", "Minuman", "Cemilan", "Kebutuhan Rumah",
    "Kesehatan", "Tagihan", "Transportasi", "Lainnya",
]


class ExpenseCategorizer:
    """Tentukan kategori pengeluaran dari nama item secara otomatis."""

    def __init__(
        self,
        keywords: dict[str, list[str]] | None = None,
        default_category: str = DEFAULT_CATEGORY,
    ) -> None:
        self.keywords = keywords or DEFAULT_KEYWORDS
        self.default_category = default_category
        # Precompile pola per kategori. Memakai batas kata (\b) agar tidak salah
        # cocok, mis. keyword "tol" tidak ikut cocok pada kata "botol".
        self._patterns: dict[str, re.Pattern[str]] = {
            category: re.compile(
                r"\b(?:" + "|".join(re.escape(kw.strip()) for kw in kws) + r")\b",
                re.IGNORECASE,
            )
            for category, kws in self.keywords.items()
            if kws
        }

    def categorize(self, item_name: str | None) -> str:
        """Kembalikan kategori untuk ``item_name`` (default ``"Lainnya"``)."""
        if not item_name:
            return self.default_category
        name = item_name.lower()
        for category, pattern in self._patterns.items():
            if pattern.search(name):
                return category
        return self.default_category

    def categorize_items(self, items: list[dict]) -> list[dict]:
        """Terapkan kategori ke list dict item (mengisi/menimpa field ``category``)."""
        for item in items:
            item["category"] = self.categorize(item.get("item_name", ""))
        return items
