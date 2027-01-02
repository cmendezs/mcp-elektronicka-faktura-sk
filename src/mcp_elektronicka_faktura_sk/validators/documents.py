"""Validation of invoices and Slovak Tax Data Documents."""

from __future__ import annotations

import hashlib

from lxml import etree
from mcp_einvoicing_core.exceptions import ValidationError
from mcp_einvoicing_core.rules_loader import RuleSetRun, run_rule_set
from mcp_einvoicing_core.xml_utils import safe_fromstring
from pydantic import BaseModel

from mcp_elektronicka_faktura_sk.parser import INVOICE_ROOTS
from mcp_elektronicka_faktura_sk.regime import EFFECTIVE_FROM, TOLERANCE_UNTIL
from mcp_elektronicka_faktura_sk.validators import rulesets
from mcp_elektronicka_faktura_sk.validators.sk_profile import SKFinding, run_sk_checks

_TDD_ROOT = "{urn:peppol:schema:sk-taxdata:1.0}TaxData"
_NO_PEPPOL = (
    "The Peppol rules were not checked (PEPPOL_BIS_ARTEFACTS_DIR). The network may still reject "
    "this invoice."
)
_NO_SCHEMA = "The UBL 2.1 schema was not checked (UBL_21_XSD_DIR), so the invoice is not valid."


class InvoiceValidation(BaseModel):
    """``valid`` is null when the EN 16931 base rules or the UBL schema did not run."""

    valid: bool | None
    scope: str
    checks: list[RuleSetRun]
    slovak_findings: list[SKFinding]
    slovak_findings_note: str = (
        f"Advice only, never part of 'valid'. The mandate applies from {EFFECTIVE_FROM}; no "
        f"fines until {TOLERANCE_UNTIL}."
    )
    xml_sha256: str
    warning: str | None = None


class TDDValidation(BaseModel):
    """``valid`` is null, and ``engine`` is "unavailable", unless all four rule sets ran."""

    valid: bool | None
    engine: str
    checks: list[RuleSetRun]
    xml_sha256: str


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_xml(data: bytes, roots: set[str], expected: str) -> etree._Element:
    """Parse untrusted XML. Rejects document type declarations and unexpected roots.

    The root check matters: Schematron rules raise nothing on a document they do not match.
    """
    try:
        root = safe_fromstring(data)
    except (etree.XMLSyntaxError, ValueError) as exc:
        raise ValidationError(f"Not readable XML: {exc}") from exc
    if root.getroottree().docinfo.internalDTD is not None:
        raise ValidationError("The XML has a document type declaration, which is not accepted.")
    if root.tag not in roots:
        raise ValidationError(f"The root element is not {expected}.")
    return root


def verdict(checks: list[RuleSetRun]) -> bool | None:
    """False if any set failed, None if any did not run, else True."""
    if any(c.passed is False for c in checks):
        return False
    return None if any(c.passed is None for c in checks) else True


def validate_invoice(data: bytes) -> InvoiceValidation:
    root = read_xml(data, INVOICE_ROOTS, "a UBL Invoice or CreditNote")
    is_credit_note = etree.QName(root).localname == "CreditNote"
    cen = run_rule_set("en16931-base", rulesets.load_cen, data)
    bis = run_rule_set("peppol-bis-billing", rulesets.load_bis, data)
    ubl = run_rule_set("ubl-2.1-xsd", lambda: rulesets.load_ubl(is_credit_note), data)

    # The Peppol set cannot be shipped: when absent it is reported and does not change valid.
    ran = [cen, ubl, *([bis] if bis.engine == "run" else [])]
    warnings = [text for text, run in ((_NO_PEPPOL, bis), (_NO_SCHEMA, ubl)) if run.engine != "run"]
    return InvoiceValidation(
        valid=verdict(ran),
        scope="en16931-base-only"
        if bis.engine != "run"
        else f"en16931-base+peppol-bis-{bis.version}",
        checks=[cen, bis, ubl],
        slovak_findings=run_sk_checks(root),
        xml_sha256=sha256(data),
        warning=" ".join(warnings) or None,
    )


def validate_tdd(data: bytes) -> TDDValidation:
    read_xml(data, {_TDD_ROOT}, "a Slovak pxs:TaxData document")
    checks = [run_rule_set("tdd-xsd", rulesets.load_tdd_xsd, data)]
    for label, name in (
        ("tdd-en16931", "CEN-EN16931-UBL"),
        ("tdd-peppol", "PEPPOL-EN16931-UBL"),
        ("tdd-slovakia", "Peppol-Slovak Republic-TDD"),
    ):
        checks.append(run_rule_set(label, rulesets.tdd_schematron_loader(name), data))
    complete = all(c.engine == "run" for c in checks)
    return TDDValidation(
        valid=verdict(checks),
        engine="xsd+schematron" if complete else "unavailable",
        checks=checks,
        xml_sha256=sha256(data),
    )
