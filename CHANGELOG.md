# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

## [0.1.2] - 2027-01-02

### Changed (breaking)

- `ready_for_provider` is true only when the EN 16931 base rules, the Peppol rules
  (`PEPPOL_BIS_ARTEFACTS_DIR`) and the UBL 2.1 schema (`UBL_21_XSD_DIR`) all ran and passed.
  Without both folders no invoice is reported ready.
- Without `UBL_21_XSD_DIR`, `valid` is null where it was true, and the warning says why.
- `sk__build_invoice` refuses unknown fields at every level. They were ignored.
- `sk__build_invoice` also refuses input that the XML cannot hold: two different company
  numbers (`company_id` and `legal_registration_id`), `preceding_invoice_date` without a
  reference, `account_name` or `bic` without `iban`, `standard_article_id_scheme` without an
  identifier, and a rate other than 0 for VAT category O.
- Requires `mcp-einvoicing-core` 1.46.1.

### Added

- `unread_elements` in the result of `sk__parse_invoice` names the XML elements that were not
  read, so that they are not lost without notice.

## [0.1.1] - 2026-12-31

### Changed

- Rule sets are loaded with the shared loader of `mcp-einvoicing-core`. The environment variables
  and the results for complete rule folders are unchanged. Requires `mcp-einvoicing-core` 1.42.4.
- A compiled stylesheet that writes no SVRL report is now reported as `unavailable`. Before, it
  could count as a pass.
- A stylesheet that cannot be read, or a rule set that fails while it runs, is now `unavailable`
  instead of a tool error.
- A `release.json` whose version is empty or is not a text or number is now refused. In the Slovak
  TDD folder, `release.json` stays optional; if the file is there, it must state a version, which
  is then reported.
- A rule file replaced on disk is read again without a restart.

## [0.1.0] - 2026-12-31

### Added

- `sk__build_invoice`: Peppol BIS Billing 3 UBL for type codes 380, 381 and 384, with a
  provider-neutral handover result.
- `sk__parse_invoice`, `sk__validate_invoice`, `sk__validate_tdd` and `sk__get_scope`.
- Slovak content checks `SK-R-001` to `SK-R-007` and notices, as advice only.
- Optional rule sets from local folders: `PEPPOL_BIS_ARTEFACTS_DIR`, `SK_TDD_ARTEFACTS_DIR` and
  `UBL_21_XSD_DIR`.
- Shared Peppol lookup tools.
- Requires `mcp-einvoicing-core` 1.42.2 and FastMCP 3.3.0 or later.

### Known limits

- Amounts with more than two decimals are refused, because they would be rounded.
- An invoice in another currency needs the VAT total in EUR as input; nothing is converted.
- The company number (IČO) is written without its scheme.
- Not tested with a certified provider.
