"""State configuration, loaded from config/states.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO_ROOT / "config" / "states.toml"
DATA_DIR = REPO_ROOT / "data" / "states"


@dataclass(frozen=True, slots=True)
class StateConfig:
    code: str
    name: str
    fips: str
    place_types: tuple[str, ...]
    data_root: Path = DATA_DIR

    @property
    def data_dir(self) -> Path:
        return self.data_root / self.code.lower()


class UnknownStateError(KeyError):
    pass


def load_states(path: Path = DEFAULT_CONFIG) -> dict[str, StateConfig]:
    with path.open("rb") as f:
        raw = tomllib.load(f)
    states = {}
    for code, t in raw.items():
        fips = str(t["fips"])
        if len(fips) != 2 or not fips.isdigit():
            raise ValueError(f"{code}: fips must be two digits, got {fips!r}")
        states[code.upper()] = StateConfig(
            code=code.upper(),
            name=t["name"],
            fips=fips,
            place_types=tuple(t.get("place_types", ("city", "town", "village"))),
        )
    return states


def get_state(code: str, path: Path = DEFAULT_CONFIG) -> StateConfig:
    states = load_states(path)
    try:
        return states[code.upper()]
    except KeyError:
        raise UnknownStateError(
            f"{code!r} is not configured. Known: {', '.join(sorted(states))}. "
            f"Add it to {path.name}."
        ) from None
