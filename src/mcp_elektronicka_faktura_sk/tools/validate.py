"""Validation tools."""

from __future__ import annotations

from mcp_elektronicka_faktura_sk.validators import documents


def sk__validate_invoice(xml: str) -> documents.InvoiceValidation:
    """Validate a UBL Invoice or CreditNote.

    Runs the EN 16931 base rules and the UBL 2.1 schema (UBL_21_XSD_DIR). valid is null when one
    of them did not run and nothing failed. Adds the Peppol BIS rules when
    PEPPOL_BIS_ARTEFACTS_DIR is set. scope says whether they ran: "en16931-base-only" means the
    Peppol rules were not checked.

    Slovak findings (SK-R-001 to SK-R-007 and notices) are advice and never change valid.
    """
    return documents.validate_invoice(xml.encode("utf-8"))


def sk__validate_tdd(xml: str) -> documents.TDDValidation:
    """Validate a Peppol Slovak Tax Data Document (urn:peppol:taxdata:sk-1).

    Needs the OpenPeppol files in SK_TDD_ARTEFACTS_DIR and the UBL 2.1 schemas in UBL_21_XSD_DIR.
    Without them engine is "unavailable" and valid is never true. The certified provider sends
    this report; a business does not have to.
    """
    return documents.validate_tdd(xml.encode("utf-8"))
