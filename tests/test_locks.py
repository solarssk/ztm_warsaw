"""The hash-locked requirements agree with their inputs and Dependabot updates both."""

from __future__ import annotations

from pathlib import Path
import re

import yaml

ROOT = Path(__file__).resolve().parent.parent
LOCKS = ROOT / ".github" / "locks"
PIN = re.compile(r"^([A-Za-z0-9_.\-]+)==(\S+)", re.MULTILINE)


def _pins(path: Path) -> dict[str, str]:
    """Return the exact `name==version` pins of a requirements file, names in lower case."""
    return {name.lower().replace("_", "-"): version for name, version in PIN.findall(path.read_text())}


def _includes(path: Path) -> set[str]:
    """Return the relative paths of the requirement files included by a manifest."""
    return set(re.findall(r"^-r\s+(\S+)$", path.read_text(), re.MULTILINE))


def test_tool_pins_have_one_source() -> None:
    """The root entry point and test manifest include tools rather than duplicating their pins."""
    root = ROOT / "requirements_test.txt"
    assert not _pins(root)
    assert _includes(root) == {".github/locks/test.in"}
    assert _includes(LOCKS / "test.in") == {"ruff.in", "pip-audit.in"}
    assert set(_pins(LOCKS / "test.in")) == {"pytest-homeassistant-custom-component", "mypy"}
    assert set(_pins(LOCKS / "ruff.in")) == {"ruff"}
    assert set(_pins(LOCKS / "pip-audit.in")) == {"pip-audit"}
    assert _pins(LOCKS / "min-ha.in") == _pins(ROOT / ".github" / "compat" / "min-ha.txt")


def test_dependabot_updates_the_tool_manifests_and_locks_together() -> None:
    """Do not regress to scanning the root convenience file without the compiled locks."""
    config = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text())
    pip_updates = [update for update in config["updates"] if update["package-ecosystem"] == "pip"]
    assert len(pip_updates) == 1
    assert pip_updates[0]["directory"] == "/.github/locks"
    assert set(pip_updates[0]["exclude-paths"]) == {"min-ha.in", "min-ha.txt", "ha-current.in", "ha-current.txt"}
    assert "pytest-homeassistant-custom-component" in {
        rule["dependency-name"] for rule in pip_updates[0]["ignore"]
    }
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    assert (LOCKS / ".python-version").read_text().strip() == ci["env"]["PYTHON_VERSION"]


def test_every_lock_pins_its_inputs_with_hashes() -> None:
    """Each lock contains the pin of every input, including test.in's included tooling."""
    for name in ("test", "ruff", "pip-audit", "min-ha", "ha-current"):
        wanted = _pins(LOCKS / f"{name}.in")
        for included in _includes(LOCKS / f"{name}.in"):
            wanted.update(_pins(LOCKS / included))
        locked = _pins(LOCKS / f"{name}.txt")
        assert wanted, name
        for package, version in wanted.items():
            assert locked.get(package) == version, f"{name}.txt does not lock {package}=={version}: regenerate it"
        text = (LOCKS / f"{name}.txt").read_text()
        assert text.count("--hash=sha256:") >= len(locked), name
