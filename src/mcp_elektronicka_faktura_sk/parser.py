"""UBL names and helpers shared by the tools and validators."""

from __future__ import annotations

from lxml import etree

CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
NS = {"cac": CAC, "cbc": CBC}
INVOICE_ROOTS = {
    "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice",
    "{urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2}CreditNote",
}


def text(node: etree._Element, path: str) -> str | None:
    """Return the first non-empty text at *path*."""
    for found in node.iterfind(path, NS):
        if found.text and found.text.strip():
            return str(found.text).strip()
    return None
