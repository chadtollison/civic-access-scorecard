"""Hand-verified corrections, kept in data/states/<st>/overrides.csv.

Columns: id, name, website, source, notes
  website = a URL         -> use it
  website = none          -> confirmed: this jurisdiction has no website
  website = (blank)       -> keep whatever the automated sources found; notes still apply
`name` is ignored by the code; it is there so a human can read the file.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

NO_SITE = "none"
COLUMNS = ("id", "name", "website", "source", "notes")


@dataclass(frozen=True, slots=True)
class Override:
    id: str
    website: str
    source: str
    notes: str

    @property
    def confirms_no_site(self) -> bool:
        return self.website.strip().lower() == NO_SITE


class OverrideError(ValueError):
    pass


def load(path: Path) -> dict[str, Override]:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise OverrideError(f"{path}: header must be {','.join(COLUMNS)}")
        out: dict[str, Override] = {}
        for line, r in enumerate(reader, start=2):
            oid = (r["id"] or "").strip()
            if not oid:
                continue
            if oid in out:
                raise OverrideError(f"{path}:{line}: duplicate id {oid}")
            out[oid] = Override(
                id=oid,
                website=(r["website"] or "").strip(),
                source=(r["source"] or "").strip(),
                notes=(r["notes"] or "").strip(),
            )
        return out
