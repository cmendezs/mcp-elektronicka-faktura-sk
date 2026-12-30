"""Building, handover and refusals."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from mcp_einvoicing_core.exceptions import DocumentGenerationError
from mcp_einvoicing_core.wire_formats import EN16931UBLSerializer
from pydantic import ValidationError

from mcp_elektronicka_faktura_sk.models.invoice import SKInvoice
from mcp_elektronicka_faktura_sk.tools.build import sk__build_invoice
from mcp_elektronicka_faktura_sk.tools.parse import sk__parse_invoice
from mcp_elektronicka_faktura_sk.validators import rulesets
from mcp_elektronicka_faktura_sk.validators.documents import validate_invoice
from tests.conftest import needs_bis, payload

Make = Callable[..., SKInvoice]
CODES = ["380", "381", "384"]


@pytest.mark.parametrize("code", CODES)
def test_round_trip_passes_schema_and_base_rules(make: Make, code: str) -> None:
    built = sk__build_invoice(make(invoice_type_code=code))
    runs = {c.name: c for c in built.validation.checks}
    assert runs["ubl-2.1-xsd"].passed, runs["ubl-2.1-xsd"].errors
    assert runs["en16931-base"].passed, runs["en16931-base"].errors
    assert built.ready_for_provider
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
        (_line(unit_price="0.0125"), "line_items[0].unit_price"),
        ({"tax_total": "32.501"}, "tax_total"),
        ({"invoice_type_code": "381", "due_date": "2027-01-19"}, "due_date on a credit note"),
        ({"currency_code": "CZK"}, "other than EUR"),
        (_line(tax_category="O"), "category O"),
        ({"project_reference": "P1"}, "project_reference"),
        ({"payment_means": {"type_code": "59", "creditor_id": "SK1"}}, "creditor_id"),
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


@needs_bis
@pytest.mark.usefixtures("bis")
def test_rounded_price_is_caught_only_by_the_peppol_rules(make: Make) -> None:
    """Why small prices are refused. If this fails, the serializer was fixed: lift the refusal."""
    invoice = make(**_line(unit_price="0.0125", quantity="8000"))
    result = validate_invoice(EN16931UBLSerializer().serialize(invoice))
    base, peppol, _ = result.checks
    assert base.passed
    assert "PEPPOL-EN16931-R120" in {e.rule_id for e in peppol.errors}


def test_credit_note_due_date_still_breaks_the_schema(make: Make) -> None:
    """As above, for the due date on a credit note."""
    invoice = make(invoice_type_code="381", due_date="2027-01-19")
    schema = validate_invoice(EN16931UBLSerializer().serialize(invoice)).checks[2]
    assert schema.passed is False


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
    assert built.ready_for_provider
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
    assert built.ready_for_provider
    assert [w.party for w in built.routing_warnings] == ["seller"]
    assert fragment in built.routing_warnings[0].message


def test_missing_rule_folder_is_reported(
    make: Make, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PEPPOL_BIS_ARTEFACTS_DIR", str(tmp_path))
    built = sk__build_invoice(make())
    assert built.peppol_rules_checked is None
    assert "missing" in (built.validation.checks[1].reason or "")
