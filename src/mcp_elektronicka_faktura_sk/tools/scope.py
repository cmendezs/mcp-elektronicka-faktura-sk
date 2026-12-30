"""Scope introspection."""

from mcp_einvoicing_core import BaseScopeInfo

from mcp_elektronicka_faktura_sk.regime import Regime


class SKScope(BaseScopeInfo):
    supported: list[str]
    regime: Regime


def sk__get_scope() -> SKScope:
    """Report what this server covers, what it leaves out, and the Slovak mandate it targets."""
    return SKScope(
        schema_version="Peppol BIS Billing 3 (rules 3.1.0)",
        phase=1,
        supported_document_types=["380", "381", "384"],
        supported=[
            "Build, parse and validate Peppol BIS Billing 3 invoices",
            "Validate Slovak Tax Data Documents, with operator-supplied OpenPeppol files",
            "Look up Peppol participants",
        ],
        out_of_scope=[
            "Sending to a certified provider: hand over the XML through its portal or API",
            "Tax Data Document generation: the certified provider reports it",
            "Self-billing invoices",
            "Public sector rules (Act 215/2019)",
            "Amounts with more than two decimals: refused, because they would be rounded",
            "Currency conversion: an invoice not in EUR needs the VAT total in EUR as input",
            "Scheme of a company number (IČO): read, not written",
            "DIČ, IČ DPH and IČO check digits: not verified",
            "Archiving: nothing is stored",
        ],
        regime=Regime(),
    )
