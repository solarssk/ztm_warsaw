"""quality_scale.yaml says, rule by rule, where the integration stands: every rule of Home Assistant's list is in it, once, with a valid status."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from tests.compat.quality import RULES, verify_core

FILE = Path(__file__).resolve().parent.parent / "custom_components" / "ztm_warsaw" / "quality_scale.yaml"


class _UniqueKeys(yaml.SafeLoader):
    """A YAML loader that refuses a mapping with the same key twice (PyYAML keeps the last one without a word)."""

    def construct_mapping(self, node, deep=False):
        """Build the mapping, after checking that no key repeats."""
        keys = [self.construct_object(key, deep=deep) for key, _ in node.value]
        repeated = {key for key in keys if keys.count(key) > 1}
        if repeated:
            raise ValueError(f"repeated YAML keys: {sorted(repeated)}")
        return super().construct_mapping(node, deep=deep)


def _load(text: str) -> dict:
    """Parse YAML text, refusing repeated keys."""
    return yaml.load(text, Loader=_UniqueKeys)  # noqa: S506 - the loader is a SafeLoader


def _rules() -> dict:
    """The rules of the file."""
    return _load(FILE.read_text())["rules"]


def test_a_rule_written_twice_is_refused_instead_of_silently_keeping_the_last():
    text = "rules:\n  config-flow:\n    status: done\n  config-flow:\n    status: todo\n"
    with pytest.raises(ValueError):
        _load(text)


def test_every_rule_of_the_scale_is_in_the_file_and_nothing_else():
    wanted = {rule for rules in RULES.values() for rule in rules}
    assert len(wanted) == 54
    assert set(_rules()) == wanted


def test_every_status_is_valid_and_every_exemption_or_todo_says_why():
    for rule, entry in _rules().items():
        status = entry if isinstance(entry, str) else entry["status"]
        assert status in {"done", "exempt", "todo"}, rule
        if status in {"exempt", "todo"}:
            assert isinstance(entry, dict), f"{rule} is {status}: say why"
            assert entry.get("comment"), f"{rule} is {status}: say why"


def test_upstream_comparison_detects_moved_and_missing_rules():
    rows = [f'Rule("{rule}", ScaledQualityScaleTiers.{tier.upper()}, validator)' for tier in RULES for rule in RULES[tier]]
    source = "ALL_RULES = [" + ",\n".join(rows) + "]"
    verify_core(source)
    moved = source.replace("BRONZE", "GOLD", 1)
    renamed = source.replace("action-setup", "new-check")
    with pytest.raises(ValueError, match="action-setup"):
        verify_core(moved)
    with pytest.raises(ValueError, match="new-check"):
        verify_core(renamed)
    with pytest.raises(ValueError, match="ALL_RULES"):
        verify_core("OTHER = []")
