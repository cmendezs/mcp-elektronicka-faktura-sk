"""Build a Peppol BIS invoice and hand it over for any certified provider."""

from __future__ import annotations

import re
from collections.abc import Iterator
from decimal import Decimal

from mcp_einvoicing_core.en16931 import EN16931Party
from mcp_einvoicing_core.exceptions import DocumentGenerationError
from mcp_einvoicing_core.wire_formats import EN16931UBLSerializer
from pydantic import BaseModel

from mcp_elektronicka_faktura_sk.models.invoice import SKInvoice
from mcp_elektronicka_faktura_sk.transport.participant import RoutingWarning, check_participant
from mcp_elektronicka_faktura_sk.validators.documents import InvoiceValidation, validate_invoice

# Written in full by the serializer. Every other number is an amount, written with two decimals.
_UNROUNDED = {
    "quantity",
    "unit_price",
    "unit_price_base_quantity",
    "rate",
    "tax_rate",
    "percentage",
}


class SKUBLSerializer(EN16931UBLSerializer):
    """Adds the company number (IČO) of each party."""

    def _get_party_legal_entity_company_id(
        self, party: EN16931Party
    ) -> tuple[str, str | None] | None:
        company_id = getattr(party, "company_id", None)
        return (company_id, None) if company_id else None


class BuiltInvoice(BaseModel):
    """Finished XML and what a provider needs to route it. The XML is the record to archive."""

    xml: str
    file_name: str
    xml_sha256: str
    sender_peppol_id: str
    receiver_peppol_id: str
    ready_for_provider: bool
    peppol_rules_checked: str | None
    validation: InvoiceValidation
    routing_warnings: list[RoutingWarning]
    next_step: str = (
        "Archive this exact XML and hand it to your certified delivery service provider. "
        "Nothing was sent."
    )


def _too_precise(value: object, path: str = "") -> Iterator[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            if key not in _UNROUNDED:
                yield from _too_precise(item, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _too_precise(item, f"{path}[{index}]")
    elif isinstance(value, Decimal) and value != round(value, 2):
        yield path


def unsupported(invoice: SKInvoice) -> list[str]:
    """Reasons why this invoice would be written wrongly or without required content."""
    reasons = []
    if fields := list(_too_precise(invoice.model_dump())):
        reasons.append(
            f"More than two decimals in {', '.join(fields)}: amounts have at most two, so the "
            "value would be rounded in the XML."
        )
    foreign = invoice.currency_code != "EUR"
    in_eur = invoice.tax_total_in_accounting_currency
    if foreign and (invoice.vat_accounting_currency_code != "EUR" or in_eur is None):
        reasons.append(
            "currency_code other than EUR: § 74(1)(i) of the VAT Act requires the VAT total in "
            "EUR. Set vat_accounting_currency_code to EUR and tax_total_in_accounting_currency."
        )
    if not foreign and (invoice.vat_accounting_currency_code or in_eur is not None):
        reasons.append(
            "vat_accounting_currency_code and tax_total_in_accounting_currency are only for "
            "invoices in another currency than EUR."
        )
    for role, party in (("seller", invoice.seller), ("buyer", invoice.buyer)):
        address = party.address
        if not all(s.strip() for s in (address.line_one, address.city, address.postcode)):
            reasons.append(f"{role}.address: line_one, city and postcode must not be blank.")
    return reasons


def sk__build_invoice(invoice: SKInvoice) -> BuiltInvoice:
    """Build Peppol BIS Billing 3 UBL for type code 380, 381 or 384, and validate it.

    State the Peppol participant ID, its scheme and the VAT number of each party separately:
    nothing is guessed. All totals are inputs and are checked, not calculated.

    ready_for_provider is true only when the EN 16931 base rules ran and passed, and no other
    installed rule set failed. peppol_rules_checked names the Peppol release that ran, or is
    null when the Peppol rules were not checked.

    An invoice in another currency also needs the VAT total in EUR. VAT category O needs the
    seller's company_id and no VAT numbers. Refuses amounts with more than two decimals.
    This tool sends nothing.
    """
    if reasons := unsupported(invoice):
        raise DocumentGenerationError("Not built. " + " ".join(reasons))
    data = SKUBLSerializer().serialize(invoice)
    validation = validate_invoice(data)
    bis = next(c for c in validation.checks if c.name == "peppol-bis-billing")
    number = re.sub(r"[^A-Za-z0-9-]+", "_", invoice.invoice_number).strip("_") or "invoice"
    return BuiltInvoice(
        xml=data.decode("utf-8"),
        file_name=f"{invoice.invoice_type_code}_{number}.xml",
        xml_sha256=validation.xml_sha256,
        sender_peppol_id=invoice.seller.peppol_id,
        receiver_peppol_id=invoice.buyer.peppol_id,
        ready_for_provider=validation.valid is True,
        peppol_rules_checked=bis.version if bis.engine == "run" else None,
        validation=validation,
        routing_warnings=[
            *check_participant("seller", invoice.seller),
            *check_participant("buyer", invoice.buyer),
        ],
    )
