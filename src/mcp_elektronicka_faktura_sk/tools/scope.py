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
            "Build, parse and validate Peppol BIS Billing 3 invoices in EUR",
            "Validate Slovak Tax Data Documents, with operator-supplied OpenPeppol files",
            "Look up Peppol participants",
        ],
        out_of_scope=[
            "Sending to a certified provider: hand over the XML through its portal or API",
            "Tax Data Document generation: the certified provider reports it",
            "Self-billing invoices",
            "Public sector rules (Act 215/2019)",
            "Currencies other than EUR, VAT category O, project reference, creditor identifier, "
            "a due date on a credit note, and values with more than two decimals: refused, "
            "because they would be written wrongly",
            "IČO of either party: read, not written",
            "DIČ, IČ DPH and IČO check digits: not verified",
            "Archiving: nothing is stored",
        ],
        regime=Regime(),
    )
