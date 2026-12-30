"""Parsing, invoice validation and the Slovak checks."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from lxml import etree
from mcp_einvoicing_core.exceptions import ValidationError

from mcp_elektronicka_faktura_sk.models.invoice import SKInvoice
from mcp_elektronicka_faktura_sk.parser import NS
from mcp_elektronicka_faktura_sk.tools.build import sk__build_invoice
from mcp_elektronicka_faktura_sk.tools.parse import sk__parse_invoice
from mcp_elektronicka_faktura_sk.tools.validate import sk__validate_invoice
from mcp_elektronicka_faktura_sk.validators.sk_profile import SKProfile, run_sk_checks
from tests.conftest import needs_bis, payload

Make = Callable[..., SKInvoice]


@pytest.fixture
def xml(make: Make) -> str:
    return sk__build_invoice(make()).xml


def without(xml: str, *paths: str) -> str:
    root = etree.fromstring(xml.encode())
    for path in paths:
        found = root.findall(path, NS)
        assert found, path
        for node in found:
            node.getparent().remove(node)
    return etree.tostring(root).decode()


def test_company_number_is_not_read_as_vat_number(make: Make) -> None:
    buyer = payload()["buyer"] | {"vat_id": None}
    name = f"<cbc:RegistrationName>{buyer['name']}</cbc:RegistrationName>"
    xml = sk__build_invoice(make(buyer=buyer)).xml.replace(
        name, name + '<cbc:CompanyID schemeID="0158">12345678</cbc:CompanyID>'
    )
    parsed = sk__parse_invoice(xml)
    assert parsed.invoice.buyer.vat_id is None
    assert parsed.invoice.buyer.company_id == "12345678"
    assert parsed.buyer_legal_id is not None
    assert (parsed.buyer_legal_id.value, parsed.buyer_legal_id.scheme) == ("12345678", "0158")


def test_attachment_is_not_read_as_project(xml: str) -> None:
    doc = "<cac:AdditionalDocumentReference><cbc:ID>A1</cbc:ID></cac:AdditionalDocumentReference>"
    marker = "<cac:AccountingSupplierParty>"
    assert sk__parse_invoice(xml.replace(marker, doc + marker)).invoice.project_reference is None
    ref = "<cac:ProjectReference><cbc:ID>P1</cbc:ID></cac:ProjectReference>"
    assert sk__parse_invoice(xml.replace(marker, ref + marker)).invoice.project_reference == "P1"


@pytest.mark.parametrize("tool", [sk__parse_invoice, sk__validate_invoice])
@pytest.mark.parametrize(
    ("bad", "message"),
    [
        ("<Invoice", "Not readable XML"),
        ("", "Not readable XML"),
        ("<Invoice/>", "root element"),
        ('<!DOCTYPE a [<!ENTITY x SYSTEM "file:///etc/hosts">]><a>&x;</a>', "document type"),
    ],
)
def test_bad_xml_is_rejected(tool: Callable[[str], object], bad: str, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        tool(bad)


def test_missing_issue_date_is_not_invented(xml: str) -> None:
    with pytest.raises(ValidationError, match="cbc:IssueDate"):
        sk__parse_invoice(without(xml, "cbc:IssueDate"))


def test_unsupported_type_code_is_rejected(xml: str) -> None:
    changed = xml.replace(">380<", ">326<")
    with pytest.raises(ValidationError, match="invoice_type_code"):
        sk__parse_invoice(changed)


def test_slovak_findings_never_change_the_result(xml: str) -> None:
    # The base rules do not require an address line; the Slovak checks report it.
    changed = without(xml, "cac:AccountingCustomerParty//cbc:CityName")
    result = sk__validate_invoice(changed)
    assert "SK-R-006" in {f.rule_id for f in result.slovak_findings}
    assert result.valid is True


def test_profile_severity_and_optional_checks(xml: str) -> None:
    root = etree.fromstring(
        without(xml, "cac:AccountingSupplierParty//cbc:CityName", "cbc:DueDate").encode()
    )
    for node in root.findall("cac:PaymentMeans/cbc:PaymentDueDate", NS):
        node.getparent().remove(node)
    assert [f.rule_id for f in run_sk_checks(root)] == ["SK-R-003"]
    strict = SKProfile(severity="error", check_tax_point_date=True, check_due_date=True)
    found = {f.rule_id: f.severity for f in run_sk_checks(root, strict)}
    assert found == {"SK-R-003": "error", "SK-TAX-POINT-DATE": "notice", "SK-DUE-DATE": "notice"}


def test_supply_date_and_credit_note_notices(make: Make) -> None:
    built = sk__build_invoice(
        make(invoice_type_code="381", preceding_invoice_reference=None, delivery_date=None)
    )
    assert {f.rule_id for f in built.validation.slovak_findings} == {
        "SK-CREDIT-NOTE-REFERENCE",
        "SK-SUPPLY-DATE",
    }


SELLER = "cac:AccountingSupplierParty/cac:Party"
BUYER = "cac:AccountingCustomerParty/cac:Party"
CASES: dict[str, tuple[str, ...]] = {
    "complete": (),
    "no reference": ("cac:BillingReference",),
    "no reference, no VAT numbers": (
        "cac:BillingReference",
        f"{SELLER}/cac:PartyTaxScheme",
        f"{BUYER}/cac:PartyTaxScheme",
    ),
    **{
        f"{party} without {tag}": (f"{party}/cac:PostalAddress/cbc:{tag}",)
        for party in (SELLER, BUYER)
        for tag in ("StreetName", "CityName", "PostalZone")
    },
}


@needs_bis
@pytest.mark.usefixtures("bis")
@pytest.mark.parametrize("buyer_country", ["SK", "CZ", "sk"])
@pytest.mark.parametrize("vat_prefix", ["SK", "CZ"])
@pytest.mark.parametrize("code", ["380", "381", "384"])
@pytest.mark.parametrize("case", CASES)
def test_same_result_as_the_published_slovak_rules(
    make: Make, case: str, code: str, vat_prefix: str, buyer_country: str
) -> None:
    xml = without(
        sk__build_invoice(make(invoice_type_code=code, preceding_invoice_reference="1")).xml,
        *CASES[case],
    )
    head, tail = xml.split("<cac:AccountingCustomerParty>")
    tail = tail.replace("SK2120202021", f"{vat_prefix}2120202021", 1).replace(
        ">SK</cbc:IdentificationCode>", f">{buyer_country}</cbc:IdentificationCode>", 1
    )
    result = sk__validate_invoice(f"{head}<cac:AccountingCustomerParty>{tail}")
    peppol = result.checks[1]
    published = {m.rule_id for m in peppol.warnings + peppol.errors if m.rule_id[:4] == "SK-R"}
    assert {f.rule_id for f in result.slovak_findings if f.rule_id[:4] == "SK-R"} == published
