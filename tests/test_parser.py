"""Unit test untuk ``ReceiptParser`` (parsing teks struk sederhana)."""

import pytest

from receiptflow.core.receipt_parser import ReceiptParser

SAMPLE_RECEIPT = """INDOMARET
JL SUDIRMAN NO 1
29/06/2026 10:30

INDOMIE GORENG       3.500
SUSU ULTRA 250ML     7.500
SABUN LIFEBUOY      12.000

SUBTOTAL            23.000
PPN                      0
TOTAL               23.000
TUNAI               25.000
KEMBALI              2.000
TERIMA KASIH
"""


@pytest.fixture()
def parser() -> ReceiptParser:
    return ReceiptParser()


class TestParse:
    def test_store_name(self, parser):
        receipt = parser.parse(SAMPLE_RECEIPT)
        assert receipt.store_name == "INDOMARET"

    def test_transaction_date_iso(self, parser):
        receipt = parser.parse(SAMPLE_RECEIPT)
        assert receipt.transaction_date == "2026-06-29"

    def test_items_extracted(self, parser):
        receipt = parser.parse(SAMPLE_RECEIPT)
        assert len(receipt.items) == 3
        names = " ".join(item.item_name for item in receipt.items)
        assert "INDOMIE" in names
        assert "SUSU" in names
        assert "SABUN" in names

    def test_item_prices(self, parser):
        receipt = parser.parse(SAMPLE_RECEIPT)
        prices = sorted(item.price for item in receipt.items)
        assert prices == [3500, 7500, 12000]

    def test_categories_assigned(self, parser):
        receipt = parser.parse(SAMPLE_RECEIPT)
        by_name = {item.item_name: item.category for item in receipt.items}
        susu = next(v for k, v in by_name.items() if "SUSU" in k)
        indomie = next(v for k, v in by_name.items() if "INDOMIE" in k)
        assert susu == "Minuman"
        assert indomie == "Makanan"

    def test_totals(self, parser):
        receipt = parser.parse(SAMPLE_RECEIPT)
        assert receipt.subtotal == 23000
        assert receipt.total == 23000
        assert receipt.tax == 0
        assert receipt.items_total == 23000

    def test_to_dict_contract(self, parser):
        data = parser.parse(SAMPLE_RECEIPT).to_dict()
        assert set(data.keys()) == {
            "store_name", "transaction_date", "items",
            "subtotal", "tax", "discount", "total", "raw_text",
        }
        assert isinstance(data["items"], list)
        assert set(data["items"][0].keys()) == {
            "item_name", "quantity", "category", "price",
        }

    def test_empty_text(self, parser):
        receipt = parser.parse("")
        assert receipt.store_name == "UNKNOWN"
        assert receipt.items == []
        assert receipt.total == 0
        assert receipt.transaction_date is None
