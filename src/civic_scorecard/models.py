"""Core data model. Everything else passes these around; nothing here does I/O."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from enum import StrEnum
from typing import Any


class JurisdictionType(StrEnum):
    COUNTY = "county"
    CITY = "city"
    TOWN = "town"
    VILLAGE = "village"
    OTHER = "other"


class UrlStatus(StrEnum):
    """Outcome of the last link check. `unchecked` and `no_url` are pre-check states."""

    UNCHECKED = "unchecked"
    NO_URL = "no_url"
    OK = "ok"
    PARKED = "parked"  # resolves, but to a domain-parking or for-sale page
    BLOCKED = "blocked"  # 401/403/429: usually bot protection on a live site; needs a human
    ERROR = "error"  # other 4xx/5xx
    TLS_ERROR = "tls_error"
    UNREACHABLE = "unreachable"  # DNS failure, refused, timeout

    @property
    def needs_review(self) -> bool:
        return self not in (UrlStatus.OK, UrlStatus.UNCHECKED)


@dataclass(slots=True)
class Jurisdiction:
    """One local government. `id` is the Census GEOID and is the stable primary key."""

    id: str
    state: str
    name: str
    type: JurisdictionType
    county: str  # county holding most of the population
    counties: list[str] = field(default_factory=list)
    population_2024: int | None = None
    website: str = ""
    website_source: str = ""
    url_status: UrlStatus = UrlStatus.UNCHECKED
    http_status: int | None = None
    final_url: str = ""
    checked_at: str = ""
    notes: list[str] = field(default_factory=list)

    @property
    def display_name(self) -> str:
        return self.name if self.type is JurisdictionType.COUNTY else f"{self.name} ({self.type})"

    def sort_key(self) -> tuple[int, str, str]:
        return (self.type is not JurisdictionType.COUNTY, self.name.casefold(), self.id)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["type"] = str(self.type)
        d["url_status"] = str(self.url_status)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Jurisdiction:
        known = {f.name for f in fields(cls)}
        kw = {k: v for k, v in d.items() if k in known}
        kw["type"] = JurisdictionType(kw["type"])
        kw["url_status"] = UrlStatus(kw.get("url_status") or UrlStatus.UNCHECKED)
        return cls(**kw)
