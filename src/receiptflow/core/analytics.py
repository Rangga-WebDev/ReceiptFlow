"""Analitik pengeluaran dari data item-level (skema CSV ReceiptFlow).

Kelas :class:`ExpenseAnalytics` menerima ``pandas.DataFrame`` berisi baris per item
(kolom sesuai ``CSVStorage``) dan menyediakan agregasi siap pakai untuk grafik
Streamlit / Plotly.
"""

from __future__ import annotations

import pandas as pd

from ..utils.logger import get_logger

logger = get_logger(__name__)

EXPECTED_COLUMNS = [
    "input_date",
    "store_name",
    "transaction_date",
    "item_name",
    "quantity",
    "category",
    "price",
    "receipt_total",
]


class ExpenseAnalytics:
    """Hitung ringkasan & agregasi pengeluaran dari DataFrame item-level."""

    def __init__(self, data: pd.DataFrame | None = None) -> None:
        self.df = self._prepare(data if data is not None else pd.DataFrame())

    @classmethod
    def from_records(cls, records: list[dict]) -> "ExpenseAnalytics":
        return cls(pd.DataFrame(records))

    # ------------------------------------------------------------------ #
    # Persiapan data
    # ------------------------------------------------------------------ #
    @staticmethod
    def _prepare(data: pd.DataFrame) -> pd.DataFrame:
        df = data.copy()
        for column in EXPECTED_COLUMNS:
            if column not in df.columns:
                df[column] = pd.NA

        # Koersi tipe numerik.
        df["price"] = pd.to_numeric(df["price"], errors="coerce").fillna(0)
        df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(0)
        df["receipt_total"] = pd.to_numeric(df["receipt_total"], errors="coerce").fillna(0)

        # Parse tanggal transaksi & turunkan kolom bulan "YYYY-MM".
        df["transaction_date"] = pd.to_datetime(
            df["transaction_date"], errors="coerce", format="mixed"
        )
        df["month"] = df["transaction_date"].dt.strftime("%Y-%m")
        return df

    @property
    def is_empty(self) -> bool:
        return self.df.empty

    # ------------------------------------------------------------------ #
    # Ringkasan skalar
    # ------------------------------------------------------------------ #
    def total_spending(self) -> int:
        return int(self.df["price"].sum())

    def total_items(self) -> int:
        return int(len(self.df))

    def total_quantity(self) -> float:
        return float(self.df["quantity"].sum())

    def average_item_price(self) -> float:
        if self.is_empty:
            return 0.0
        return float(self.df["price"].mean())

    def transaction_count(self) -> int:
        """Perkiraan jumlah transaksi (struk) unik."""
        if self.is_empty:
            return 0
        if "receipt_id" in self.df.columns and self.df["receipt_id"].notna().any():
            return int(self.df["receipt_id"].nunique())
        return int(
            self.df.drop_duplicates(
                subset=["store_name", "transaction_date", "receipt_total"]
            ).shape[0]
        )

    def summary(self) -> dict[str, float | int]:
        return {
            "total_spending": self.total_spending(),
            "total_items": self.total_items(),
            "total_quantity": self.total_quantity(),
            "average_item_price": self.average_item_price(),
            "transaction_count": self.transaction_count(),
        }

    # ------------------------------------------------------------------ #
    # Agregasi untuk grafik
    # ------------------------------------------------------------------ #
    def monthly_spending(self) -> pd.DataFrame:
        """Total pengeluaran per bulan -> kolom [month, total]."""
        if self.is_empty:
            return pd.DataFrame(columns=["month", "total"])
        grouped = (
            self.df.dropna(subset=["month"])
            .groupby("month", as_index=False)["price"]
            .sum()
            .rename(columns={"price": "total"})
            .sort_values("month")
            .reset_index(drop=True)
        )
        return grouped

    def spending_by_category(self) -> pd.DataFrame:
        """Total pengeluaran per kategori -> kolom [category, total]."""
        if self.is_empty:
            return pd.DataFrame(columns=["category", "total"])
        grouped = (
            self.df.groupby("category", as_index=False)["price"]
            .sum()
            .rename(columns={"price": "total"})
            .sort_values("total", ascending=False)
            .reset_index(drop=True)
        )
        return grouped

    def top_items(self, n: int = 10) -> pd.DataFrame:
        """Top-N item berdasarkan total pengeluaran -> [item_name, total, quantity, count]."""
        if self.is_empty:
            return pd.DataFrame(columns=["item_name", "total", "quantity", "count"])
        grouped = (
            self.df.groupby("item_name", as_index=False)
            .agg(total=("price", "sum"), quantity=("quantity", "sum"), count=("item_name", "size"))
            .sort_values("total", ascending=False)
            .head(n)
            .reset_index(drop=True)
        )
        return grouped

    def spending_by_store(self) -> pd.DataFrame:
        """Ringkasan per toko -> [store_name, transactions, total]."""
        if self.is_empty:
            return pd.DataFrame(columns=["store_name", "transactions", "total"])
        records = []
        for store, group in self.df.groupby("store_name"):
            transactions = group.drop_duplicates(
                subset=["transaction_date", "receipt_total"]
            ).shape[0]
            records.append(
                {
                    "store_name": store,
                    "transactions": int(transactions),
                    "total": int(group["price"].sum()),
                }
            )
        return (
            pd.DataFrame(records)
            .sort_values("total", ascending=False)
            .reset_index(drop=True)
        )

    # ------------------------------------------------------------------ #
    # Filter (dipakai dashboard)
    # ------------------------------------------------------------------ #
    def available_months(self) -> list[str]:
        if self.is_empty:
            return []
        months = self.df["month"].dropna().unique().tolist()
        return sorted(months)

    def available_categories(self) -> list[str]:
        if self.is_empty:
            return []
        return sorted(self.df["category"].dropna().unique().tolist())

    def filter(self, month: str | None = None, category: str | None = None) -> "ExpenseAnalytics":
        """Kembalikan instance baru yang sudah difilter per bulan dan/atau kategori."""
        df = self.df
        if month and month != "Semua":
            df = df[df["month"] == month]
        if category and category != "Semua":
            df = df[df["category"] == category]
        return ExpenseAnalytics(df)
