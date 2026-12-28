"""Keep future Core checks distinct from required stable and minimum checks."""

from tests.compat.preview import active_beta, select
import pytest


def test_preview_selection_excludes_released_or_withdrawn_builds():
    wheel = {"yanked": False, "packagetype": "bdist_wheel"}
    index = {name: [wheel] for name in ("2026.12.3", "2026.12.0b1", "2027.1.0.dev0", "2027.1.0rc1")}
    assert active_beta(index) is None
    index.update({"2027.1.0b9": [wheel], "2027.1.0b10": [wheel],
                  "2027.1.0b11": [dict(wheel, yanked=True)], "2027.2.0b0": []})
    assert active_beta(index) == "2027.1.0b10"
    index["2027.1.0"] = [wheel]
    assert active_beta(index) is None


def test_preview_checkout_requires_dev_build(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "upstream-core"
    folder.mkdir()
    manifest = folder / "pyproject.toml"
    manifest.write_text('[project]\nversion = "2027.1.0.dev0"')
    assert select("dev") == "2027.1.0.dev0"
    manifest.write_text('[project]\nversion = "2027.1.0"')
    with pytest.raises(ValueError, match="development"):
        select("dev")
    with pytest.raises(ValueError, match="channel"):
        select("other")
