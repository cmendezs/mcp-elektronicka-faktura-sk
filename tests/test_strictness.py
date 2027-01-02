"""Nothing is reported ready or valid after a check was skipped or input was lost."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastmcp import Client
from pydantic import ValidationError

from mcp_elektronicka_faktura_sk.models.invoice import SKInvoice
from mcp_elektronicka_faktura_sk.server import mcp
from mcp_elektronicka_faktura_sk.tools.build import sk__build_invoice
from mcp_elektronicka_faktura_sk.tools.parse import sk__parse_invoice
from mcp_elektronicka_faktura_sk.tools.validate import sk__validate_invoice
from tests.conftest import payload

Make = Callable[..., SKInvoice]


def test_not_ready_without_the_peppol_rules(make: Make) -> None:
    built = sk__build_invoice(make())
    assert built.validation.valid is True
    assert built.ready_for_provider is False
    assert "PEPPOL_BIS_ARTEFACTS_DIR" in (built.validation.warning or "")


@pytest.mark.usefixtures("stub_bis")
def test_ready_when_every_check_ran(make: Make) -> None:
    built = sk__build_invoice(make())
    assert built.ready_for_provider is True
    assert built.validation.warning is None


@pytest.mark.usefixtures("stub_bis")
def test_not_valid_without_the_schema(make: Make, monkeypatch: pytest.MonkeyPatch) -> None:
    xml = sk__build_invoice(make()).xml
    broken = xml.replace("<cbc:IssueDate>", "<cbc:Bogus>1</cbc:Bogus><cbc:IssueDate>")
    assert sk__validate_invoice(broken).valid is False

    monkeypatch.delenv("UBL_21_XSD_DIR")
    result = sk__validate_invoice(broken)
    assert result.valid is None
    assert "UBL_21_XSD_DIR" in (result.warning or "")
    built = sk__build_invoice(make())
    assert built.validation.valid is None
    assert built.ready_for_provider is False


def _with(path: str, **extra: Any) -> dict[str, Any]:
    data = payload(
        allowances_charges=[
            {"is_charge": False, "amount": "0", "tax_category": "S", "tax_rate": "23"}
        ]
    )
    node: Any = data
    for step in path.split(".") if path else []:
        node = node[int(step)] if step.isdigit() else node[step]
    node.update(extra)
    return data


@pytest.mark.parametrize(
    "path",
    [
        "",
        "seller",
        "buyer.address",
        "payment_means",
        "tax_lines.0",
        "line_items.0",
        "allowances_charges.0",
    ],
)
def test_unknown_input_is_refused(path: str) -> None:
    with pytest.raises(ValidationError, match="surprise"):
        SKInvoice.model_validate(_with(path, surprise="x"))


def test_unknown_input_is_refused_in_identifiers_and_line_allowances() -> None:
    seller = payload()["seller"] | {"identifiers": [{"id": "1", "surprise": "x"}]}
    allowance = {"is_charge": False, "amount": "0", "tax_category": "S", "tax_rate": "23"}
    line = payload()["line_items"][0] | {"line_allowances": [allowance | {"surprise": "x"}]}
    for changes in ({"seller": seller}, {"line_items": [line]}):
        with pytest.raises(ValidationError, match="surprise"):
            SKInvoice.model_validate(payload(**changes))


async def test_unknown_input_is_refused_through_a_client() -> None:
    async with Client(mcp.mcp) as client:
        result = await client.call_tool(
            "sk__build_invoice",
            {"invoice": payload(tax_representative={"name": "Zástupca"})},
            raise_on_error=False,
        )
    assert result.is_error
    assert "tax_representative" in result.content[0].text


def _line(**changes: Any) -> dict[str, Any]:
    return {"line_items": [payload()["line_items"][0] | changes, payload()["line_items"][1]]}


@pytest.mark.parametrize(
    ("changes", "fragment"),
    [
        (
            {
                "seller": payload()["seller"]
                | {"company_id": "12345678", "legal_registration_id": "87654321"}
            },
            "seller.company_id",
        ),
        ({"preceding_invoice_date": "2026-12-12"}, "preceding_invoice_date"),
        (_line(standard_article_id_scheme="0160"), "standard_article_id_scheme"),
        ({"payment_means": {"type_code": "1", "account_name": "A"}}, "account_name"),
        ({"payment_means": {"type_code": "1", "bic": "GIBASKBX"}}, "bic"),
        (_line(tax_category="O"), "category O"),
    ],
)
def test_input_that_would_be_left_out_is_refused(
    make: Make, changes: dict[str, Any], fragment: str
) -> None:
    with pytest.raises(Exception, match="Not built") as caught:
        sk__build_invoice(make(**changes))
    assert fragment in str(caught.value)


def _before(xml: str, marker: str, added: str) -> str:
    assert marker in xml
    return xml.replace(marker, added + marker, 1)


SUPPLIER = "<cac:AccountingSupplierParty>"


@pytest.mark.parametrize(
    ("marker", "added", "path"),
    [
        (
            "<cbc:DocumentCurrencyCode>",
            "<cbc:TaxPointDate>2027-01-03</cbc:TaxPointDate>",
            "Invoice/TaxPointDate",
        ),
        (
            "<cac:Delivery>",
            "<cac:PayeeParty><cac:PartyName><cbc:Name>F</cbc:Name></cac:PartyName>"
            "</cac:PayeeParty>",
            "Invoice/PayeeParty/PartyName/Name",
        ),
        (
            SUPPLIER,
            "<cac:BillingReference><cac:InvoiceDocumentReference><cbc:ID>A-1</cbc:ID>"
            "</cac:InvoiceDocumentReference></cac:BillingReference>"
            "<cac:BillingReference><cac:InvoiceDocumentReference><cbc:ID>A-2</cbc:ID>"
            "</cac:InvoiceDocumentReference></cac:BillingReference>",
            "Invoice/BillingReference/InvoiceDocumentReference/ID",
        ),
        (
            "<cac:Item>",
            "<cac:InvoicePeriod><cbc:EndDate>2026-12-31</cbc:EndDate></cac:InvoicePeriod>",
            "Invoice/InvoiceLine/InvoicePeriod/EndDate",
        ),
    ],
)
def test_unread_elements_are_named(make: Make, marker: str, added: str, path: str) -> None:
    xml = sk__build_invoice(make()).xml
    assert path in sk__parse_invoice(_before(xml, marker, added)).unread_elements


@pytest.mark.parametrize("code", ["380", "381", "384"])
def test_nothing_is_unread_in_an_own_invoice(make: Make, code: str) -> None:
    built = sk__build_invoice(make(invoice_type_code=code, project_reference="P1"))
    assert sk__parse_invoice(built.xml).unread_elements == []
