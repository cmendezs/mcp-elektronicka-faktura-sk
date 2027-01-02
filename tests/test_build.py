"""Building, handover and refusals."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_einvoicing_core.exceptions import DocumentGenerationError
from pydantic import ValidationError

from mcp_elektronicka_faktura_sk.models.invoice import SKInvoice
from mcp_elektronicka_faktura_sk.parser import NS, text
from mcp_elektronicka_faktura_sk.tools.build import sk__build_invoice
from mcp_elektronicka_faktura_sk.tools.parse import sk__parse_invoice
from mcp_elektronicka_faktura_sk.validators import rulesets
from tests.conftest import needs_bis, payload

Make = Callable[..., SKInvoice]
CODES = ["380", "381", "384"]


@pytest.mark.parametrize("code", CODES)
def test_round_trip_passes_schema_and_base_rules(make: Make, code: str) -> None:
    built = sk__build_invoice(make(invoice_type_code=code))
    runs = {c.name: c for c in built.validation.checks}
    assert runs["ubl-2.1-xsd"].passed, runs["ubl-2.1-xsd"].errors
    assert runs["en16931-base"].passed, runs["en16931-base"].errors
    assert built.validation.valid is True
    assert not built.ready_for_provider
    assert built.peppol_rules_checked is None
    assert built.validation.scope == "en16931-base-only"
    assert built.validation.warning

    again = sk__build_invoice(sk__parse_invoice(built.xml).invoice)
    assert again.xml == built.xml


@needs_bis
@pytest.mark.usefixtures("bis")
@pytest.mark.parametrize("code", CODES)
def test_passes_the_peppol_rules(make: Make, code: str) -> None:
    built = sk__build_invoice(make(invoice_type_code=code))
    assert built.ready_for_provider, built.validation.checks
    assert built.peppol_rules_checked == "3.1.0"
    assert built.validation.scope == "en16931-base+peppol-bis-3.1.0"


def test_handover_data(make: Make) -> None:
    built = sk__build_invoice(make())
    assert built.file_name == "380_2027_001.xml"
    assert built.xml_sha256 == hashlib.sha256(built.xml.encode()).hexdigest()
    assert built.sender_peppol_id == "0245:2020202020"
    assert built.receiver_peppol_id == "0245:2120202021"
    assert built.routing_warnings == []


def test_not_ready_when_totals_are_wrong(make: Make) -> None:
    built = sk__build_invoice(make(amount_due="1"))
    assert not built.ready_for_provider
    assert built.validation.valid is False


def test_not_ready_when_the_base_rules_cannot_run(
    make: Make, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken() -> Any:
        raise ImportError("saxonche is missing")

    monkeypatch.setattr(rulesets, "load_cen", broken)
    built = sk__build_invoice(make())
    assert built.validation.valid is None
    assert not built.ready_for_provider


def _line(**changes: Any) -> dict[str, Any]:
    line = payload()["line_items"][0] | changes
    return {"line_items": [line, payload()["line_items"][1]]}


@pytest.mark.parametrize(
    ("changes", "fragment"),
    [
        ({"tax_total": "32.501"}, "tax_total"),
        ({"currency_code": "CZK"}, "other than EUR"),
        ({"currency_code": "CZK", "vat_accounting_currency_code": "EUR"}, "other than EUR"),
        (
            {
                "currency_code": "CZK",
                "vat_accounting_currency_code": "PLN",
                "tax_total_in_accounting_currency": "1",
            },
            "other than EUR",
        ),
        ({"vat_accounting_currency_code": "EUR"}, "only for invoices in another currency"),
        (
            {
                "buyer": payload()["buyer"]
                | {"address": payload()["buyer"]["address"] | {"city": " "}}
            },
            "buyer.address",
        ),
    ],
)
def test_refuses_what_would_be_written_wrongly(
    make: Make, changes: dict[str, Any], fragment: str
) -> None:
    with pytest.raises(DocumentGenerationError, match="Not built") as caught:
        sk__build_invoice(make(**changes))
    assert fragment in str(caught.value)


def _without_vat_ids() -> dict[str, Any]:
    return {
        role: payload()[role] | {"vat_id": None, "company_id": number}
        for role, number in (("seller", "12345678"), ("buyer", "87654321"))
    }


def _outside_vat() -> dict[str, Any]:
    lines = [line | {"tax_category": "O", "tax_rate": "0"} for line in payload()["line_items"]]
    return _without_vat_ids() | {
        "line_items": lines,
        "tax_lines": [
            {
                "category": "O",
                "rate": "0",
                "taxable_amount": "150",
                "tax_amount": "0",
                "exemption_reason": "Mimo predmetu dane",
            }
        ],
        "tax_total": "0",
        "tax_inclusive_amount": "150",
        "amount_due": "150",
    }


PRICE = "cac:InvoiceLine/cac:Price/cbc:PriceAmount"
DIRECT_DEBIT = {
    "type_code": "59",
    "mandate_reference": "M1",
    "creditor_id": "SK1",
    "debited_account_id": "SK9611000000002918599669",
}
WRITTEN: dict[str, tuple[dict[str, Any], str, str]] = {
    "small price": (_line(unit_price="0.0125", quantity="8000"), PRICE, "0.0125"),
    "credit note due date": (
        {"invoice_type_code": "381", "due_date": "2027-01-19"},
        "cac:PaymentMeans/cbc:PaymentDueDate",
        "2027-01-19",
    ),
    "other currency": (
        {
            "currency_code": "CZK",
            "vat_accounting_currency_code": "EUR",
            "tax_total_in_accounting_currency": "1.30",
        },
        "cac:TaxTotal/cbc:TaxAmount[@currencyID='EUR']",
        "1.30",
    ),
    "outside VAT": (
        _outside_vat(),
        "cac:AccountingSupplierParty/cac:Party/cac:PartyLegalEntity/cbc:CompanyID",
        "12345678",
    ),
    "project": ({"project_reference": "P1"}, "cac:ProjectReference/cbc:ID", "P1"),
    "project on a credit note": (
        {"invoice_type_code": "381", "project_reference": "P1"},
        "cac:AdditionalDocumentReference/cbc:ID",
        "P1",
    ),
    "direct debit": (
        {"payment_means": DIRECT_DEBIT},
        "cac:AccountingSupplierParty/cac:Party/cac:PartyIdentification/cbc:ID[@schemeID='SEPA']",
        "SK1",
    ),
}


def _check_written(make: Make, case: str, *, ready: bool) -> None:
    changes, path, value = WRITTEN[case]
    built = sk__build_invoice(make(**changes))
    for check in built.validation.checks:
        assert check.passed is not False, (check.name, check.errors)
    assert built.validation.checks[2].passed
    assert built.validation.valid is True
    assert built.ready_for_provider is ready
    assert text(etree.fromstring(built.xml.encode()), path) == value
    again = sk__build_invoice(sk__parse_invoice(built.xml).invoice)
    assert again.xml == built.xml


@pytest.mark.parametrize("case", WRITTEN)
def test_special_content_is_written_and_read_back(make: Make, case: str) -> None:
    _check_written(make, case, ready=False)


@needs_bis
@pytest.mark.usefixtures("bis")
@pytest.mark.parametrize("case", WRITTEN)
def test_special_content_passes_the_peppol_rules(make: Make, case: str) -> None:
    _check_written(make, case, ready=True)


def test_no_rate_outside_vat(make: Make) -> None:
    root = etree.fromstring(sk__build_invoice(make(**_outside_vat())).xml.encode())
    assert root.find(".//cbc:Percent", NS) is None


def test_outside_vat_without_a_company_number_is_not_ready(make: Make) -> None:
    seller = payload()["seller"] | {"vat_id": None}
    built = sk__build_invoice(make(**_outside_vat() | {"seller": seller}))
    assert not built.ready_for_provider


def test_corrected_invoice_needs_two_slovak_parties() -> None:
    foreign = payload()["buyer"] | {"vat_id": "CZ12345678"}
    with pytest.raises(ValidationError, match="P0112"):
        SKInvoice.model_validate(payload(invoice_type_code="384", buyer=foreign))


@pytest.mark.parametrize("field", ["electronic_address", "electronic_address_scheme"])
@pytest.mark.parametrize("party", ["seller", "buyer"])
def test_peppol_address_is_required(party: str, field: str) -> None:
    incomplete = {k: v for k, v in payload()[party].items() if k != field}
    with pytest.raises(ValidationError, match=field):
        SKInvoice.model_validate(payload(**{party: incomplete}))


def test_buyer_without_vat_number_is_accepted(make: Make) -> None:
    built = sk__build_invoice(make(buyer=payload()["buyer"] | {"vat_id": None}))
    assert built.validation.valid is True
    findings = {f.rule_id: f.severity for f in built.validation.slovak_findings}
    assert findings == {"SK-BUYER-VAT": "notice"}


@pytest.mark.parametrize(
    ("scheme", "address", "fragment"),
    [("9950", "SK2020202020", "does not use scheme 0245"), ("0245", "SK2020202020", "ten digits")],
)
def test_routing_problems_warn_only(make: Make, scheme: str, address: str, fragment: str) -> None:
    seller = payload()["seller"] | {
        "electronic_address_scheme": scheme,
        "electronic_address": address,
    }
    built = sk__build_invoice(make(seller=seller))
    assert built.validation.valid is True
    assert [w.party for w in built.routing_warnings] == ["seller"]
    assert fragment in built.routing_warnings[0].message


def test_missing_rule_folder_is_reported(
    make: Make, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PEPPOL_BIS_ARTEFACTS_DIR", str(tmp_path))
    built = sk__build_invoice(make())
    assert built.peppol_rules_checked is None
    assert "missing" in (built.validation.checks[1].reason or "")


@pytest.mark.parametrize("content", [b"garbage", b"<stylesheet/>"], ids=["unreadable", "no-svrl"])
def test_unusable_stylesheet_is_never_a_pass(
    make: Make, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, content: bytes
) -> None:
    (tmp_path / "PEPPOL-EN16931-UBL.xslt").write_bytes(content)
    (tmp_path / "release.json").write_text('{"version": "3.1.0"}', encoding="utf-8")
    monkeypatch.setenv("PEPPOL_BIS_ARTEFACTS_DIR", str(tmp_path))
    built = sk__build_invoice(make())
    assert built.peppol_rules_checked is None
    assert built.validation.checks[1].engine == "unavailable"
