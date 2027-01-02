# mcp-elektronicka-faktura-sk 🇸🇰

[English](README.md) | [Slovenčina](README.sk.md)

<!-- mcp-name: io.github.cmendezs/mcp-elektronicka-faktura-sk -->

[![PyPI version](https://img.shields.io/pypi/v/mcp-elektronicka-faktura-sk.svg)](https://pypi.org/project/mcp-elektronicka-faktura-sk/)
![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)

## Úvod

MCP server v jazyku Python pre slovenskú elektronickú fakturáciu. Vytvára, číta a kontroluje
faktúry **Peppol BIS Billing 3** (EN 16931, UBL 2.1) a kontroluje dokumenty **Peppol Slovak Tax
Data Document** (TDD). Je postavený na knižnici
[**mcp-einvoicing-core**](https://github.com/cmendezs/mcp-einvoicing-core), spoločnom základe
MCP serverov pre elektronickú fakturáciu.

Od 1. januára 2027 musia platitelia DPH vyhotovovať elektronické faktúry pri tuzemských
dodaniach podnikateľom a právnickým osobám a zasielať ich prostredníctvom **certifikovaného
poskytovateľa doručovacej služby** (zákon č. 222/2004 Z. z., § 85o). Tento server pripraví
hotové XML. Odovzdáte ho svojmu poskytovateľovi, ktorý ho doručí a oznámi daňové údaje. TDD
nemusíte vytvárať sami.

**Stav: prvé vydanie.** Server nebol vyskúšaný so žiadnym certifikovaným poskytovateľom. Pred
prvou skutočnou faktúrou pošlite cez svojho poskytovateľa jednu testovaciu.

## Inštalácia

```bash
uvx mcp-elektronicka-faktura-sk
```

Na vývoj z klonu repozitára:

```bash
git clone https://github.com/cmendezs/mcp-elektronicka-faktura-sk.git
cd mcp-elektronicka-faktura-sk
uv sync --all-extras
```

## Konfigurácia

Na spustenie servera nie je povinná žiadna premenná. Každá pridáva kontroly, ktorých súbory
tento balík nešíri. Bez `PEPPOL_BIS_ARTEFACTS_DIR` a `UBL_21_XSD_DIR` nie je žiadna vytvorená
faktúra označená ako pripravená pre poskytovateľa.

| Premenná | Pridáva | Obsah priečinka |
|---|---|---|
| `PEPPOL_BIS_ARTEFACTS_DIR` | pravidlá Peppol BIS pre faktúry | `PEPPOL-EN16931-UBL.xslt` a `release.json`, vytvorené skriptom nižšie |
| `UBL_21_XSD_DIR` | kontrolu podľa schémy UBL 2.1 | `common/` a `maindoc/` zo schém OASIS UBL 2.1 |
| `SK_TDD_ARTEFACTS_DIR` | kontrolu TDD, spolu s `UBL_21_XSD_DIR` | rozbalený balík OpenPeppol pre slovenské TDD (obsahuje `trn-tdd/`) |

**Pred odoslaním skutočných faktúr nastavte `PEPPOL_BIS_ARTEFACTS_DIR`.** Bez tejto premennej sa
faktúry kontrolujú iba podľa základných pravidiel EN 16931 a sieť Peppol môže odmietnuť aj
faktúru, ktorá kontrolou prešla. Stiahnite zdrojový Schematron z
[vydaní OpenPeppol](https://github.com/OpenPEPPOL/peppol-bis-invoice-3/releases) a skompilujte
ho nástrojom [SchXslt2](https://codeberg.org/SchXslt/schxslt2):

```bash
uv run python scripts/compile_peppol_bis.py PEPPOL-EN16931-UBL.sch transpile.xsl /path/to/peppol-bis/3.1.0
```

Nástroje na vyhľadávanie v sieti Peppol čítajú aj `EINVOICING_PEPPOL_CODELIST_DIR`, voliteľnú
miestnu kópiu číselníkov OpenPeppol.

## Integrácia s Claude Desktop

Pridajte do `claude_desktop_config.json`:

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

## Integrácia s Cursor

Pridajte rovnaký blok do jedného zo súborov a znova načítajte Cursor:

- Globálne: `~/.cursor/mcp.json`
- Projekt: `.cursor/mcp.json`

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

## Integrácia s Kiro

Pridajte do jedného zo súborov. Kiro po uložení načíta konfiguráciu MCP automaticky.

- Globálne: `~/.kiro/settings/mcp.json`
- Pracovný priestor: `.kiro/settings/mcp.json`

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

Bezpečnostný tip: hodnoty, ktoré nechcete mať v tomto súbore, zapíšte ako
`"VAR_NAME": "${VAR_NAME}"`. Tento server nepotrebuje žiadne tajné údaje.

## Dostupné nástroje

- `sk__get_scope`: čo server pokrýva, čo nie, a prehľad slovenskej povinnosti
- `sk__build_invoice`: vytvorí faktúru (380), dobropis (381) alebo opravnú faktúru (384),
  skontroluje ju a vráti XML, názov súboru, jeho SHA-256 a obe Peppol ID
- `sk__parse_invoice`: prečíta faktúru UBL do štruktúrovaných údajov
- `sk__validate_invoice`: základné pravidlá EN 16931 a voliteľné sady pravidiel uvedené vyššie
- `sk__validate_tdd`: kontrola slovenského TDD podľa schémy a pravidiel Schematron

Spoločné nástroje Peppol na vyhľadávanie účastníkov, adresár Peppol a číselníky sú uvedené v
[`docs/TOOLS.md`](docs/TOOLS.md).

`ready_for_provider` má hodnotu true, iba ak základné pravidlá EN 16931, pravidlá Peppol aj
schéma UBL 2.1 prebehli úspešne. `peppol_rules_checked` uvádza použité vydanie pravidiel Peppol,
inak má hodnotu null. `valid` má hodnotu null, ak základné pravidlá alebo schéma neprebehli a nič
nezlyhalo.

**Nič z toho, čo pošlete, sa nestratí potichu.** `sk__build_invoice` odmietne neznáme polia a
údaje, ktoré XML nedokáže obsiahnuť. Pri čítaní sa zachovajú iba bežné polia: `unread_elements`
vymenúva prvky XML, ktoré sa neprečítali, a faktúra vytvorená z týchto údajov ich neobsahuje.

**Sumy majú najviac dve desatinné miesta.** Sumu s viacerými miestami server odmietne, pretože by
sa zaokrúhlila. Jednotkové ceny, množstvá a percentá sa zapisujú v plnej presnosti.

**Pri inej mene treba uviesť aj celkovú DPH v EUR** (§ 74 ods. 1 písm. i)). Nastavte
`vat_accounting_currency_code` na `EUR` a vyplňte `tax_total_in_accounting_currency`. Server nič
neprepočítava.

**Kategória DPH O** (mimo predmetu DPH) vyžaduje `company_id` (IČO) dodávateľa a žiadne IČ DPH.

**Slovenské zistenia sú iba odporúčania.** `SK-R-001` až `SK-R-007` ani upozornenia nemenia
výsledok kontroly. Odberateľ bez IČ DPH je akceptovaný.

**Archivujte XML.** Záznamom, ktorý treba uchovať, je presne toto XML (desať rokov, § 85o ods.
14). Prečítané údaje sú odvodené a server nič neukladá.

## Architektúra

`SKInvoice` a `SKParty` sú podtriedy `EN16931Invoice` a `EN16931Party` z knižnice
`mcp-einvoicing-core`, ktorá poskytuje aj serializátor a parser UBL, základné pravidlá EN 16931
a nástroje na vyhľadávanie v sieti Peppol. Tento balík pridáva slovenské pravidlá modelu,
kontroly obsahu, kontroly smerovania a načítanie sád pravidiel.

## Nezávislosť od dodávateľa

Logika súladu s predpismi sa vykonáva a kontroluje lokálne. Nepoužívajú sa žiadne podpisové
kľúče a žiadne neopúšťajú vašu infraštruktúru. Slovenský zákon vyžaduje na doručenie
certifikovaného poskytovateľa doručovacej služby; tento server funguje s ktorýmkoľvek z nich,
pretože odovzdáva štandardné XML a nevolá žiadneho poskytovateľa.

## Podporované štandardy

- Peppol BIS Billing 3, kontrolované podľa pravidiel 3.1.0 (povinné od 22. februára 2027)
- validačné artefakty EN 16931 1.3.17
- Peppol Slovak Tax Data Document 1.1.0-hotfix (iba kontrola)
- zákon č. 222/2004 Z. z., znenie účinné od 1. januára 2027

Zdroje a otvorené otázky sú v [`specs/README.md`](specs/README.md).

## Testy

```bash
uv run pytest
```

## Prispievanie

Pozrite si [CONTRIBUTING.md](CONTRIBUTING.md).

## Ďalšie MCP servery pre elektronickú fakturáciu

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

## Licencia

Projekt je licencovaný pod licenciou **Apache 2.0**: podrobnosti sú v súbore [LICENSE](LICENSE).
Úplná história verzií je v súbore [CHANGELOG.md](CHANGELOG.md).
