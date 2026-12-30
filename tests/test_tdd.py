"""Validation of Slovak Tax Data Documents against the OpenPeppol files."""

from __future__ import annotations

import pytest

from mcp_elektronicka_faktura_sk.tools.validate import sk__validate_tdd
from tests.conftest import TDD_DIR, needs_tdd

pytestmark = needs_tdd
EXAMPLES = sorted((TDD_DIR / "trn-tdd" / "example").glob("*.xml"))

# These two have a cac:TaxTotal without cbc:TaxAmount, which UBL 2.1 requires. They pass the
# Schematron rules but not the schema of their own bundle.
SCHEMA_INVALID = {"WithoutTaxes-example", "SB-WithoutTaxes-example"}


@pytest.fixture
def tdd(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("SK_TDD_ARTEFACTS_DIR", str(TDD_DIR))
    return (TDD_DIR / "trn-tdd" / "example" / "base-example.xml").read_text(encoding="utf-8")


@pytest.mark.usefixtures("tdd")
@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_supplied_examples_pass(path) -> None:  # type: ignore[no-untyped-def]
    result = sk__validate_tdd(path.read_text(encoding="utf-8"))
    assert result.engine == "xsd+schematron"
    schema, *rules = result.checks
    assert all(c.passed for c in rules), [e for c in rules for e in c.errors]
    assert schema.passed is (path.stem not in SCHEMA_INVALID), schema.errors


@pytest.mark.parametrize(
    ("old", "new", "rule"),
    [
        ("urn:peppol:taxdata:sk-1", "urn:peppol:taxdata:ae-1", "ibr-tdd-01"),
        ("urn:peppol:taxreporting", "urn:peppol:other", "ibr-tdd-02"),
        ("15:50:00.0Z", "15:50:00.0", "ibr-tdd-05"),
        ("<pxs:ReporterRole>C2<", "<pxs:ReporterRole>C9<", "ibr-tdd-09"),
        ('schemeID="0242">FR23342', 'schemeID="0088">FR23342', "ibr-tdd-20"),
    ],
)
def test_altered_document_fails_the_expected_rule(tdd: str, old: str, new: str, rule: str) -> None:
    assert old in tdd
    result = sk__validate_tdd(tdd.replace(old, new, 1))
    assert result.valid is False
    assert rule in {e.rule_id for c in result.checks for e in c.errors}


@pytest.mark.parametrize("missing", ["SK_TDD_ARTEFACTS_DIR", "UBL_21_XSD_DIR"])
def test_unavailable_is_never_a_pass(
    tdd: str, missing: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(missing)
    result = sk__validate_tdd(tdd)
    assert result.engine == "unavailable"
    assert result.valid is None
