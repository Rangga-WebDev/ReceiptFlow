"""Unit test untuk ``ExpenseCategorizer``."""

import pytest

from receiptflow.core.categorizer import ExpenseCategorizer


@pytest.fixture()
def categorizer() -> ExpenseCategorizer:
    return ExpenseCategorizer()


class TestCategorize:
    def test_makanan(self, categorizer):
        assert categorizer.categorize("INDOMIE GORENG") == "Makanan"
        assert categorizer.categorize("Telur Ayam Negeri") == "Makanan"

    def test_minuman(self, categorizer):
        assert categorizer.categorize("SUSU ULTRA 250ML") == "Minuman"
        # "BOTOL" tidak boleh salah masuk Transportasi (keyword "tol").
        assert categorizer.categorize("TEH BOTOL SOSRO") == "Minuman"

    def test_cemilan(self, categorizer):
        assert categorizer.categorize("CHITATO SAPI PANGGANG") == "Cemilan"

    def test_kebutuhan_rumah(self, categorizer):
        assert categorizer.categorize("SABUN MANDI LIFEBUOY") == "Kebutuhan Rumah"

    def test_kesehatan(self, categorizer):
        assert categorizer.categorize("PARACETAMOL 500MG") == "Kesehatan"

    def test_tagihan(self, categorizer):
        assert categorizer.categorize("PULSA XL 10000") == "Tagihan"

    def test_transportasi(self, categorizer):
        assert categorizer.categorize("BENSIN PERTALITE") == "Transportasi"

    def test_lainnya_default(self, categorizer):
        assert categorizer.categorize("BUKU TULIS SIDU") == "Lainnya"
        assert categorizer.categorize("") == "Lainnya"
        assert categorizer.categorize(None) == "Lainnya"

    def test_categorize_items_inplace(self, categorizer):
        items = [{"item_name": "KOPI KAPAL API"}, {"item_name": "ROTI TAWAR"}]
        result = categorizer.categorize_items(items)
        assert result[0]["category"] == "Minuman"
        assert result[1]["category"] == "Makanan"
