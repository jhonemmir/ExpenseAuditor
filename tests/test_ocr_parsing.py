import pytest

from app.ocr_service import (
    extract_intelligent_total,
    extract_merchant_name,
    parse_price,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("45.000", 45000.0),
        ("1.234.567", 1234567.0),
        ("1.234,56", 1234.56),
        ("47.600,00", 47600.0),
        ("12,50", 12.5),
        ("12.50", 12.5),
        ("$ 47.600", 47600.0),
        ("3.200", 3200.0),
        ("1,234.56", 1234.56),
        ("", 0.0),
        ("sin numeros", 0.0),
    ],
)
def test_parse_price(raw, expected):
    assert parse_price(raw) == pytest.approx(expected)


RECEIPT_COP = """
EXITO
NIT 890900608-3
FECHA 2026-11-27
LECHE ENTERA 4.500
ARROZ 3.200
SUBTOTAL 7.700
IVA 1.232
TOTAL A PAGAR 8.932
"""


def test_extract_total_ignores_subtotal_and_iva():
    assert extract_intelligent_total(RECEIPT_COP) == pytest.approx(8932.0)


def test_extract_total_accepts_iva_incluido():
    text = "TIENDA\nTOTAL A PAGAR $ 47.600 (IVA incluido)"
    assert extract_intelligent_total(text) == pytest.approx(47600.0)


def test_extract_total_prefers_last_total_line():
    text = "TOTAL 10.000\nPROPINA 2.000\nTOTAL A PAGAR 12.000"
    assert extract_intelligent_total(text) == pytest.approx(12000.0)


def test_extract_total_fallback_to_max_without_keywords():
    text = "TIENDA X\n4.500\n23.900\n2026"
    assert extract_intelligent_total(text) == pytest.approx(23900.0)


def test_extract_total_returns_zero_for_empty_text():
    assert extract_intelligent_total("") == 0.0


def test_known_merchant_is_detected():
    assert extract_merchant_name("D1 SUPERMERCADO\nNIT 900") == "D1"
    assert extract_merchant_name("ALMACEN OLIMPICA SAS") == "OLIMPICA"


def test_unknown_merchant_uses_first_useful_line():
    text = "TIENDA LA ESQUINA\nNIT 123456\nTOTAL 5.000"
    assert extract_merchant_name(text) == "TIENDA LA ESQUINA"
