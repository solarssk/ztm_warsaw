"""Checks that the release bookkeeping agrees with itself, and writes the release notes.

Two callers:

* CI, on every pull request and push (no RELEASE_TAG): the version in
  custom_components/ztm_warsaw/manifest.json must have a CHANGELOG.md section with
  real content, so a release commit that forgets one of the two fails at review
  time instead of at tag time.
* a release workflow, on a version tag (RELEASE_TAG is the pushed tag): additionally
  the tag must be ``v`` + the manifest version, and the notes are written to
  NOTES_OUT for ``gh release create --notes-file``. A RELEASE_TAG that is set but
  empty is an error, not a request to skip the tag check.

From 2.0 onward each version, including each beta, has its own Polish and English
section. Archived bilingual 1.x notes stand alone. Original English-only files still support release intros.

Messages are built from constants only. The tag arrives from the environment and
is never echoed, so nothing here can be turned into a workflow command.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path

MANIFEST = Path("custom_components/ztm_warsaw/manifest.json")
INTRO_DIR = Path("docs/releases")  # the message that opens the notes of a release, one file per version
CHANGELOG = Path("CHANGELOG.md")

STABLE_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
BETA_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+b[0-9]+")
# A link reference definition: up to three spaces, [label]:, a destination, an optional title.
LINK_REFERENCE = re.compile(r"""^ {0,3}\[[^\]]+\]:[ \t]*<?\S+>?(?:[ \t]+(?:"[^"]*"|'[^']*'|\([^)]*\)))?[ \t]*$""")
# A comment that is never closed hides the rest of the section, as Markdown renders it.
HTML_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL)
SECTION_END = re.compile(r"^ {0,3}#{1,2}(?:[ \t]|$)")


class ReleaseCheckError(Exception):
    """A check failed. The message is a constant and never contains input values."""


def has_content(section: str) -> bool:
    """True if the section holds at least one line that is not blank, a heading or a comment.

    A Keep a Changelog skeleton (headings only) or a TODO comment is not release notes.
    """
    text = HTML_COMMENT.sub("", section)
    return any(line.strip() and not line.lstrip().startswith("#") for line in text.split("\n"))


def extract_section(changelog: str, name: str) -> str:
    """Return the trimmed body of the ``## [name]`` section, or an empty string.

    The heading is ``## [name]`` (brackets may be backslash-escaped), followed by nothing,
    whitespace or a link; ``## [1.2.0]suffix`` is another heading. The section ends at
    the next level-1 or level-2 heading. Link reference definitions
    (``[1.2.0]: https://...``) are not notes and are dropped. A section with no
    real content (see ``has_content``) counts as empty.
    """
    lines = changelog.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    heading = re.compile(rf"^ {{0,3}}##[ \t]+\\?\[{re.escape(name)}\\?\](?:[ \t(\[].*)?$")
    start = next((i for i, line in enumerate(lines) if heading.match(line)), None)
    if start is None:
        return ""
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if SECTION_END.match(lines[i]):
            end = i
            break
    body = "\n".join(line for line in lines[start + 1 : end] if not LINK_REFERENCE.match(line)).strip()
    return body if has_content(body) else ""


def check(root: Path, tag: str | None) -> str:
    """Validate the bookkeeping under ``root`` and return the release notes."""
    try:
        version = json.loads((root / MANIFEST).read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise ReleaseCheckError("manifest.json is missing, not valid JSON, or has no version.") from err

    if not isinstance(version, str) or not (
        STABLE_VERSION.fullmatch(version) or BETA_VERSION.fullmatch(version)
    ):
        raise ReleaseCheckError("manifest.json version is not X.Y.Z or X.Y.ZbN.")

    if tag is not None and tag != f"v{version}":
        raise ReleaseCheckError(
            "The pushed tag is not v + the manifest.json version. Bump the version in the release commit and re-tag."
        )

    try:
        changelog = (root / CHANGELOG).read_text(encoding="utf-8")
    except OSError as err:
        raise ReleaseCheckError("CHANGELOG.md is missing.") from err

    if not version.startswith("1."):
        return bilingual_notes(root, changelog, version)

    notes = extract_section(changelog, version)
    if not notes and BETA_VERSION.fullmatch(version):
        notes = extract_section(changelog, "Unreleased")
    if not notes:
        raise ReleaseCheckError(
            "CHANGELOG.md has no section with real content for the manifest.json version "
            "(a legacy beta can use [Unreleased]). Move the Unreleased notes under the version heading."
        )
    if notes.startswith("### Polski\n"):
        return _render_notes(root, notes, version)
    return _with_intro(root, version, notes)


def _languages(text: str) -> tuple[list[str], list[str]]:
    """Separate the two language sections before formatting the release."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines[:1] != ["### Polski"] or "### English" not in lines:
        raise ReleaseCheckError("Expected ### Polski followed by ### English.")
    split = lines.index("### English")
    polish, english = lines[1:split], lines[split + 1:]
    return polish, english


def check_voice(polish: str, english: str) -> None:
    """Catch common first-person forms in new notes without rewriting historical releases."""
    if re.search(
        r"(?i)\b(?:ja|mnie|mi|mną|mój|moj\w*|my|nas|nam|nami|nasz\w*|\w+(?:łam|[aąeęioyóu]łem|liśmy|łyśmy)"
        r"|(?:pomaga|poprawia|zmienia|naprawia|wprowadza|usuwa|przywraca|ogranicza|zaprasza)m(?:y)?|dodaj(?:ę|emy))\b",
        polish,
    ) or re.search(r"(?i)\b(?:i|me|my|mine|myself|we|us|our|ours|ourselves)\b", english):
        raise ReleaseCheckError("Describe the change without using the first person in Polish or English.")


def _lists(text: str) -> tuple[list[str], list[str]]:
    """Read the original 2.0 migration guide and historical beta lists."""
    polish, english = _languages(text)
    if not 1 <= len(polish) <= 5 or len(polish) != len(english):
        raise ReleaseCheckError("Provide one to five matching entries in each language.")
    for line in polish + english:
        if not line.startswith("- **") or "**" not in line[4:] or len(line) > 240:
            raise ReleaseCheckError("Use one short bullet with a bold title per change.")
    return polish, english


CATEGORIES = (
    ("⚠️ Przy aktualizacji", "⚠️ Adopter action"),
    ("➕ Dodano", "➕ Added"),
    ("🔄 Zmieniono", "🔄 Changed"),
    ("⏳ Wycofywane", "⏳ Deprecated"),
    ("➖ Usunięto", "➖ Removed"),
    ("🔧 Naprawiono", "🔧 Fixed"),
    ("🔒 Bezpieczeństwo", "🔒 Security"),
    ("ℹ️ Znane ograniczenia", "ℹ️ Known limitations"),
)
ENTRY = re.compile(r"- \*\*[^*]{2,70}\*\*.*\S")


def _groups(lines: list[str], language: int) -> dict[int, list[str]]:
    """Keep Markdown bullets in source order and reject empty, repeated or unknown sections."""
    headings = {f"#### {pair[language]}": index for index, pair in enumerate(CATEGORIES)}
    groups: dict[int, list[str]] = {}
    current = -1
    for line in lines:
        if line in headings:
            if headings[line] <= current:
                raise ReleaseCheckError("Use each category once in the documented order.")
            current = headings[line]
            groups[current] = []
        elif current < 0 or len(line) > 240 or not ENTRY.fullmatch(line):
            raise ReleaseCheckError("Use a category and a short bullet with a bold title for each change.")
        else:
            groups[current].append(line)
    if not groups or not all(groups.values()):
        raise ReleaseCheckError("Omit empty categories and provide at least one change.")
    return groups


def _render_language(groups: dict[int, list[str]], language: int) -> str:
    """Preserve every category and entry from the changelog in the GitHub release."""
    return "\n\n".join(
        f"#### {CATEGORIES[key][language]}\n\n" + "\n".join(items)
        for key, items in groups.items()
    )


def _upgrade_steps(root: Path) -> tuple[list[str], list[str]]:
    """Keep the original rollback instructions available for 2.0.0 and its betas."""
    try:
        guide = (root / INTRO_DIR / "upgrade-2.0.md").read_text(encoding="utf-8")
    except OSError as err:
        raise ReleaseCheckError("Missing 2.0 upgrade instructions.") from err
    return _lists(guide)


def bilingual_notes(root: Path, changelog: str, version: str) -> str:
    """Check the same bilingual Markdown for pending changes, betas and stable releases."""
    return _render_notes(root, extract_section(changelog, version), version)


def _render_notes(root: Path, notes: str, version: str) -> str:
    """Validate the selected section even when a legacy beta uses Unreleased."""
    polish, english = _languages(notes)
    check_voice(" ".join(polish), " ".join(english))
    pl = _groups(polish, 0)
    en = _groups(english, 1)
    if pl.keys() != en.keys() or any(len(pl[key]) != len(en[key]) for key in pl):
        raise ReleaseCheckError("Match the categories and number of changes in both languages.")
    if version.split("b")[0] == "2.0.0":
        pl_steps, en_steps = _upgrade_steps(root)
        pl = {0: pl_steps + pl.pop(0, []), **pl}
        en = {0: en_steps + en.pop(0, []), **en}
    if version.startswith("1."):
        return notes
    base = f"https://github.com/solarssk/ztm_warsaw/blob/v{version}"
    return "\n\n".join([
        "### Polski", _render_language(pl, 0), f"[Instrukcja]({base}/README.pl.md)",
        "---", "### English", _render_language(en, 1), f"[Setup guide]({base}/README.md)",
    ])


def _with_intro(root: Path, version: str, notes: str) -> str:
    """The notes with the release's own message in front of them, when ``docs/releases/<version>.md`` has one."""
    try:
        intro = (root / INTRO_DIR / f"{version}.md").read_text(encoding="utf-8").strip()
    except OSError:
        return notes
    return f"{intro}\n\n---\n\n## Full list of changes\n\n{notes}" if intro else notes


def main(env: Mapping[str, str] | None = None, root: Path | None = None) -> int:
    """Run the check for the CI or release workflow, using RELEASE_TAG from the environment, and write the notes to NOTES_OUT if that is set; 0 if everything agrees, 1 with a message if not. The environment and root are parameters so that tests can replace them."""
    env = os.environ if env is None else env
    # Unset means a pull request run. Set but empty is passed on as-is and fails the
    # tag comparison, so an empty expression in a release workflow cannot skip the check.
    tag = env.get("RELEASE_TAG")
    try:
        notes = check(root or Path("."), tag)
    except ReleaseCheckError as err:
        print(f"release-check: {err}", file=sys.stderr)
        return 1
    notes_out = env.get("NOTES_OUT")
    if notes_out:
        try:
            Path(notes_out).write_text(f"{notes}\n", encoding="utf-8")
        except OSError:
            print("release-check: the release notes file could not be written.", file=sys.stderr)
            return 1
    print("release-check: manifest.json version, tag and CHANGELOG.md agree.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
