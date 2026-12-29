"""Index public map records without retaining provider payloads or passenger queries."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Any


CITY = "pl-Warszawa_"
WKD = "pl-Warszawska-Kolej-Dojazdowa_"
RAIL = "pl-Polish-Trains_"


def normalize(value: str) -> str:
    """Keep Polish names searchable on keyboards without diacritics."""
    text = unicodedata.normalize("NFD", value.casefold().replace("ł", "l"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


@dataclass(frozen=True, slots=True)
class Place:
    """Store only the fields needed for local discovery and later exact verification."""

    ident: str
    name: str
    code: str
    lat: float
    lon: float
    key: str
    group: str


def place(row: dict[str, Any]) -> Place | None:
    """Reject malformed coordinates, foreign networks and non-passenger depot records."""
    ident, name = row.get("stopId"), row.get("name")
    if not isinstance(ident, str) or not isinstance(name, str) or not name.strip():
        return None
    try:
        lat, lon = float(row["lat"]), float(row["lon"])
    except (KeyError, ValueError, TypeError):
        return None
    if not (51.85 <= lat <= 52.65 and 20.35 <= lon <= 21.65):
        return None
    name = name.strip()
    if ident.startswith((WKD, RAIL)):
        return Place(ident, name, "", lat, lon, normalize(name), "")
    match = re.fullmatch(r"pl-Warszawa_(\d{4})(?:\d{2}|M)(?::.+)?", ident, re.ASCII)
    code = row.get("stopCode") or name.split()[-1]
    if not match or not isinstance(code, str) or not re.fullmatch(r"[A-Z]?\d{1,2}", code, re.ASCII):
        return None
    name = name.removesuffix(" " + code)
    return Place(ident, name, code, lat, lon, normalize(name), match[1])


def build(rows: list[dict[str, Any]]) -> tuple[Place, ...]:
    """Keep only validated local records in the shared index."""
    return tuple(item for row in rows if (item := place(row)))


def find(entries: tuple[Place, ...], query: str) -> list[Place]:
    """Rank exact names first and respect an explicit pole without stripping numeric street names."""
    key = normalize(query)
    if re.fullmatch(r"\d{4}", key, re.ASCII):
        return [item for item in entries if item.group == key]
    matches = [item for item in entries if key and key in item.key]
    if not matches and key.startswith("wkd "):
        matches = [item for item in entries if item.ident.startswith(WKD) and key[4:] in item.key]
    if not matches and (number := re.fullmatch(r"(.+) ([a-z]?\d{1,2})", key, re.ASCII)):
        key = number[1]
        matches = [item for item in entries if item.code.casefold() == number[2] and key in item.key]
    return sorted(matches, key=lambda item: (item.key != key, item.key, item.group, item.code))
