"""Require CI provenance and first-parent history for the version's release branch.

Stable versions release from main; beta vX.Y.ZbN releases only from
release/vX.Y.ZbN. Only successful GitHub Actions checks from a ci.yml push
on that exact branch and commit count. PR checks and checks from another
branch never count. For reruns the newest check is authoritative.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

REQUIRED = (
    "Lint (ruff)",
    "Type check (mypy)",
    "Tests (pytest)",
    "Hassfest",
    "Dependency audit (pip-audit)",
    "Secret scan (gitleaks)",
    "Lint workflows (actionlint, zizmor)",
    "Release bookkeeping",
    "HACS validation",
    "Compat smoke (minimum Home Assistant)",
    "Compat smoke (current Home Assistant)",
)
APP = "github-actions"

MSG_NOT_MAINLINE = "The tagged commit is not on the first-parent line of the required release branch. Tag a commit on that branch."
MSG_NO_PUSH_RUN = "CI has not run on the required release branch for the tagged commit. Wait for its push run of ci.yml, or re-run it."
MSG_MISSING = "The tagged commit has no '{name}' check from GitHub Actions. Wait for CI on the required release branch to finish."
MSG_RUNNING = "The '{name}' check on the tagged commit has not finished. Re-run this workflow when it has."
MSG_FAILED = "The '{name}' check on the tagged commit did not succeed. Fix it (or re-run it if it was a network error) before releasing."


def release_branch(tag: str) -> str:
    """Map a valid release tag to its only allowed branch."""
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(?:b[0-9]+)?", tag):
        raise ValueError("Invalid release tag")
    return f"release/{tag}" if "b" in tag else "main"


def on_mainline(commit: str, mainline: Iterable[str]) -> bool:
    """True if ``commit`` (a full 40-character SHA) is one of the SHAs in ``mainline``."""
    wanted = commit.strip().lower()
    if len(wanted) != 40 or any(c not in "0123456789abcdef" for c in wanted):
        return False
    return any(line.strip().lower() == wanted for line in mainline)


def push_suites(workflow_runs: Iterable[Mapping[str, Any]], commit: str, branch: str = "main") -> set[int]:
    """The check suites of the ci.yml runs that were a push to the required branch for ``commit``."""
    wanted = commit.strip().lower()
    suites: set[int] = set()
    for run in workflow_runs:
        suite = run.get("check_suite_id")
        head_sha = run.get("head_sha")
        if (
            run.get("event") == "push"
            and run.get("head_branch") == branch
            and isinstance(head_sha, str)
            and head_sha.lower() == wanted
            and isinstance(suite, int)
        ):
            suites.add(suite)
    return suites


def newest_runs(runs: Iterable[Mapping[str, Any]], suites: set[int]) -> dict[str, Mapping[str, Any]]:
    """The newest GitHub Actions run of each check name (the highest id) inside one of ``suites``."""
    newest: dict[str, Mapping[str, Any]] = {}
    for run in runs:
        name = run.get("name")
        if run.get("app") != APP or run.get("check_suite") not in suites or not isinstance(name, str):
            continue
        run_id = run.get("id")
        if not isinstance(run_id, int):
            continue
        previous = newest.get(name)
        if previous is None or run_id > previous["id"]:
            newest[name] = run
    return newest


def problems(runs: Iterable[Mapping[str, Any]], suites: set[int]) -> list[str]:
    """Return what keeps the commit from being released; an empty list means it may be."""
    if not suites:
        return [MSG_NO_PUSH_RUN]
    newest = newest_runs(runs, suites)
    found: list[str] = []
    for name in REQUIRED:
        run = newest.get(name)
        if run is None:
            found.append(MSG_MISSING.format(name=name))
        elif run.get("status") != "completed":
            found.append(MSG_RUNNING.format(name=name))
        elif run.get("conclusion") != "success":
            found.append(MSG_FAILED.format(name=name))
    return found


def read_runs(path: Path) -> list[dict[str, Any]]:
    """Parse the JSON-lines file written by the workflow; a line that is not an object is an error."""
    runs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        run = json.loads(line)
        if not isinstance(run, dict):
            raise ValueError("the check-runs file holds a line that is not a JSON object")
        runs.append(run)
    return runs


def main(argv: list[str] | None = None) -> int:
    """Check branch history and push CI provenance for the commit and release tag."""
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 5:
        print(
            "usage: release_preflight.py <check-runs.jsonl> <workflow-runs.jsonl> <mainline.txt> <commit-sha> <release-tag>",
            file=sys.stderr,
        )
        return 2
    try:
        branch = release_branch(args[4])
    except ValueError:
        print("release-preflight: invalid release tag.", file=sys.stderr)
        return 2
    try:
        runs = read_runs(Path(args[0]))
        workflow_runs = read_runs(Path(args[1]))
        mainline = Path(args[2]).read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        print("release-preflight: an input file is missing or not valid.", file=sys.stderr)
        return 1
    commit = args[3]
    found = problems(runs, push_suites(workflow_runs, commit, branch))
    if not on_mainline(commit, mainline):
        found.insert(0, MSG_NOT_MAINLINE)
    if found:
        for problem in found:
            print(f"release-preflight: {problem}", file=sys.stderr)
        return 1
    print(f"release-preflight: the tagged commit is on {branch} and every required CI check on it succeeded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
