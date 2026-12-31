"""Read and write the published dataset.

jurisdictions.json is canonical. jurisdictions.csv is a flattened convenience copy
for spreadsheets. Both are written deterministically (stable sort, stable keys)
so that git diffs show only real changes.
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from dataclasses import fields
from pathlib import Path
from typing import Any

from fairsite_scorecard.models import Jurisdiction

SCHEMA_VERSION = 1
JSON_NAME = "jurisdictions.json"
CSV_NAME = "jurisdictions.csv"
CSV_FIELDS = [f.name for f in fields(Jurisdiction)]
LIST_SEP = "; "


def write(directory: Path, state: str, rows: list[Jurisdiction], meta: dict[str, Any]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=Jurisdiction.sort_key)
    doc = {
        "schema_version": SCHEMA_VERSION,
        "state": state,
        **meta,
        "jurisdictions": [r.to_dict() for r in rows],
    }
    _atomic_write(directory / JSON_NAME, json.dumps(doc, indent=2, ensure_ascii=False) + "\n")

    lines: list[dict[str, Any]] = []
    for r in rows:
        d = r.to_dict()
        d["counties"] = LIST_SEP.join(r.counties)
        d["notes"] = LIST_SEP.join(r.notes)
        lines.append({k: "" if v is None else v for k, v in d.items()})
    with _atomic_open(directory / CSV_NAME) as f:
        w = csv.DictWriter(f, CSV_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(lines)


def read(directory: Path) -> tuple[dict[str, Any], list[Jurisdiction]]:
    path = directory / JSON_NAME
    if not path.exists():
        return {}, []
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"{path}: schema_version {doc.get('schema_version')} != {SCHEMA_VERSION}")
    rows = [Jurisdiction.from_dict(d) for d in doc.pop("jurisdictions")]
    return doc, rows


def _atomic_write(path: Path, text: str) -> None:
    with _atomic_open(path) as f:
        f.write(text)


class _atomic_open:
    """Write to a temp file and rename, so an interrupted run never leaves a half file."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def __enter__(self) -> Any:
        fd, self.tmp = tempfile.mkstemp(dir=self.path.parent, prefix=f".{self.path.name}.")
        self.f = os.fdopen(fd, "w", newline="", encoding="utf-8")
        return self.f

    def __exit__(self, exc_type: object, *_: object) -> None:
        self.f.close()
        if exc_type is None:
            os.replace(self.tmp, self.path)
        else:
            os.unlink(self.tmp)
