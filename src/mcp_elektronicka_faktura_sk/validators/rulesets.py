"""The rule sets this package runs.

Files this package may not ship are read from operator folders through
``mcp_einvoicing_core.rules_loader``.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from mcp_einvoicing_core.rules_loader import RuleLoader, load_rules, rules_file, rules_folder
from mcp_einvoicing_core.schematron import BaseStructuredValidator, XSDValidator
from mcp_einvoicing_core.schematron_artifacts import en16931_base_schematron_validator

BIS_DIR_ENV = "PEPPOL_BIS_ARTEFACTS_DIR"
TDD_DIR_ENV = "SK_TDD_ARTEFACTS_DIR"
UBL_DIR_ENV = "UBL_21_XSD_DIR"

_UBL_URL = "https://docs.oasis-open.org/ubl/os-UBL-2.1/xsdrt/common/"
_UBL_COMMON = (
    "UBL-UnqualifiedDataTypes-2.1.xsd",
    "UBL-CommonBasicComponents-2.1.xsd",
    "UBL-CommonAggregateComponents-2.1.xsd",
    "UBL-CommonExtensionComponents-2.1.xsd",
)


@lru_cache(maxsize=4)
def _xsd(path: Path, ubl_common: Path | None = None) -> BaseStructuredValidator:
    imports = {_UBL_URL + n: str(ubl_common / n) for n in _UBL_COMMON} if ubl_common else None
    return XSDValidator(path, known_imports=imports)


@lru_cache(maxsize=1)
def _cen() -> BaseStructuredValidator:
    return en16931_base_schematron_validator()


def load_cen() -> tuple[BaseStructuredValidator, str | None]:
    return _cen(), "1.3.17"


def load_ubl(is_credit_note: bool) -> tuple[BaseStructuredValidator, str | None]:
    name = f"maindoc/UBL-{'CreditNote' if is_credit_note else 'Invoice'}-2.1.xsd"
    return _xsd(rules_file(rules_folder(UBL_DIR_ENV), name, UBL_DIR_ENV)), "2.1"


def load_bis() -> tuple[BaseStructuredValidator, str | None]:
    return load_rules(BIS_DIR_ENV, "PEPPOL-EN16931-UBL.xslt")


def load_tdd_xsd() -> tuple[BaseStructuredValidator, str | None]:
    path = rules_file(
        rules_folder(TDD_DIR_ENV), "trn-tdd/xsd/Peppol-Slovak Republic-TDD.xsd", TDD_DIR_ENV
    )
    ubl = rules_folder(UBL_DIR_ENV)
    for name in _UBL_COMMON:
        rules_file(ubl, f"common/{name}", UBL_DIR_ENV)
    return _xsd(path, ubl / "common"), None


def tdd_schematron_loader(name: str) -> RuleLoader:
    def load() -> tuple[BaseStructuredValidator, str | None]:
        # The OpenPeppol bundle states no version, so release.json is optional.
        return load_rules(TDD_DIR_ENV, f"trn-tdd/schematron/{name}.xslt", require_version=False)

    return load
