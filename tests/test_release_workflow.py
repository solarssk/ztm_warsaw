"""The release from main: it waits for every job CI releases on, and only a beta is published without a hand."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"


def _load(name: str) -> dict:
    """A workflow file as a dict."""
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def test_the_release_job_waits_for_every_job_the_preflight_requires():
    """A job missing from ``needs`` would let a release start while a required check is still running or has failed."""
    spec = importlib.util.spec_from_file_location("release_preflight", ROOT / "scripts" / "release_preflight.py")
    preflight = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preflight)
    jobs = _load("ci.yml")["jobs"]
    by_name = {job["name"]: job_id for job_id, job in jobs.items()}
    assert set(jobs["release"]["needs"]) >= {by_name[name] for name in preflight.REQUIRED}


def test_the_release_job_runs_only_on_a_push_to_a_release_branch_and_calls_the_release_workflow():
    """On a pull request the job is skipped, so it never needs write permissions there."""
    job = _load("ci.yml")["jobs"]["release"]
    assert "refs/heads/main" in job["if"]
    assert "refs/heads/release/v" in job["if"]
    assert "release/v*b*" in _load("ci.yml")[True]["push"]["branches"]
    assert "'push'" in job["if"]
    assert job["uses"] == "./.github/workflows/release.yml"


def test_the_release_workflow_can_be_called_and_still_starts_on_a_version_tag():
    """``on`` is read by YAML as the boolean True."""
    triggers = _load("release.yml")[True]
    assert "workflow_call" in triggers
    assert triggers["push"]["tags"]


def test_a_beta_is_published_as_a_pre_release_and_a_stable_version_stays_a_draft():
    """Publishing a stable version is the maintainer's decision; a beta goes out by itself."""
    text = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
    beta, stable = text.index('if [[ "$TAG" == *b[0-9]* ]]'), text.index("else", text.index('if [[ "$TAG" == *b[0-9]* ]]'))
    assert "--prerelease" in text[beta:stable]
    assert "--latest=false" in text[beta:stable]
    assert "--draft" not in text[beta:stable]
    assert "--draft" in text[stable:]


def test_a_version_that_has_a_tag_is_skipped():
    """Every later push to main finds the tag of the version and does nothing."""
    job = _load("release.yml")["jobs"]["release"]
    assert job["if"] == "needs.plan.outputs.skip != 'true'"


def test_every_push_to_main_has_a_ci_run_of_its_own_so_no_version_commit_is_skipped():
    """A concurrency group keeps one pending run: with one group for main, a run of a commit that bumped the version could be cancelled."""
    group = _load("ci.yml")["concurrency"]["group"]
    assert "github.sha" in group
    assert "!= 'refs/heads/main'" in _load("ci.yml")["concurrency"]["cancel-in-progress"]  # nothing on main is cancelled


def test_a_version_waiting_as_a_draft_is_skipped_too():
    """A draft has no tag until it is published, so the plan also looks in the list of Releases (and can read drafts)."""
    plan = _load("release.yml")["jobs"]["plan"]
    assert plan["permissions"]["contents"] == "write"
    script = "\n".join(step.get("run", "") for step in plan["steps"])
    assert "gh release list" in script


def test_hacs_uses_the_merge_licence_only_to_repair_an_unrecognised_base():
    """A broken PR must fail even on a healthy base. Release pushes keep every HACS check."""
    steps = _load("ci.yml")["jobs"]["hacs"]["steps"]
    verify = next(step for step in steps if step.get("id") == "pr_license")
    action = next(step for step in steps if step.get("uses", "").startswith("hacs/action@"))
    assert verify["if"] == "github.event_name == 'pull_request'"
    assert verify["env"]["BASE_SHA"] == "${{ github.event.pull_request.base.sha }}"
    script = verify["run"]
    assert "license?ref=$GITHUB_SHA" in script
    assert "license?ref=$BASE_SHA" in script
    assert script.index('if [[ "$candidate" != MIT ]]') < script.index("exit 1") < script.index('if [[ "$base" == NOASSERTION ]]')
    assert script.count("replaced_check=") == 1
    assert 'echo "replaced_check=license" >> "$GITHUB_OUTPUT"' in script.split('if [[ "$base" == NOASSERTION ]]')[1].split("\nfi")[0]
    assert action["with"]["ignore"] == "${{ steps.pr_license.outputs.replaced_check }}"
    assert "if" not in action
    assert "continue-on-error" not in action


def test_only_the_pre_board_fix_draft_can_be_archived_after_signing():
    """A rerun must leave the replacement and any published version alone."""
    jobs = _load("release.yml")["jobs"]
    plan = next(step["run"] for step in jobs["plan"]["steps"] if step.get("id") == "tag")
    assert plan.index("git rev-parse") < plan.index("refresh=true") < plan.index("gh release list")
    assert '"$REF_NAME" == main' in plan
    assert '"$tag" == v2.1.1' in plan
    steps = jobs["release"]["steps"]
    signing = next(i for i, s in enumerate(steps) if "cosign sign-blob" in s.get("run", ""))
    archive = next(i for i, s in enumerate(steps) if "api --method PATCH" in s.get("run", ""))
    create = next(i for i, s in enumerate(steps) if "gh release create" in s.get("run", ""))
    assert signing < archive < create
    assert steps[archive]["if"] == "needs.plan.outputs.refresh == 'true'"
    script = steps[archive]["run"]
    assert "releases/505580007" in plan
    assert "releases/505580007" in script
    assert script.index('.draft and .tag_name == "v2.1.1"') < script.index("api --method PATCH")
    assert ".updated_at ==" in script
    assert ".target_commitish ==" in script
    assert "-F draft=true" in script
    assert ".draft and .tag_name == $archive" in script
    assert "979006584,979006585" in script
    assert "2026-12-31T16:18:43Z" in script
    assert "634b3c29755fb742ce3a3597bcd1d51b510cda11" in script
    assert "archive-2.1.1-634b3c2" in script
    upload = steps[create]["run"]
    assert upload.index("gh release create") < upload.index("--rawfile notes")
    assert ".draft and .target_commitish == $sha" in upload
    assert '"ztm_warsaw.zip": $zip, "ztm_warsaw.zip.sigstore.json": $bundle' in upload
