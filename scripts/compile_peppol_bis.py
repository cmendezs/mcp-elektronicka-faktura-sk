"""Compile the Peppol BIS Billing rules for ``PEPPOL_BIS_ARTEFACTS_DIR``.

OpenPeppol publishes the rules as Schematron source and states no redistribution terms, so
neither the source nor the output ships with this package. Keep both outside the repository.

    uv run python scripts/compile_peppol_bis.py PEPPOL-EN16931-UBL.sch transpile.xsl OUT_DIR

``transpile.xsl`` is the SchXslt2 transpiler (https://codeberg.org/SchXslt/schxslt2).
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

from saxonche import PySaxonProcessor


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    source, transpiler, out_dir = (Path(a).expanduser().resolve() for a in argv)
    content = source.read_bytes()
    match = re.search(rb"release (\d+\.\d+\.\d+)", content[:4000])
    if match is None:
        print("ERROR: the source header does not state a release.")
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "PEPPOL-EN16931-UBL.xslt"
    with PySaxonProcessor(license=False) as processor:
        executable = processor.new_xslt30_processor().compile_stylesheet(
            stylesheet_file=str(transpiler)
        )
        executable.transform_to_file(source_file=str(source), output_file=str(target))
    version = match.group(1).decode()
    release = {
        "version": version,
        "source_sha256": hashlib.sha256(content).hexdigest(),
        "xslt_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    }
    (out_dir / "release.json").write_text(json.dumps(release, indent=2) + "\n", encoding="utf-8")
    print(f"Peppol BIS Billing {version} -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
