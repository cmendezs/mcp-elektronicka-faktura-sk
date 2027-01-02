"""Shared fixtures. All names and numbers are invented test data."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from mcp_elektronicka_faktura_sk.models.invoice import SKInvoice

ROOT = Path(__file__).resolve().parents[1]
UBL_DIR = ROOT / "tests" / "fixtures" / "ubl-2.1"
# Not in the repository: OpenPeppol files may not be redistributed.
TDD_DIR = Path(os.environ.get("SK_TDD_ARTEFACTS_DIR") or "tdd-not-set")
BIS_DIR = os.environ.get("PEPPOL_BIS_ARTEFACTS_DIR", "")

needs_bis = pytest.mark.skipif(not BIS_DIR, reason="PEPPOL_BIS_ARTEFACTS_DIR is not set")
needs_tdd = pytest.mark.skipif(not TDD_DIR.is_dir(), reason="SK_TDD_ARTEFACTS_DIR is not set")


@pytest.fixture(autouse=True)
def _environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start each test with the schemas only, whatever the shell sets."""
    monkeypatch.setenv("UBL_21_XSD_DIR", str(UBL_DIR))
    monkeypatch.delenv("PEPPOL_BIS_ARTEFACTS_DIR", raising=False)
    monkeypatch.delenv("SK_TDD_ARTEFACTS_DIR", raising=False)


@pytest.fixture
def bis(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PEPPOL_BIS_ARTEFACTS_DIR", BIS_DIR)


def payload(**changes: Any) -> dict[str, Any]:
    address = {
        "line_one": "Hlavná 1",
        "city": "Bratislava",
        "postcode": "811 01",
        "country_code": "SK",
    }
    data: dict[str, Any] = {
        "invoice_number": "2027/001",
        "invoice_date": "2027-01-05",
        "delivery_date": "2027-01-04",
        "due_date": "2027-01-19",
        "buyer_reference": "PO-1",
        "seller": {
            "name": "Predajca s. r. o.",
            "address": address,
            "vat_id": "SK2020202020",
            "electronic_address": "2020202020",
            "electronic_address_scheme": "0245",
        },
        "buyer": {
            "name": "Kupujúci a. s.",
            "address": address,
            "vat_id": "SK2120202021",
            "electronic_address": "2120202021",
            "electronic_address_scheme": "0245",
        },
        "sum_of_line_net_amounts": "150.00",
        "tax_exclusive_amount": "150.00",
        "tax_total": "32.50",
        "tax_inclusive_amount": "182.50",
        "amount_due": "182.50",
        "tax_lines": [
            {"category": "S", "rate": "23", "taxable_amount": "100", "tax_amount": "23"},
            {"category": "S", "rate": "19", "taxable_amount": "50", "tax_amount": "9.50"},
        ],
        "payment_means": {"type_code": "30", "iban": "SK3112000000198742637541"},
        "line_items": [
            {
                "line_id": "1",
                "name": "Služba",
                "quantity": "2",
                "unit_code": "HUR",
                "unit_price": "50",
                "line_net_amount": "100",
                "tax_category": "S",
                "tax_rate": "23",
            },
            {
                "line_id": "2",
                "name": "Tovar",
                "quantity": "4000",
                "unit_code": "C62",
                "unit_price": "12.50",
                "unit_price_base_quantity": "1000",
                "line_net_amount": "50",
                "tax_category": "S",
                "tax_rate": "19",
            },
        ],
    }
    code = changes.get("invoice_type_code", "380")
    if code != "380":
        data["preceding_invoice_reference"] = "2026/900"
    if code == "381":
        data["due_date"] = None
        data["payment_terms"] = "14 dní"
    return data | changes


@pytest.fixture
def make() -> Callable[..., SKInvoice]:
    return lambda **changes: SKInvoice.model_validate(payload(**changes))


# Not a rule set: a stylesheet that reports no finding, to stand in for the Peppol rules.
_NO_FINDING_XSLT = """<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="2.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:svrl="http://purl.oclc.org/dsdl/svrl">
  <xsl:template match="/">
    <svrl:schematron-output><svrl:fired-rule context="/"/></svrl:schematron-output>
  </xsl:template>
</xsl:stylesheet>
"""


@pytest.fixture
def stub_bis(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A rule folder that stands in for the Peppol rules and always passes."""
    folder = tmp_path / "stub-bis"
    folder.mkdir()
    (folder / "PEPPOL-EN16931-UBL.xslt").write_text(_NO_FINDING_XSLT, encoding="utf-8")
    (folder / "release.json").write_text('{"version": "3.1.0"}', encoding="utf-8")
    monkeypatch.setenv("PEPPOL_BIS_ARTEFACTS_DIR", str(folder))
