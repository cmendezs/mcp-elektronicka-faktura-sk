# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added

- `sk__build_invoice`: Peppol BIS Billing 3 UBL for type codes 380, 381 and 384, with a
  provider-neutral handover result.
- `sk__parse_invoice`, `sk__validate_invoice`, `sk__validate_tdd` and `sk__get_scope`.
- Slovak content checks `SK-R-001` to `SK-R-007` and notices, as advice only.
- Optional rule sets from local folders: `PEPPOL_BIS_ARTEFACTS_DIR`, `SK_TDD_ARTEFACTS_DIR` and
  `UBL_21_XSD_DIR`.
- Shared Peppol lookup tools.
- Tools run on the main thread (FastMCP 3.3.0 or later): the Saxon engine crashes the process at exit
  when a worker thread loads it.

### Known limits

- Refused, because the shared serializer would write them wrongly: values with more than two
  decimals, a due date on a credit note, currencies other than EUR, VAT category O, project
  reference and creditor identifier.
- Not tested with a certified provider.

Nothing has been released yet.
