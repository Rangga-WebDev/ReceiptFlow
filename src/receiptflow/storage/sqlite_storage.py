"""Penyimpanan data struk ke database SQLite lokal.

Skema relasional: satu ``receipts`` memiliki banyak ``receipt_items``
(relasi via ``receipt_id``). Semua query memakai *parameter binding* (``?``)
untuk mencegah SQL injection.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

from ..config import config
from ..schemas import ReceiptData
from ..utils.file_utils import ensure_directory
from ..utils.logger import get_logger

logger = get_logger(__name__)

_CREATE_RECEIPTS = """
CREATE TABLE IF NOT EXISTS receipts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_name TEXT,
    transaction_date TEXT,
    subtotal INTEGER,
    tax INTEGER,
    discount INTEGER,
    receipt_total INTEGER,
    raw_text TEXT,
    created_at TEXT
);
"""

_CREATE_RECEIPT_ITEMS = """
CREATE TABLE IF NOT EXISTS receipt_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_id INTEGER,
    item_name TEXT,
    quantity REAL,
    category TEXT,
    price INTEGER,
    FOREIGN KEY (receipt_id) REFERENCES receipts(id)
);
"""


class SQLiteStorage:
    """CRUD sederhana untuk data struk di SQLite."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else config.database_path
        ensure_directory(self.db_path.parent)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(_CREATE_RECEIPTS)
            conn.execute(_CREATE_RECEIPT_ITEMS)
        logger.info("Database SQLite siap: %s", self.db_path)

    # ------------------------------------------------------------------ #
    # Insert
    # ------------------------------------------------------------------ #
    def insert_receipt(self, receipt: ReceiptData | dict) -> int:
        """Simpan satu struk beserta item-nya. Mengembalikan ``receipt_id`` baru."""
        if isinstance(receipt, dict):
            receipt = ReceiptData.from_dict(receipt)

        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO receipts
                    (store_name, transaction_date, subtotal, tax, discount,
                     receipt_total, raw_text, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    receipt.store_name,
                    receipt.transaction_date,
                    receipt.subtotal,
                    receipt.tax,
                    receipt.discount,
                    receipt.total,
                    receipt.raw_text,
                    created_at,
                ),
            )
            receipt_id = int(cursor.lastrowid)

            if receipt.items:
                conn.executemany(
                    """
                    INSERT INTO receipt_items
                        (receipt_id, item_name, quantity, category, price)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    [
                        (receipt_id, item.item_name, item.quantity, item.category, item.price)
                        for item in receipt.items
                    ],
                )
        logger.info(
            "Struk #%d tersimpan ke SQLite (%d item).", receipt_id, len(receipt.items)
        )
        return receipt_id

    # ------------------------------------------------------------------ #
    # Query
    # ------------------------------------------------------------------ #
    def get_all_receipts(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM receipts ORDER BY id DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def get_items(self, receipt_id: int | None = None) -> list[dict]:
        with self._connect() as conn:
            if receipt_id is None:
                rows = conn.execute("SELECT * FROM receipt_items ORDER BY id").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM receipt_items WHERE receipt_id = ? ORDER BY id",
                    (receipt_id,),
                ).fetchall()
        return [dict(row) for row in rows]

    def get_receipt_count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS n FROM receipts").fetchone()
        return int(row["n"]) if row else 0

    def get_items_dataframe(self) -> pd.DataFrame:
        """Gabungan item + header struk dalam format kolom CSV (untuk analitik)."""
        query = """
            SELECT
                r.created_at      AS input_date,
                r.store_name      AS store_name,
                r.transaction_date AS transaction_date,
                i.item_name       AS item_name,
                i.quantity        AS quantity,
                i.category        AS category,
                i.price           AS price,
                r.receipt_total   AS receipt_total,
                r.id              AS receipt_id
            FROM receipt_items i
            JOIN receipts r ON r.id = i.receipt_id
            ORDER BY r.id DESC, i.id
        """
        with self._connect() as conn:
            return pd.read_sql_query(query, conn)
