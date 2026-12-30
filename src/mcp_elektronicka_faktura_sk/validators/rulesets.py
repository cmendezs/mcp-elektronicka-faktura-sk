"""Loads the rule sets. Files this package may not ship are read from operator folders."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Literal

from mcp_einvoicing_core.schematron import (
    BaseStructuredValidator,
    XSDValidator,
    load_schematron_validator,
)
from mcp_einvoicing_core.schematron_artifacts import en16931_base_schematron_validator
from pydantic import BaseModel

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


class Message(BaseModel):
    rule_id: str
    location: str
    text: str


class RuleSetRun(BaseModel):
    """Outcome of one rule set. ``passed`` is null when it did not run."""

    name: str
    version: str | None = None
    engine: Literal["run", "unavailable"]
    passed: bool | None = None
    reason: str | None = None
    errors: list[Message] = []
    warnings: list[Message] = []


class Unavailable(Exception):
    """A rule set cannot be loaded in this environment."""


def _folder(env: str) -> Path:
    value = os.environ.get(env, "").strip()
    if not value:
        raise Unavailable(f"{env} is not set.")
    path = Path(value).expanduser()
    if not path.is_dir():
        raise Unavailable(f"{env} does not name a folder.")
    return path


def _file(folder: Path, relative: str, env: str) -> Path:
    path = folder / relative
    if not path.is_file():
        raise Unavailable(f"{relative} is missing from the {env} folder.")
    return path


@lru_cache(maxsize=16)
def _xslt(path: Path) -> BaseStructuredValidator:
    return load_schematron_validator(path)


@lru_cache(maxsize=4)
def _xsd(path: Path, ubl_common: Path | None = None) -> BaseStructuredValidator:
    imports = {_UBL_URL + n: str(ubl_common / n) for n in _UBL_COMMON} if ubl_common else None
    return XSDValidator(path, known_imports=imports)


@lru_cache(maxsize=1)
def _cen() -> BaseStructuredValidator:
    return en16931_base_schematron_validator()


Loader = Callable[[], tuple[BaseStructuredValidator, str | None]]


def load_cen() -> tuple[BaseStructuredValidator, str | None]:
    return _cen(), "1.3.17"


def load_ubl(is_credit_note: bool) -> tuple[BaseStructuredValidator, str | None]:
    name = f"maindoc/UBL-{'CreditNote' if is_credit_note else 'Invoice'}-2.1.xsd"
    return _xsd(_file(_folder(UBL_DIR_ENV), name, UBL_DIR_ENV)), "2.1"


def load_bis() -> tuple[BaseStructuredValidator, str | None]:
    folder = _folder(BIS_DIR_ENV)
    xslt = _file(folder, "PEPPOL-EN16931-UBL.xslt", BIS_DIR_ENV)
    release = _file(folder, "release.json", BIS_DIR_ENV)
    try:
        version = str(json.loads(release.read_text(encoding="utf-8"))["version"])
    except (ValueError, KeyError, TypeError) as exc:
        raise Unavailable("release.json does not state a version.") from exc
    return _xslt(xslt), version


def load_tdd_xsd() -> tuple[BaseStructuredValidator, str | None]:
    path = _file(_folder(TDD_DIR_ENV), "trn-tdd/xsd/Peppol-Slovak Republic-TDD.xsd", TDD_DIR_ENV)
    ubl = _folder(UBL_DIR_ENV)
    for name in _UBL_COMMON:
        _file(ubl, f"common/{name}", UBL_DIR_ENV)
    return _xsd(path, ubl / "common"), None


def tdd_schematron_loader(name: str) -> Loader:
    def load() -> tuple[BaseStructuredValidator, str | None]:
        relative = f"trn-tdd/schematron/{name}.xslt"
        return _xslt(_file(_folder(TDD_DIR_ENV), relative, TDD_DIR_ENV)), None

    return load


def run(name: str, load: Loader, document: bytes) -> RuleSetRun:
    """Run one rule set. A load failure is reported as unavailable, never as a pass."""
    try:
        validator, version = load()
    except (Unavailable, ImportError, OSError, ValueError) as exc:
        return RuleSetRun(name=name, engine="unavailable", reason=str(exc))
    result = validator.validate(document)
    return RuleSetRun(
        name=name,
        version=version,
        engine="run",
        passed=result.is_valid,
        errors=[_message(m) for m in result.errors],
        warnings=[_message(m) for m in result.warnings],
    )


def _message(raw: object) -> Message:
    return Message(
        rule_id=getattr(raw, "rule_id", ""),
        location=getattr(raw, "location", ""),
        text=" ".join(getattr(raw, "text", "").split()),
    )
