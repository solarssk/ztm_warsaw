"""Compare the internal checklist with upstream Hassfest without executing its validators."""

from __future__ import annotations

import ast
from pathlib import Path

# The 54 rules of the Integration Quality Scale (https://contributors.home-assistant.io/core/quality-scale/rules/).
RULES = {
    "bronze": [
        "action-setup", "appropriate-polling", "brands", "common-modules", "config-flow", "config-flow-test-coverage",
        "dependency-transparency", "docs-actions", "docs-conditions", "docs-high-level-description",
        "docs-installation-instructions", "docs-removal-instructions", "docs-triggers", "entity-event-setup",
        "entity-unique-id", "has-entity-name", "runtime-data", "test-before-configure", "test-before-setup",
        "unique-config-entry",
    ],
    "silver": [
        "action-exceptions", "config-entry-unloading", "docs-configuration-parameters", "docs-installation-parameters",
        "entity-unavailable", "integration-owner", "log-when-unavailable", "parallel-updates", "reauthentication-flow",
        "test-coverage",
    ],
    "gold": [
        "devices", "diagnostics", "discovery", "discovery-update-info", "docs-data-update", "docs-examples",
        "docs-known-limitations", "docs-supported-devices", "docs-supported-functions", "docs-troubleshooting",
        "docs-use-cases", "dynamic-devices", "entity-category", "entity-device-class", "entity-disabled-by-default",
        "entity-translations", "exception-translations", "icon-translations", "reconfiguration-flow", "repair-issues",
        "stale-devices",
    ],
    "platinum": ["async-dependency", "inject-websession", "strict-typing"],
}


def verify_core(source: str) -> None:
    """Detect additions, removals and tier changes, failing closed on an unfamiliar schema."""
    expected = {(key, tier) for tier, keys in RULES.items() for key in keys}
    for node in ast.parse(source).body:
        if not isinstance(node, ast.Assign) or not any(isinstance(t, ast.Name) and t.id == "ALL_RULES" for t in node.targets):
            continue
        if not isinstance(node.value, ast.List):
            break
        actual = set()
        for call in node.value.elts:
            match call:
                case ast.Call(func=ast.Name(id="Rule"), args=[ast.Constant(value=str(key)), ast.Attribute(attr=tier), *_]):
                    actual.add((key, tier.lower()))
                case _:
                    raise ValueError("Unexpected Core rule declaration")
        if expected != actual:
            raise ValueError(f"Review changes to the quality checklist: {sorted(expected ^ actual)}")
        print(f"Matched {len(actual)} Home Assistant quality rules and tiers")
        return
    raise ValueError("Check upstream Hassfest ALL_RULES structure")


if __name__ == "__main__":
    verify_core(Path("upstream-core/script/hassfest/quality_scale.py").read_text())
