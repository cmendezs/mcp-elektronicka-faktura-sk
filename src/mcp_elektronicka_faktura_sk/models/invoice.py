"""Slovak invoice model on the EN 16931 tree, using the Peppol BIS Billing 3 profile."""

from __future__ import annotations

from typing import ClassVar, Literal

from mcp_einvoicing_core.en16931 import EN16931Invoice, EN16931Party
from pydantic import Field, model_validator

BIS_PROFILE = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
BIS_PROCESS = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"


class SKParty(EN16931Party):
    """Trading party. The Peppol ID, its scheme and the VAT number are separate inputs."""

    electronic_address: str = Field(
        ..., min_length=1, description="Peppol participant ID without its scheme (BT-34 / BT-49)"
    )
    electronic_address_scheme: str = Field(
        ...,
        min_length=1,
        description="EAS scheme of the participant ID, e.g. '0245' for a Slovak DIČ",
    )
    vat_id: str | None = Field(
        None,
        description="VAT number, IČ DPH for a Slovak party (BT-31 / BT-48). Never derived",
    )
    company_id: str | None = Field(
        None,
        min_length=1,
        description="Company number, IČO for a Slovak party (BT-30 / BT-47). Not verified",
    )

    @property
    def peppol_id(self) -> str:
        return f"{self.electronic_address_scheme}:{self.electronic_address}"

    @property
    def rule_country(self) -> str:
        """Country as rule PEPPOL-EN16931-P0112 reads it: VAT prefix, else address."""
        return (self.vat_id or "").strip()[:2].upper() or self.address.country_code


class SKInvoice(EN16931Invoice):
    """Peppol BIS Billing 3 invoice (380), credit note (381) or corrected invoice (384)."""

    _allowed_profiles: ClassVar[frozenset[str] | None] = frozenset({BIS_PROFILE})

    profile: str = Field(BIS_PROFILE, description="BT-24, fixed to Peppol BIS Billing 3")
    business_process: str | None = Field(BIS_PROCESS, description="BT-23")
    invoice_type_code: Literal["380", "381", "384"] = Field(
        "380", description="BT-3: 380 invoice, 381 credit note, 384 corrected invoice"
    )
    seller: SKParty = Field(..., description="Seller (BG-4)")
    buyer: SKParty = Field(..., description="Buyer (BG-7)")

    @model_validator(mode="after")
    def _corrected_invoice_is_domestic(self) -> SKInvoice:
        if self.invoice_type_code == "384" and not (
            self.seller.rule_country == self.buyer.rule_country == "SK"
        ):
            raise ValueError(
                "PEPPOL-EN16931-P0112: type code 384 needs a Slovak seller and a Slovak buyer. "
                "Use a credit note (381) instead."
            )
        return self
