"""Skema data terstruktur untuk ReceiptFlow.

Menggunakan ``dataclasses`` standar (tanpa dependency tambahan) agar ringan namun
tetap rapi dan mudah dipahami. Dua entitas utama:

* :class:`ReceiptItem` — satu baris item pada struk.
* :class:`ReceiptData`  — keseluruhan struk beserta daftar item-nya.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ReceiptItem:
    """Satu baris item belanja pada struk."""

    item_name: str
    quantity: float = 1.0
    category: str = "Lainnya"
    price: int = 0  # nominal (Rupiah) untuk baris ini, sesuai yang tercetak di struk

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_name": self.item_name,
            "quantity": self.quantity,
            "category": self.category,
            "price": self.price,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReceiptItem":
        return cls(
            item_name=str(data.get("item_name", "")).strip(),
            quantity=float(data.get("quantity", 1) or 1),
            category=str(data.get("category", "Lainnya") or "Lainnya"),
            price=int(data.get("price", 0) or 0),
        )


@dataclass
class ReceiptData:
    """Representasi lengkap sebuah struk hasil ekstraksi."""

    store_name: str = "UNKNOWN"
    transaction_date: str | None = None  # format ISO "YYYY-MM-DD"
    items: list[ReceiptItem] = field(default_factory=list)
    subtotal: int = 0
    tax: int = 0
    discount: int = 0
    total: int = 0
    raw_text: str = ""

    # ----- Helper -----
    @property
    def items_total(self) -> int:
        """Jumlah seluruh harga item (dipakai validator untuk cek konsistensi total)."""
        return sum(int(item.price) for item in self.items)

    @property
    def item_count(self) -> int:
        return len(self.items)

    def add_item(self, item: ReceiptItem) -> None:
        self.items.append(item)

    def to_dict(self) -> dict[str, Any]:
        """Serialisasi ke struktur dictionary sesuai kontrak output parser."""
        return {
            "store_name": self.store_name,
            "transaction_date": self.transaction_date,
            "items": [item.to_dict() for item in self.items],
            "subtotal": self.subtotal,
            "tax": self.tax,
            "discount": self.discount,
            "total": self.total,
            "raw_text": self.raw_text,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReceiptData":
        raw_items = data.get("items") or []
        items = [
            item if isinstance(item, ReceiptItem) else ReceiptItem.from_dict(item)
            for item in raw_items
        ]
        return cls(
            store_name=str(data.get("store_name", "UNKNOWN") or "UNKNOWN"),
            transaction_date=data.get("transaction_date"),
            items=items,
            subtotal=int(data.get("subtotal", 0) or 0),
            tax=int(data.get("tax", 0) or 0),
            discount=int(data.get("discount", 0) or 0),
            total=int(data.get("total", 0) or 0),
            raw_text=str(data.get("raw_text", "") or ""),
        )
