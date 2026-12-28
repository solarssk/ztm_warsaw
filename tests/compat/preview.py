"""Select an active Core beta or verify the development checkout for the isolated canary."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import re
import sys
import tomllib
from urllib.request import urlopen


def active_beta(releases: dict[str, list[dict[str, object]]]) -> str | None:
    """Choose numerically, excluding yanked files, dev builds and already stable series."""
    available = [
        name for name, files in releases.items()
        if any(file["yanked"] is False and file["packagetype"] == "bdist_wheel" for file in files)
    ]
    stable = max(
        tuple(map(int, name.split("."))) for name in available if re.fullmatch(r"[0-9]{4}\.[0-9]+\.[0-9]+", name)
    )
    candidates = []
    for name in available:
        match = re.fullmatch(r"([0-9]{4})\.([0-9]+)\.0b([0-9]+)", name)
        if match and (key := tuple(map(int, match.groups())))[:2] > stable[:2]:
            candidates.append((key, name))
    return max(candidates)[1] if candidates else None


def select(channel: str) -> str | None:
    """Resolve outside the test process. Reject unrecognised upstream version strings."""
    if channel == "beta":
        with urlopen("https://pypi.org/pypi/homeassistant/json", timeout=30) as response:
            return active_beta(json.load(response)["releases"])
    if channel != "dev":
        raise ValueError("Unknown preview channel")
    version = tomllib.loads(Path("upstream-core/pyproject.toml").read_text())["project"]["version"]
    if not re.fullmatch(r"[0-9]{4}\.[0-9]+\.[0-9]+\.dev[0-9]+", version):
        raise ValueError("Expected a Core development version")
    return version


if __name__ == "__main__":
    if sys.argv[1] == "smoke":
        from tests.compat.native_smoke import main

        asyncio.run(asyncio.wait_for(main(sys.argv[2]), timeout=60))
    else:
        print(select(sys.argv[1]) or "")
