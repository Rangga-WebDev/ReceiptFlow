"""Unit test untuk ``money_utils``: clean_money & format_rupiah."""

from receiptflow.utils.money_utils import clean_money, format_rupiah


class TestCleanMoney:
    def test_basic_formats(self):
        assert clean_money("Rp 12.000") == 12000
        assert clean_money("12.000") == 12000
        assert clean_money("12,000") == 12000
        assert clean_money("3.500") == 3500
        assert clean_money("1.234.567") == 1234567

    def test_ocr_letter_errors(self):
        # Huruf O/I/l yang terbaca sebagai angka.
        assert clean_money("12.OOO") == 12000
        assert clean_money("I2.5OO") == 12500
        assert clean_money("Rp l0.000") == 10000

    def test_numeric_inputs(self):
        assert clean_money(15000) == 15000
        assert clean_money(15000.0) == 15000
        assert clean_money(0) == 0

    def test_invalid_inputs(self):
        assert clean_money(None) == 0
        assert clean_money("") == 0
        assert clean_money("abc") == 0
        assert clean_money(True) == 0

    def test_negative_and_decimal(self):
        assert clean_money("-5.000") == -5000
        # Desimal gaya Indonesia (koma) diabaikan untuk Rupiah.
        assert clean_money("12.000,50") == 12000


class TestFormatRupiah:
    def test_basic(self):
        assert format_rupiah(12000) == "Rp 12.000"
        assert format_rupiah(0) == "Rp 0"
        assert format_rupiah(1234567) == "Rp 1.234.567"

    def test_negative(self):
        assert format_rupiah(-5000) == "-Rp 5.000"

    def test_string_input(self):
        assert format_rupiah("Rp 7.500") == "Rp 7.500"

    def test_roundtrip(self):
        assert clean_money(format_rupiah(98765)) == 98765
