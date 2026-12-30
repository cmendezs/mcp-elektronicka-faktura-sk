"""Facts about the Slovak domestic mandate. Information only: no check depends on a date.

Source: VAT Act 222/2004, version valid from 2027-01-01, unless noted.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel

EFFECTIVE_FROM = date(2027, 1, 1)  # § 85o(1), (2)
TOLERANCE_UNTIL = date(2027, 6, 30)  # § 85q(2), (3)


class Regime(BaseModel):
    """The domestic e-invoicing mandate, as stated by the law."""

    effective_from: date = EFFECTIVE_FROM
    tolerance_until: date = TOLERANCE_UNTIL
    tolerance: str = (
        "No fine for a missing or late e-invoice, nor for reporting failures, until "
        "tolerance_until. The obligations still apply (§ 85q(2), (3))."
    )
    covered: str = (
        "VAT payers supplying goods or services with a place of supply in Slovakia to a "
        "taxable person or legal entity established there (§ 85o(2), (3))."
    )
    not_covered: list[str] = [
        "Supplies exempt under §§ 28 to 43 and 47 (§ 85o(2))",
        "Simplified invoices under § 74(3)(a) and (b) (§ 85o(2))",
    ]
    forbidden: str = (
        "No e-invoice may be issued to the Slovak Information Service or Military "
        "Intelligence, to the Ministry of Defence for defence supplies, or for classified or "
        "limited information (§ 85o(2))."
    )
    deadlines: list[str] = [
        "Issue within 15 days of the supply or advance payment (§ 85o(6))",
        "Report at issue or within 5 days. Handing the invoice to the delivery service "
        "counts as reporting (§ 85o(9), (10))",
        "Be able to send and receive from 2027-01-01. The fine is waived only with proof of a "
        "step toward a provider contract before 2027-01-01 and compliance by 2027-02-28 "
        "(§ 71(5), § 85q(5))",
    ]
    consent: str = (
        "Buyer consent is not needed to issue an e-invoice. It is needed to send one outside "
        "the delivery service (§ 85o(2))."
    )
    archiving: str = (
        "Keep e-invoices for ten years from the end of the calendar year they relate to "
        "(§ 85o(14)). This server stores nothing."
    )
    peppol_bis_dates: list[str] = [
        "2027-02-22: Peppol BIS Billing 3.1.0 becomes mandatory",
        "May 2027 release: the Slovak rules SK-R-001 to SK-R-007 are announced as fatal",
    ]
    decision: str = "Whether a given invoice is in scope is for the user to decide."
