"""Slovak invoice model on the EN 16931 tree, using the Peppol BIS Billing 3 profile."""

from __future__ import annotations

from typing import ClassVar, Literal

from mcp_einvoicing_core.en16931 import (
    EN16931Address,
    EN16931AllowanceCharge,
    EN16931Invoice,
    EN16931LineItem,
    EN16931Party,
    EN16931PartyIdentifier,
    EN16931PaymentMeans,
    EN16931Tax,
)
from pydantic import ConfigDict, Field, model_validator

BIS_PROFILE = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
BIS_PROCESS = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"


# An unknown field is refused at every level: it would otherwise be left out of the XML.
_STRICT = ConfigDict(extra="forbid")


class SKAddress(EN16931Address):
    model_config = _STRICT


class SKPartyIdentifier(EN16931PartyIdentifier):
    model_config = _STRICT


class SKTax(EN16931Tax):
    model_config = _STRICT


class SKAllowanceCharge(EN16931AllowanceCharge):
    model_config = _STRICT


class SKPaymentMeans(EN16931PaymentMeans):
    model_config = _STRICT


class SKLineItem(EN16931LineItem):
    model_config = _STRICT

    line_allowances: list[SKAllowanceCharge] = Field(  # type: ignore[assignment]
        default_factory=list, description="Line-level allowances and charges (BG-27 / BG-28)"
    )


class SKParty(EN16931Party):
    """Trading party. The Peppol ID, its scheme and the VAT number are separate inputs."""

    model_config = _STRICT

    address: SKAddress
    identifiers: list[SKPartyIdentifier] = Field(  # type: ignore[assignment]
        default_factory=list, description="Seller or buyer identifiers (BT-29 / BT-46)"
    )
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

    model_config = _STRICT

    tax_lines: list[SKTax] = Field(  # type: ignore[assignment]
        default_factory=list, description="VAT breakdown lines (BG-23)"
    )
    line_items: list[SKLineItem] = Field(  # type: ignore[assignment]
        default_factory=list, description="Invoice lines (BG-25)"
    )
    allowances_charges: list[SKAllowanceCharge] = Field(  # type: ignore[assignment]
        default_factory=list, description="Document allowances (BG-20) and charges (BG-21)"
    )
    payment_means: SKPaymentMeans | None = Field(None, description="Payment instructions (BG-16)")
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
