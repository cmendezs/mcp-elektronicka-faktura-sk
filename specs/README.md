# mcp-elektronicka-faktura-sk: specification assets

Normative source material for Slovak e-invoicing. All files were supplied by the maintainer.

**OpenPeppol files are not in this repository.** OpenPeppol does not allow redistribution
without its consent. Download them from the URLs below and point `SK_TDD_ARTEFACTS_DIR` and
`PEPPOL_BIS_ARTEFACTS_DIR` to the local folders. Tests that need them are skipped otherwise.

## Directory layout

- `law/`: VAT Act and its amending act

## Sources and versions

The authority URL is the publisher's site. It was not fetched to build this table.

| Standard | Version | Authority URL | Retrieved |
|---|---|---|---|
| VAT Act 222/2004 (`law/ZZ_2004_222_20270101.pdf`) | valid 2027-01-01 to 2028-06-30 | https://www.slov-lex.sk | 2026-12-30 |
| Act 385/2025 (`law/ZZ_2025_385_20260101.pdf`) | valid 2026-01-01 to 2026-12-31 | https://www.slov-lex.sk | 2026-12-30 |
| Peppol Slovak Tax Data Document, no local file | 1.1.0-hotfix, 2026-12-04 | https://docs.peppol.eu/tdd/sk/v1.1.0/ (page of the earlier 1.1.0) | 2026-12-30 |
| Peppol BIS Billing rules, no local file | 3.1.0, 2026 November release | https://github.com/OpenPEPPOL/peppol-bis-invoice-3/releases | 2026-12-30 |
| EN 16931 validation artefacts, shipped by `mcp-einvoicing-core` | 1.3.17 | https://github.com/ConnectingEurope/eInvoicing-EN16931 | 2026-12-30 |

Files left out, and why: [`../notes/excluded-sources.md`](../notes/excluded-sources.md).

## Peppol BIS rules

The BIS rule files stay outside this repository. Compile the published Schematron source once
with `scripts/compile_peppol_bis.py`, then point `PEPPOL_BIS_ARTEFACTS_DIR` to the output folder.

## Observations on the supplied files

`WithoutTaxes-example.xml` and `SB-WithoutTaxes-example.xml` pass the three Schematron files but
fail the XSD of the same bundle: their `cac:TaxTotal` has no `cbc:TaxAmount`, which UBL 2.1
requires. `sk__validate_tdd` reports them as invalid.

## Pending specs

| Document | Status | Notes |
|---|---|---|
| API of a certified delivery service provider | `[NEED:]` | direct submission; until then, XML handover |
| Provider onboarding pack | `[NEED:]` | confirms `0245:<DIČ>` as the required address |
| Official IČ DPH and IČO formats | `[NEED:]` | format checks |
| Act 215/2019, version for 2027 | `[NEED:]` | public sector, out of scope for now |
| UBL 2.1 XSD redistribution terms | `[NEED:]` | before shipping the schemas in the wheel |
