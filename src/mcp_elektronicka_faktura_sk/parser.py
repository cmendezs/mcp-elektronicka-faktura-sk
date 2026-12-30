"""UBL to ``SKInvoice``, with two corrections to the shared EN 16931 parser.

Both can go once the shared parser reads these terms itself.
"""

from __future__ import annotations

from lxml import etree
from mcp_einvoicing_core.en16931 import EN16931Invoice, EN16931Party
from mcp_einvoicing_core.wire_formats import EN16931UBLParser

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


class SKUBLParser(EN16931UBLParser):
    """Reads the VAT number and project reference from their own elements only."""

    def _parse_party(self, el: etree._Element | None) -> EN16931Party:
        party = super()._parse_party(el)
        # The base parser takes the first CompanyID, which may be the IČO.
        vat_id = None
        if el is not None:
            for scheme in el.iterfind("cac:PartyTaxScheme", NS):
                if text(scheme, "cac:TaxScheme/cbc:ID") == "VAT":
                    vat_id = text(scheme, "cbc:CompanyID")
                    break
        return party.model_copy(update={"vat_id": vat_id})

    def _extract(self, root: etree._Element) -> EN16931Invoice:
        invoice = super()._extract(root)
        # The base parser takes any supporting document as the project reference.
        project = text(root, "cac:ProjectReference/cbc:ID")
        for doc in root.iterfind("cac:AdditionalDocumentReference", NS):
            if text(doc, "cbc:DocumentTypeCode") == "50":
                project = project or text(doc, "cbc:ID")
        return invoice.model_copy(update={"project_reference": project})
