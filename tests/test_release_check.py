"""Tests for scripts/release_check.py: manifest version, tag and CHANGELOG.md must agree."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "release_check.py"

CHANGELOG = """# Changelog

## [Unreleased]

### 🔧 Fixed

- Pending fix.

## [1.2.0] - 2026-10-30

### ➕ Added

- Support for tokens from dane.um.warszawa.pl.

## [1.1.4] - 2026-05-19

### 🔧 Fixed

- Options change no longer crashes.

[Unreleased]: https://example.invalid/compare/v1.2.0...HEAD
[1.1.4]: https://example.invalid/releases/tag/v1.1.4
"""


@pytest.fixture(scope="module")
def release_check() -> ModuleType:
    """The script scripts/release_check.py loaded as a module (it is not a package)."""
    spec = importlib.util.spec_from_file_location("release_check", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_repo(root: Path, version: str, changelog: str | None = CHANGELOG) -> Path:
    """A minimal repository in `root`: a manifest.json with the version and, unless None, the CHANGELOG.md; returns `root`."""
    manifest = root / "custom_components" / "ztm_warsaw" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"domain": "ztm_warsaw", "version": version}), encoding="utf-8")
    if changelog is not None:
        (root / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    return root


def test_stable_version_takes_its_own_section(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.0")
    notes = release_check.check(repo, "v1.2.0")
    assert "Support for tokens" in notes
    assert "Pending fix" not in notes
    assert "Options change" not in notes


def test_last_section_drops_link_references(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.1.4")
    notes = release_check.check(repo, None)
    assert notes.endswith("Options change no longer crashes.")
    assert "example.invalid" not in notes


def test_bilingual_legacy_beta_uses_unreleased(release_check: ModuleType, tmp_path: Path) -> None:
    notes = (
        "### Polski\n\n#### 🔧 Naprawiono\n\n- **Mapa.** Widać pojazdy.\n\n"
        "### English\n\n#### 🔧 Fixed\n\n- **Map.** Vehicles appear on the map."
    )
    repo = make_repo(tmp_path, "1.2.2b1", f"## [Unreleased]\n\n{notes}\n\n## [1.2.1]\n\n- Older notes.")
    assert release_check.check(repo, "v1.2.2b1") == notes


def test_beta_takes_the_unreleased_section(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.3.0b1")
    assert release_check.check(repo, "v1.3.0b1") == "### 🔧 Fixed\n\n- Pending fix."


@pytest.mark.parametrize("tag", ["v1.1.1", "1.2.0", "v.1.2.0", "v1.2.0b1", "v1.2.0 ", ""])
def test_tag_must_be_v_plus_the_manifest_version(release_check: ModuleType, tmp_path: Path, tag: str) -> None:
    repo = make_repo(tmp_path, "1.2.0")
    with pytest.raises(release_check.ReleaseCheckError, match="pushed tag"):
        release_check.check(repo, tag)


def test_no_tag_means_a_pull_request_run(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.0")
    assert release_check.check(repo, None)


@pytest.mark.parametrize(
    "version", ["1.2", "v1.2.0", "1.2.0-beta", "1.2.0rc1", "", "1.2.0b", "1.2.0\n", "١.٢.٣", " 1.2.0", 12]
)
def test_manifest_version_must_be_x_y_z_or_beta(release_check: ModuleType, tmp_path: Path, version: str) -> None:
    repo = make_repo(tmp_path, version)
    with pytest.raises(release_check.ReleaseCheckError, match="X.Y.Z or X.Y.ZbN"):
        release_check.check(repo, None)


def test_missing_or_empty_section_fails(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.1")
    with pytest.raises(release_check.ReleaseCheckError, match="real content"):
        release_check.check(repo, None)
    empty = tmp_path / "empty"
    make_repo(empty, "1.2.1", "# Changelog\n\n## [1.2.1] - 2026-11-01\n\n## [1.2.0] - 2026-10-30\n\n- Something.\n")
    with pytest.raises(release_check.ReleaseCheckError, match="real content"):
        release_check.check(empty, None)


def test_missing_files_fail(release_check: ModuleType, tmp_path: Path) -> None:
    with pytest.raises(release_check.ReleaseCheckError, match="manifest.json is missing"):
        release_check.check(tmp_path, None)
    repo = make_repo(tmp_path / "no_changelog", "1.2.0", changelog=None)
    with pytest.raises(release_check.ReleaseCheckError, match="CHANGELOG.md is missing"):
        release_check.check(repo, None)


def test_main_writes_notes_and_never_echoes_the_tag(
    release_check: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = make_repo(tmp_path, "1.2.0")
    out = tmp_path / "notes.md"
    assert release_check.main({"RELEASE_TAG": "v1.2.0", "NOTES_OUT": str(out)}, repo) == 0
    assert out.read_text(encoding="utf-8").startswith("### ➕ Added")

    hostile = "v1.2.0\n::error::pwned"
    assert release_check.main({"RELEASE_TAG": hostile}, repo) == 1
    captured = capsys.readouterr()
    assert "pwned" not in captured.out + captured.err
    assert "::" not in captured.err.replace("release-check: ", "")


# --- sections that look present but are not release notes ---------------------------


@pytest.mark.parametrize(
    "section",
    [
        "### ➕ Added\n\n### 🔄 Changed\n\n### 🔧 Fixed\n",
        "<!-- TODO: write the notes -->\n",
        "<!--\nmulti-line\ncomment\n-->\n\n### ➕ Added\n",
        "\n\n   \n",
        "[1.2.0]: https://example.invalid/releases/tag/v1.2.0\n",
        "[1.2.0]:https://example.invalid/releases/tag/v1.2.0\n",
        "   [1.2.0]: https://example.invalid/releases/tag/v1.2.0\n",
        '[1.2.0]: <https://example.invalid/releases/tag/v1.2.0> "Release"\n',
        "<!-- TODO: write the notes\n",
        "### ➕ Added\n\n<!-- TODO: write the notes\n- looks like a note but is hidden\n",
    ],
)
def test_a_skeleton_section_is_not_release_notes(release_check: ModuleType, tmp_path: Path, section: str) -> None:
    repo = make_repo(tmp_path, "1.2.0", f"# Changelog\n\n## [Unreleased]\n\n- x\n\n## [1.2.0] - 2026-10-30\n\n{section}")
    with pytest.raises(release_check.ReleaseCheckError, match="real content"):
        release_check.check(repo, None)


def test_a_section_with_one_real_line_is_enough(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.0", "# Changelog\n\n## [1.2.0] - 2026-10-30\n\n### ➕ Added\n\n- One real line.\n")
    assert release_check.check(repo, None).endswith("- One real line.")


def test_the_version_must_match_the_whole_heading_name(release_check: ModuleType, tmp_path: Path) -> None:
    changelog = "# Changelog\n\n## [1.1.40] - 2026-10-30\n\n- Not this release.\n\n## [1.1.4b1] - 2026-10-01\n\n- Nor this.\n"
    repo = make_repo(tmp_path, "1.1.4", changelog)
    with pytest.raises(release_check.ReleaseCheckError, match="real content"):
        release_check.check(repo, None)


def test_a_section_ends_at_any_level_two_heading(release_check: ModuleType, tmp_path: Path) -> None:
    changelog = "# Changelog\n\n## [1.2.0] - 2026-10-30\n\n- Real note.\n\n## Older releases\n\nSee GitHub Releases.\n"
    repo = make_repo(tmp_path, "1.2.0", changelog)
    notes = release_check.check(repo, None)
    assert "Real note" in notes
    assert "GitHub Releases" not in notes


def test_a_windows_changelog_works(release_check: ModuleType, tmp_path: Path) -> None:
    changelog = "# Changelog\r\n\r\n## [1.2.0] - 2026-10-30\r\n\r\n- Real note.\r\n"
    repo = make_repo(tmp_path, "1.2.0", changelog)
    assert release_check.check(repo, None) == "- Real note."


# --- main() ----------------------------------------------------------------------


def test_an_empty_release_tag_is_an_error_not_a_skipped_check(
    release_check: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = make_repo(tmp_path, "1.2.0")
    assert release_check.main({}, repo) == 0
    assert release_check.main({"RELEASE_TAG": ""}, repo) == 1
    assert "pushed tag" in capsys.readouterr().err


def test_the_notes_file_ends_with_exactly_one_newline(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.0")
    out = tmp_path / "notes.md"
    assert release_check.main({"RELEASE_TAG": "v1.2.0", "NOTES_OUT": str(out)}, repo) == 0
    text = out.read_text(encoding="utf-8")
    assert text.endswith("\n")
    assert not text.endswith("\n\n")


def test_an_unwritable_notes_file_fails_with_a_constant_message(
    release_check: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = make_repo(tmp_path, "1.2.0")
    missing_directory = tmp_path / "nope" / "notes.md"
    assert release_check.main({"NOTES_OUT": str(missing_directory)}, repo) == 1
    assert "could not be written" in capsys.readouterr().err


def test_a_line_that_only_looks_like_a_link_reference_is_still_a_note(release_check: ModuleType, tmp_path: Path) -> None:
    changelog = "# Changelog\n\n## [1.2.0] - 2026-10-30\n\n[Fix]: handle a timeout\n"
    repo = make_repo(tmp_path, "1.2.0", changelog)
    assert release_check.check(repo, None) == "[Fix]: handle a timeout"


@pytest.mark.parametrize(
    "heading",
    [
        "## [1.2.0]",
        "## [1.2.0] - 2026-10-30",
        "## \\[1.2.0\\] - 2026-10-30",
        "## [1.2.0](https://example.invalid/releases/tag/v1.2.0) - 2026-10-30",
        "   ## [1.2.0]",
        "##\t[1.2.0]",
    ],
)
def test_the_section_heading_forms_that_markdown_renders_as_the_version(
    release_check: ModuleType, tmp_path: Path, heading: str
) -> None:
    repo = make_repo(tmp_path, "1.2.0", f"# Changelog\n\n{heading}\n\n- Real note.\n")
    assert release_check.check(repo, None) == "- Real note."


def test_a_beta_finds_an_unreleased_heading_with_escaped_brackets(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.0b1", "# Changelog\n\n## \\[Unreleased\\]\n\n- Pending fix.\n")
    assert release_check.check(repo, None) == "- Pending fix."


def test_a_heading_with_text_glued_to_the_label_is_another_section(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.0", "# Changelog\n\n## [1.2.0]suffix\n\n- Not this release.\n")
    with pytest.raises(release_check.ReleaseCheckError, match="real content"):
        release_check.check(repo, None)


def test_a_level_one_heading_also_ends_the_section(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.0", "# Changelog\n\n## [1.2.0]\n\n- Real note.\n\n# Appendix\n\nNot a note.\n")
    assert release_check.check(repo, None) == "- Real note."


def test_the_dots_of_the_version_are_literal_in_the_heading_match(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.0", "# Changelog\n\n## [1x2y0]\n\n- Not this release.\n")
    with pytest.raises(release_check.ReleaseCheckError, match="real content"):
        release_check.check(repo, None)


def test_a_message_of_the_release_comes_first_and_the_changelog_follows(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.0")
    (repo / "docs" / "releases").mkdir(parents=True)
    (repo / "docs" / "releases" / "1.2.0.md").write_text("# Hello\n\nA friendly message.\n", encoding="utf-8")
    notes = release_check.check(repo, "v1.2.0")
    assert notes.startswith("# Hello")
    assert notes.index("A friendly message.") < notes.index("## Full list of changes") < notes.index("Support for tokens")


def test_an_empty_message_or_none_leaves_the_changelog_notes_alone(release_check: ModuleType, tmp_path: Path) -> None:
    repo = make_repo(tmp_path, "1.2.0")
    plain = release_check.check(repo, "v1.2.0")
    (repo / "docs" / "releases").mkdir(parents=True)
    (repo / "docs" / "releases" / "1.2.0.md").write_text("\n", encoding="utf-8")
    assert release_check.check(repo, "v1.2.0") == plain
    assert "Full list of changes" not in plain


def test_bilingual_notes_for_each_published_beta(release_check: ModuleType, tmp_path: Path) -> None:
    """Each beta gets its own compact list and one migration reminder per language."""
    root = SCRIPT.parents[1]
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    bodies = set()
    for number in range(1, 7):
        version = f"2.0.0b{number}"
        repo = make_repo(tmp_path / version, version, changelog)
        guide = Path("docs/releases/upgrade-2.0.md")
        (repo / guide).parent.mkdir(parents=True)
        (repo / guide).write_bytes((root / guide).read_bytes())
        body = release_check.check(repo, f"v{version}")
        assert body.startswith("### Polski\n\n#### ⚠️ Przy aktualizacji\n\n- **")
        assert body.count("\n\n### English\n\n#### ⚠️ Adopter action\n\n- **") == 1
        assert body.count("Przed aktualizacją z 1.x") == body.count("Before upgrading from 1.x") == 1
        assert body.count("#### ") >= 4
        bodies.add(body)
    assert len(bodies) == 6


@pytest.mark.parametrize("version", ["2.0.2", "2.1.0b1", "3.0.0"])
def test_release_style(release_check: ModuleType, tmp_path: Path, version: str) -> None:
    """Preview and published notes preserve the full Markdown, including changes beyond five."""
    pl = "#### ➕ Dodano\n\n- **Mapa.** Widać pojazdy.\n\n#### 🔧 Naprawiono\n\n"
    en = "#### ➕ Added\n\n- **Map.** Vehicles appear on the map.\n\n#### 🔧 Fixed\n\n"
    pl += "\n".join(f"- **Linia {i}.** Odjazdy wróciły." for i in range(6))
    en += "\n".join(f"- **Line {i}.** Departures are back." for i in range(6))
    section = f"### Polski\n\n{pl}\n\n### English\n\n{en}"
    repo = make_repo(tmp_path, version, f"{CHANGELOG}\n## [{version}]\n{section}")
    body = release_check.check(repo, f"v{version}")
    assert body == release_check.check(repo, None)
    base = f"https://github.com/solarssk/ztm_warsaw/blob/v{version}"
    assert body == (
        f"### Polski\n\n{pl}\n\n[Instrukcja]({base}/README.pl.md)\n\n---\n\n"
        f"### English\n\n{en}\n\n[Setup guide]({base}/README.md)"
    )


def test_all_bilingual_versions_render_in_full(release_check: ModuleType, tmp_path: Path) -> None:
    """Keep earlier notes readable and prevent the release generator from dropping a change."""
    root = SCRIPT.parents[1]
    text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    versions = [line.split("]")[0][4:] for line in text.splitlines() if line.startswith(("## [1.", "## [2."))]
    archive = {
        "1.0.0", "1.0.1", "1.0.2", "1.0.3", "1.1.0", "1.1.1", "1.1.2b1", "1.1.2",
        "1.1.3b1", "1.1.3", "1.1.4", "1.2.0", "1.2.1", "2.0.0", "2.0.1", "2.0.2",
        *(f"1.1.4b{i}" for i in range(1, 8)),
        *(f"1.2.0b{i}" for i in range(1, 11)),
        *(f"2.0.0b{i}" for i in range(1, 7)),
    }
    assert archive.issubset(versions)
    assert len(versions) == len(set(versions))
    for version in versions:
        section = release_check.extract_section(text, version)
        body = release_check.bilingual_notes(root, text, version)
        if version.startswith("1."):
            repo = make_repo(tmp_path / version, version, text)
            assert release_check.check(repo, f"v{version}") == body == section
        for line in body.splitlines():
            if version in archive and line.startswith("- "):
                assert line.startswith("- **")
                assert line.split("**", 2)[1].endswith(".")
        for line in section.splitlines():
            if line.startswith(("- ", "#### ")):
                assert line in body.splitlines()


@pytest.mark.parametrize("polish", [
    "#### Dodano\n- **Mapa.** Zmiana.", "#### 🔧 Dodano\n- **Mapa.** Zmiana.",
    "- **Mapa.** Zmiana.", "#### Inne\n- **Mapa.** Zmiana.", "#### ➕ Dodano",
    "#### ➕ Dodano\n- 🚏 **Mapa.** Zmiana.", "#### ➕ Dodano\n- **Mapa.** " + "x" * 240,
    "#### 🔧 Naprawiono\n- **Mapa.** Zmiana.",
    "#### ➕ Dodano\n- **Mapa.** Zmiana.\n- **Linia.** Zmiana.",
    "#### ➕ Dodano\n- **Mapa.** Zmiana.\n#### ➕ Dodano\n- **Linia.** Zmiana.",
    "#### 🔧 Naprawiono\n- **Mapa.** Zmiana.\n#### ➕ Dodano\n- **Linia.** Zmiana.",
])
def test_reject_invalid_sections(release_check: ModuleType, tmp_path: Path, polish: str) -> None:
    """Reject malformed or unpaired pending notes before they reach a release branch."""
    text = f"## [Unreleased]\n### Polski\n{polish}\n### English\n#### ➕ Added\n- **Map.** Follow your bus."
    with pytest.raises(release_check.ReleaseCheckError):
        release_check.bilingual_notes(tmp_path, text, "Unreleased")


@pytest.mark.parametrize("changes", ["", "### Polski\n- **Test** PL", "### Polski\n### English",
                                     "### Polski\n- **Test** PL\n### English\n- EN",
                                     "### Polski\n- **Test** PL\n### English\n- **Test** EN\n- **Extra** EN"])
def test_new_betas_require_a_matching_translation(release_check: ModuleType, tmp_path: Path, changes: str) -> None:
    """Missing tag notes, unpaired languages and malformed entries block publishing."""
    repo = make_repo(tmp_path, "2.1.0b1", f"{CHANGELOG}\n## [2.1.0b1]\n{changes}")
    with pytest.raises(release_check.ReleaseCheckError):
        release_check.check(repo, None)


def test_missing_upgrade_instructions_block_release(release_check: ModuleType, tmp_path: Path) -> None:
    """The first stable 2.0 release also needs rollback instructions."""
    repo = make_repo(tmp_path, "2.0.0", "## [2.0.0]\n### Polski\n#### ➕ Dodano\n- **Test** PL\n### English\n#### ➕ Added\n- **Test** EN")
    with pytest.raises(release_check.ReleaseCheckError, match="upgrade instructions"):
        release_check.check(repo, None)


@pytest.mark.parametrize(("pl", "en"), [
    ("Pomagam przywrócić odjazdy.", "Departures are back."),
    ("Poprawiłem zegar.", "The clock works again."),
    ("Dodajemy mapę.", "The map is available."),
    ("Dodałam mapę.", "The map is available."),
    ("Usunęliśmy błąd.", "The issue is resolved."),
    ("Mapa jest dostępna.", "I added a map."),
    ("Mapa jest dostępna.", "We’ve added a map."),
    ("Mapa jest dostępna.", "Our map is available."),
])
def test_release_rejects_first_person(release_check: ModuleType, tmp_path: Path, pl: str, en: str) -> None:
    """Check each language independently with otherwise valid notes."""
    text = (
        f"## [2.1.0]\n### Polski\n#### ➕ Dodano\n- **Mapa.** {pl}\n"
        f"### English\n#### ➕ Added\n- **Map.** {en}"
    )
    repo = make_repo(tmp_path, "2.1.0", text)
    with pytest.raises(release_check.ReleaseCheckError, match="first person"):
        release_check.check(repo, None)
