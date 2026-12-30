"""Slovak content checks, run on the XML. They advise and never change a pass or fail.

SK-R-001 to SK-R-007 follow the published Peppol BIS Billing 3.1.0 rules of the same name, so
they also run when the official rule files are not installed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from lxml import etree
from pydantic import BaseModel

from mcp_elektronicka_faktura_sk.parser import NS, text

Severity = Literal["warning", "error"]


@dataclass(frozen=True)
class SKProfile:
    """Which checks run, and how the SK-R findings are labelled."""

    severity: Severity = "warning"
    # Off: no supplied source requires BT-7 or BT-9.
    check_tax_point_date: bool = False
    check_due_date: bool = False


DEFAULT_PROFILE = SKProfile()


class SKFinding(BaseModel):
    rule_id: str
    severity: Literal["notice", "warning", "error"]
    message: str
    source: str


_SELLER = "cac:AccountingSupplierParty/cac:Party"
_BUYER = "cac:AccountingCustomerParty/cac:Party"
_COUNTRY = "cac:PostalAddress/cac:Country/cbc:IdentificationCode"
_ADDRESS_RULES = (
    ("SK-R-002", _SELLER, "StreetName", "Seller street name (BT-35)"),
    ("SK-R-003", _SELLER, "CityName", "Seller city (BT-37)"),
    ("SK-R-004", _SELLER, "PostalZone", "Seller postal code (BT-38)"),
    ("SK-R-005", _BUYER, "StreetName", "Buyer street name (BT-50)"),
    ("SK-R-006", _BUYER, "CityName", "Buyer city (BT-52)"),
    ("SK-R-007", _BUYER, "PostalZone", "Buyer postal code (BT-53)"),
)
_BIS = "Peppol BIS Billing 3.1.0"


def _vat_prefix(root: etree._Element, party: str) -> str | None:
    """VAT prefix of the first scheme that has one, as the published rules read it."""
    for scheme in root.iterfind(f"{party}/cac:PartyTaxScheme", NS):
        if any(i.text == "VAT" for i in scheme.iterfind("cac:TaxScheme/cbc:ID", NS)):
            company_id = scheme.find("cbc:CompanyID", NS)
            prefix = (company_id.text or "")[:2] if company_id is not None else ""
            return prefix.strip().upper() or None
    return None


def _postal_country(root: etree._Element, party: str) -> str:
    return (text(root, f"{party}/{_COUNTRY}") or "").upper()


def run_sk_checks(root: etree._Element, profile: SKProfile = DEFAULT_PROFILE) -> list[SKFinding]:
    """Return the Slovak findings for a UBL Invoice or CreditNote root."""
    findings: list[SKFinding] = []

    def bis(rule_id: str, message: str) -> None:
        findings.append(
            SKFinding(rule_id=rule_id, severity=profile.severity, message=message, source=_BIS)
        )

    def notice(rule_id: str, message: str, source: str) -> None:
        findings.append(
            SKFinding(rule_id=rule_id, severity="notice", message=message, source=source)
        )

    seller = (
        _vat_prefix(root, _SELLER)
        or _vat_prefix(root, "cac:TaxRepresentativeParty")
        or _postal_country(root, _SELLER)
    )
    buyer = _vat_prefix(root, _BUYER) or _postal_country(root, _BUYER)
    has_reference = root.find("cac:BillingReference", NS) is not None
    is_credit_note = etree.QName(root).localname == "CreditNote"

    if seller == buyer == "SK" and text(root, "cbc:InvoiceTypeCode") == "384" and not has_reference:
        bis("SK-R-001", "A corrected invoice (384) should reference the original invoice (BG-3).")

    if _postal_country(root, _SELLER) == _postal_country(root, _BUYER) == "SK":
        for rule_id, party, tag, label in _ADDRESS_RULES:
            address = root.find(f"{party}/cac:PostalAddress", NS)
            if address is not None and address.find(f"cbc:{tag}", NS) is None:
                bis(rule_id, f"{label} shall be provided for domestic transactions.")

    if is_credit_note and not has_reference:
        notice(
            "SK-CREDIT-NOTE-REFERENCE",
            "A document that amends an e-invoice must quote the original invoice number.",
            "VAT Act 222/2004 § 85o(5)",
        )
    if (
        root.find("cac:Delivery/cbc:ActualDeliveryDate", NS) is None
        and root.find("cac:InvoicePeriod", NS) is None
    ):
        notice(
            "SK-SUPPLY-DATE",
            "No supply date. State the date of supply or payment if it differs from the issue "
            "date.",
            "VAT Act 222/2004 § 74(1)(d)",
        )
    if text(root, f"{_BUYER}/cac:PartyTaxScheme/cbc:CompanyID") is None:
        notice(
            "SK-BUYER-VAT",
            "No buyer VAT number. State it if the buyer received the supply under one.",
            "VAT Act 222/2004 § 74(1)(b)",
        )
    if profile.check_tax_point_date and root.find("cbc:TaxPointDate", NS) is None:
        notice("SK-TAX-POINT-DATE", "No VAT point date (BT-7).", "optional check")
    if (
        profile.check_due_date
        and root.find("cbc:DueDate", NS) is None
        and root.find("cac:PaymentMeans/cbc:PaymentDueDate", NS) is None
    ):
        notice("SK-DUE-DATE", "No payment due date (BT-9).", "optional check")
    return findings
