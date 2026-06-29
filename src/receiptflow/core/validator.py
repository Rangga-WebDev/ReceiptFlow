"""Validasi data struk hasil ekstraksi sebelum disimpan.

Prinsip penting: validator **tidak menolak** data secara keras. Hasil OCR sering
tidak sempurna, jadi tujuannya adalah memberi *warning* agar user bisa memperbaiki
data secara manual sebelum menyimpan.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..schemas import ReceiptData
from ..utils.money_utils import format_rupiah


@dataclass
class ValidationResult:
    """Hasil validasi: status + daftar pesan error & warning."""

    is_valid: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def has_warnings(self) -> bool:
        return bool(self.warnings)

    @property
    def messages(self) -> list[str]:
        return self.errors + self.warnings

    def summary(self) -> str:
        if not self.errors and not self.warnings:
            return "Data valid. Tidak ada masalah terdeteksi."
        parts = []
        if self.errors:
            parts.append(f"{len(self.errors)} error")
        if self.warnings:
            parts.append(f"{len(self.warnings)} warning")
        return "Ditemukan " + " dan ".join(parts) + "."


class ReceiptValidator:
    """Periksa konsistensi & kelengkapan data struk."""

    def __init__(self, tolerance_ratio: float = 0.01, min_tolerance: int = 1) -> None:
        # Toleransi selisih nominal (mis. karena pembulatan): 1% atau minimal Rp1.
        self.tolerance_ratio = tolerance_ratio
        self.min_tolerance = min_tolerance

    def _tolerance(self, value: int) -> int:
        return max(self.min_tolerance, round(abs(value) * self.tolerance_ratio))

    def validate(self, receipt: ReceiptData | dict) -> ValidationResult:
        """Validasi struk. Mengembalikan :class:`ValidationResult`."""
        if isinstance(receipt, dict):
            receipt = ReceiptData.from_dict(receipt)

        errors: list[str] = []
        warnings: list[str] = []

        # --- Validasi level item ---
        if not receipt.items:
            warnings.append("Tidak ada item yang terdeteksi. Tambahkan item secara manual.")

        for idx, item in enumerate(receipt.items, start=1):
            label = item.item_name.strip() if item.item_name else ""
            if not label:
                warnings.append(f"Item #{idx}: nama item kosong.")
            if item.price is None:
                warnings.append(f"Item #{idx}: harga kosong.")
            elif item.price < 0:
                errors.append(
                    f"Item #{idx} ('{label or '-'}'): harga negatif "
                    f"({format_rupiah(item.price)})."
                )
            elif item.price == 0:
                warnings.append(
                    f"Item #{idx} ('{label or '-'}'): harga 0 — mohon periksa kembali."
                )
            if item.quantity is not None and item.quantity <= 0:
                warnings.append(f"Item #{idx} ('{label or '-'}'): kuantitas harus lebih dari 0.")

        # --- Validasi konsistensi total ---
        items_total = receipt.items_total
        subtotal = receipt.subtotal or 0

        if receipt.items and subtotal:
            if abs(items_total - subtotal) > self._tolerance(subtotal):
                warnings.append(
                    f"Jumlah harga item ({format_rupiah(items_total)}) berbeda dengan "
                    f"subtotal struk ({format_rupiah(subtotal)})."
                )

        if receipt.total:
            base = subtotal or items_total
            computed_total = base + (receipt.tax or 0) - (receipt.discount or 0)
            if abs(receipt.total - computed_total) > self._tolerance(receipt.total):
                warnings.append(
                    f"Total struk ({format_rupiah(receipt.total)}) tidak sesuai dengan "
                    f"perhitungan subtotal + pajak - diskon ({format_rupiah(computed_total)})."
                )
        elif receipt.items:
            warnings.append("Total belanja tidak terdeteksi. Mohon isi total secara manual.")

        is_valid = len(errors) == 0
        return ValidationResult(is_valid=is_valid, errors=errors, warnings=warnings)
