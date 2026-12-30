"""Peppol participant ID checks for routing. They warn and never refuse."""

from __future__ import annotations

import re

from pydantic import BaseModel

from mcp_elektronicka_faktura_sk.models.invoice import SKParty

DIC_SCHEME = "0245"


class RoutingWarning(BaseModel):
    party: str
    participant_id: str
    message: str


def check_participant(role: str, party: SKParty) -> list[RoutingWarning]:
    """Check the ``0245:<DIČ>`` address of a Slovak party: scheme and ten digits.

    The DIČ check rule is not verified here.
    """
    message = None
    if party.electronic_address_scheme == DIC_SCHEME:
        if not re.fullmatch(r"[0-9]{10}", party.electronic_address):
            message = "A 0245 participant ID should be a DIČ of ten digits, without the SK prefix."
    elif party.address.country_code == "SK":
        message = (
            "This Slovak party does not use scheme 0245 (DIČ). Confirm the address with the "
            "certified provider."
        )
    if message is None:
        return []
    return [RoutingWarning(party=role, participant_id=party.peppol_id, message=message)]
