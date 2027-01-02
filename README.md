# mcp-elektronicka-faktura-sk 🇸🇰

[English](README.md) | [Slovenčina](README.sk.md)

<!-- mcp-name: io.github.cmendezs/mcp-elektronicka-faktura-sk -->

[![PyPI version](https://img.shields.io/pypi/v/mcp-elektronicka-faktura-sk.svg)](https://pypi.org/project/mcp-elektronicka-faktura-sk/)
![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)

## Introduction

A Python MCP server for Slovak e-invoicing. It builds, parses and validates **Peppol BIS
Billing 3** invoices (EN 16931, UBL 2.1) and validates **Peppol Slovak Tax Data Documents**
(TDD). It is built on
[**mcp-einvoicing-core**](https://github.com/cmendezs/mcp-einvoicing-core), the shared base
library for e-invoicing MCP servers.

From 1 January 2027, Slovak VAT payers must issue e-invoices for domestic supplies to
businesses and legal entities, and send them through a **certified delivery service provider**
(VAT Act 222/2004, § 85o). This server prepares the finished XML. You hand it to your provider,
which delivers it and reports the tax data. You do not have to create a TDD yourself.

**Status: first release.** No certified provider has been tested. Send one test invoice through
yours before the first real one.

## Installation

```bash
uvx mcp-elektronicka-faktura-sk
```

From a clone, for development:

```bash
git clone https://github.com/cmendezs/mcp-elektronicka-faktura-sk.git
cd mcp-elektronicka-faktura-sk
uv sync --all-extras
```

## Configuration

No variable is required to start the server. Each one adds checks whose files this package does
not ship. Without `PEPPOL_BIS_ARTEFACTS_DIR` and `UBL_21_XSD_DIR`, no built invoice is reported
ready for the provider.

| Variable | Adds | Folder content |
|---|---|---|
| `PEPPOL_BIS_ARTEFACTS_DIR` | Peppol BIS rules on invoices | `PEPPOL-EN16931-UBL.xslt` and `release.json`, made by the script below |
| `UBL_21_XSD_DIR` | UBL 2.1 schema check | `common/` and `maindoc/` of the OASIS UBL 2.1 schemas |
| `SK_TDD_ARTEFACTS_DIR` | TDD validation, together with `UBL_21_XSD_DIR` | the unpacked OpenPeppol Slovak TDD bundle (contains `trn-tdd/`) |

**Set `PEPPOL_BIS_ARTEFACTS_DIR` before you send real invoices.** Without it, invoices are
checked against the EN 16931 base rules only, and the Peppol network can reject an invoice that
passed. Download the Schematron source from the
[OpenPeppol releases](https://github.com/OpenPEPPOL/peppol-bis-invoice-3/releases) and compile
it with [SchXslt2](https://codeberg.org/SchXslt/schxslt2):

```bash
uv run python scripts/compile_peppol_bis.py PEPPOL-EN16931-UBL.sch transpile.xsl /path/to/peppol-bis/3.1.0
```

The Peppol lookup tools also read `EINVOICING_PEPPOL_CODELIST_DIR`, an optional local copy of
the OpenPeppol code lists.

## Claude Desktop integration

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "elektronicka-faktura-sk": {
      "command": "uvx",
      "args": [
        "mcp-elektronicka-faktura-sk"
      ],
      "env": {
        "PEPPOL_BIS_ARTEFACTS_DIR": "/path/to/peppol-bis/3.1.0",
        "UBL_21_XSD_DIR": "/path/to/ubl-2.1"
      }
    }
  }
}
```

## Cursor integration

Add the same block to either file, then reload Cursor:

- Global: `~/.cursor/mcp.json`
- Project: `.cursor/mcp.json`

```json
{
  "mcpServers": {
    "elektronicka-faktura-sk": {
      "command": "uvx",
      "args": [
        "mcp-elektronicka-faktura-sk"
      ],
      "env": {
        "PEPPOL_BIS_ARTEFACTS_DIR": "/path/to/peppol-bis/3.1.0",
        "UBL_21_XSD_DIR": "/path/to/ubl-2.1"
      }
    }
  }
}
```

## Kiro integration

Add to either file. Kiro reloads MCP configuration on save.

- Global: `~/.kiro/settings/mcp.json`
- Workspace: `.kiro/settings/mcp.json`

```json
{
  "mcpServers": {
    "elektronicka-faktura-sk": {
      "command": "uvx",
      "args": [
        "mcp-elektronicka-faktura-sk"
      ],
      "env": {
        "PEPPOL_BIS_ARTEFACTS_DIR": "/path/to/peppol-bis/3.1.0",
        "UBL_21_XSD_DIR": "/path/to/ubl-2.1"
      },
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

Security tip: use `"VAR_NAME": "${VAR_NAME}"` interpolation for any value you do not want in
this file. This server needs no secrets.

## Available tools

- `sk__get_scope`: what the server covers, what it leaves out, and the Slovak mandate
- `sk__build_invoice`: builds an invoice (380), credit note (381) or corrected invoice (384),
  validates it, and returns the XML, a file name, its SHA-256 and both Peppol IDs
- `sk__parse_invoice`: reads a UBL invoice into structured data
- `sk__validate_invoice`: EN 16931 base rules, plus the optional rule sets above
- `sk__validate_tdd`: schema and Schematron validation of a Slovak TDD

Shared Peppol tools for participant lookup, the Peppol Directory and code lists are listed in
[`docs/TOOLS.md`](docs/TOOLS.md).

`ready_for_provider` is true only when the EN 16931 base rules, the Peppol rules and the UBL 2.1
schema all ran and passed. `peppol_rules_checked` names the Peppol release that ran, or is null.
`valid` is null when the base rules or the schema did not run and nothing failed.

**Nothing you send is dropped silently.** `sk__build_invoice` refuses unknown fields and input that
the XML cannot hold. When reading, only common fields are kept: `unread_elements` names the XML
elements that were not read, and an invoice built from that data does not contain them.

**Amounts have at most two decimals.** An amount with more is refused, because it would be
rounded. Unit prices, quantities and percentages are written in full.

**Other currencies need the VAT total in EUR** (§ 74(1)(i)). Set `vat_accounting_currency_code` to
`EUR` and `tax_total_in_accounting_currency`. Nothing is converted for you.

**VAT category O** (outside the scope of VAT) needs the seller's `company_id` (IČO) and no VAT
numbers.

**Slovak findings are advice.** `SK-R-001` to `SK-R-007` and the notices never change the
result. A buyer without a VAT number is accepted.

**Archive the XML.** The exact XML is the record to keep (ten years, § 85o(14)). Parsed data is
derived, and this server stores nothing.

## Architecture

`SKInvoice` and `SKParty` subclass `EN16931Invoice` and `EN16931Party` from
`mcp-einvoicing-core`, which also provides the UBL serializer and parser, the EN 16931 base
rules and the Peppol lookup tools. This package adds the Slovak model rules, content checks,
routing checks and rule-set loading.

## Vendor neutrality

Compliance logic is built and validated locally. No signing keys are involved, and none leave
your infrastructure. Slovak law requires a certified delivery service provider for delivery;
this server works with any of them, because it hands over standard XML and calls no provider.

## Supported standards

- Peppol BIS Billing 3, checked against rules 3.1.0 (mandatory from 22 February 2027)
- EN 16931 validation artefacts 1.3.17
- Peppol Slovak Tax Data Document 1.1.0-hotfix (validation only)
- VAT Act 222/2004, version valid from 1 January 2027

Sources and open points are listed in [`specs/README.md`](specs/README.md).

## Tests

```bash
uv run pytest
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Other e-invoicing MCP servers

| Country | Server |
|---------|--------|
| 🌍 Global | [mcp-einvoicing-core](https://github.com/cmendezs/mcp-einvoicing-core) |
| 🇧🇪 Belgium | [mcp-einvoicing-be](https://github.com/cmendezs/mcp-einvoicing-be) |
| 🇧🇷 Brazil | [mcp-nfe-br](https://github.com/cmendezs/mcp-nfe-br) |
| 🇭🇷 Croatia | [mcp-eracun-hr](https://github.com/cmendezs/mcp-eracun-hr) |
| 🇫🇷 France | [mcp-facture-electronique-fr](https://github.com/cmendezs/mcp-facture-electronique-fr) |
| 🇩🇪 Germany | [mcp-einvoicing-de](https://github.com/cmendezs/mcp-einvoicing-de) |
| 🇬🇷 Greece | [mcp-mydata-gr](https://github.com/cmendezs/mcp-mydata-gr) |
| 🇮🇳 India | [mcp-einvoicing-in](https://github.com/cmendezs/mcp-einvoicing-in) |
| 🇮🇹 Italy | [mcp-fattura-elettronica-it](https://github.com/cmendezs/mcp-fattura-elettronica-it) |
| 🇲🇽 Mexico | [mcp-cfdi-mx](https://github.com/cmendezs/mcp-cfdi-mx) |
| 🇴🇲 Oman | [mcp-fawtara-om](https://github.com/cmendezs/mcp-fawtara-om) |
| 🇵🇱 Poland | [mcp-ksef-pl](https://github.com/cmendezs/mcp-ksef-pl) |
| 🇷🇴 Romania | [mcp-efactura-ro](https://github.com/cmendezs/mcp-efactura-ro) |
| 🇸🇦 Saudi Arabia | [mcp-zatca-sa](https://github.com/cmendezs/mcp-zatca-sa) |
| 🇸🇬 Singapore | [mcp-invoicenow-sg](https://github.com/cmendezs/mcp-invoicenow-sg) |
| 🇸🇰 Slovakia | [mcp-elektronicka-faktura-sk](https://github.com/cmendezs/mcp-elektronicka-faktura-sk) |
| 🇪🇸 Spain | [mcp-facturacion-electronica-es](https://github.com/cmendezs/mcp-facturacion-electronica-es) |
| 🇦🇪 United Arab Emirates | [mcp-einvoicing-ae](https://github.com/cmendezs/mcp-einvoicing-ae) |

## License

This project is licensed under the **Apache 2.0** license: see [LICENSE](LICENSE) for details.
For the full version history, see [CHANGELOG.md](CHANGELOG.md).
