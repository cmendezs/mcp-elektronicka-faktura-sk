"""Build a Peppol BIS invoice and hand it over for any certified provider."""

from __future__ import annotations

import re
from collections.abc import Iterator
from decimal import Decimal

from mcp_einvoicing_core.exceptions import DocumentGenerationError
from mcp_einvoicing_core.wire_formats import EN16931UBLSerializer
from pydantic import BaseModel

from mcp_elektronicka_faktura_sk.models.invoice import SKInvoice
from mcp_elektronicka_faktura_sk.transport.participant import RoutingWarning, check_participant
from mcp_elektronicka_faktura_sk.validators.documents import InvoiceValidation, validate_invoice

# Written unrounded by the serializer. Every other number is written with two decimals.
_UNROUNDED = {"quantity", "unit_price_base_quantity"}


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
    """Reasons why the shared serializer would write this invoice wrongly."""
    reasons = []
    if fields := list(_too_precise(invoice.model_dump())):
        reasons.append(
            f"More than two decimals in {', '.join(fields)}: the value would be rounded in the "
            "XML. For a small unit price, state the price for a larger unit_price_base_quantity "
            "(12.50 per 1000 instead of 0.0125)."
        )
    if invoice.invoice_type_code == "381" and invoice.due_date:
        reasons.append(
            "due_date on a credit note: the XML would break the UBL 2.1 schema. Put the date in "
            "payment_terms."
        )
    if invoice.currency_code != "EUR":
        reasons.append(
            "currency_code other than EUR: the VAT total in EUR required by § 74(1)(i) of the "
            "VAT Act cannot be written yet."
        )
    categories = [
        *(t.category for t in invoice.tax_lines),
        *(i.tax_category for i in invoice.line_items),
        *(a.tax_category for a in invoice.allowances_charges),
    ]
    if "O" in categories:
        reasons.append("VAT category O: a rate would be written, which rule BR-O-05 forbids.")
    if invoice.project_reference:
        reasons.append("project_reference: it would be written as a supporting document.")
    if invoice.payment_means and invoice.payment_means.creditor_id:
        reasons.append("payment_means.creditor_id: it would be written as the debited account.")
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

    Refuses content that would be written wrongly, such as prices with more than two decimals
    or a due date on a credit note. This tool sends nothing.
    """
    if reasons := unsupported(invoice):
        raise DocumentGenerationError("Not built. " + " ".join(reasons))
    data = EN16931UBLSerializer().serialize(invoice)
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
