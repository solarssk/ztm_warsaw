"""Offline checks for the public README chart and the isolated data branch."""

from datetime import date
from io import BytesIO
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest
import yaml

from scripts import installation_history as stats

TODAY = date(2026, 12, 28)
URL = "https://raw.githubusercontent.com/solarssk/ztm_warsaw/refs/heads/docs/installation-stats/installations.svg"


def test_repeated_observations_replace_only_the_last_day(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    stats.HISTORY.write_text('{"2025-04-23": 1}', encoding="utf-8")
    totals = iter((38, 37, 37))

    def response(request, timeout):
        """Check the official source and return a small synthetic daily aggregate."""
        assert request.full_url == stats.SOURCE
        assert timeout == 20
        return BytesIO(json.dumps({"ztm_warsaw": {"total": next(totals)}}).encode())

    monkeypatch.setattr(stats, "urlopen", response)
    stats.main()
    assert "38</text>" in stats.CHART.read_text(encoding="utf-8")
    stats.main()
    latest = stats.CHART.read_text(encoding="utf-8")
    totals_by_date = json.loads(stats.HISTORY.read_text(encoding="utf-8"))
    assert totals_by_date["2025-04-23"] == 1
    assert totals_by_date[max(totals_by_date)] == 37
    stats.main()
    assert stats.CHART.read_text(encoding="utf-8") == latest


@pytest.mark.parametrize("payload", [b"{}", b"broken", b'{"ztm_warsaw":{"total":0}}', b'{"ztm_warsaw":{"total":true}}'])
def test_invalid_observation_leaves_both_files_intact(tmp_path, monkeypatch, payload):
    monkeypatch.chdir(tmp_path)
    original = '{"2025-04-23": 1}'
    stats.HISTORY.write_text(original, encoding="utf-8")
    stats.CHART.write_text("last chart", encoding="utf-8")
    monkeypatch.setattr(stats, "urlopen", lambda *args, **kwargs: BytesIO(payload))
    with pytest.raises((KeyError, ValueError)):
        stats.main()
    assert stats.HISTORY.read_text(encoding="utf-8") == original
    assert stats.CHART.read_text(encoding="utf-8") == "last chart"


def test_series_preserves_real_gaps_and_rescales_after_a_new_peak():
    rows = stats.series({"2026-12-24": 38, "2026-12-25": 37, "2026-12-27": 52}, TODAY, 49)
    svg = ET.fromstring(stats.render(rows))
    line = svg.find(".//*[@class='series']")
    assert line.get("d").count("M") == 2
    assert svg.find(".//*[@class='value']").text == "49"
    assert "2026-12-28" in "".join(svg.itertext())
    assert stats._ceiling(max(rows.values())) >= 52
    with pytest.raises(ValueError):
        stats.series({"2026-12-29": 53}, TODAY, 49)


def test_chart_is_shared_and_never_published_to_main_or_from_a_pull_request():
    root = Path(__file__).resolve().parents[1]
    readmes = list(root.glob("README*.md"))
    assert len(readmes) == 8
    for readme in readmes:
        assert readme.read_text(encoding="utf-8").count(URL) == 1
    workflow = yaml.safe_load((root / ".github/workflows/installation-history.yml").read_text(encoding="utf-8"))
    assert set(workflow[True]) == {"push", "workflow_dispatch", "schedule"}
    assert workflow[True]["schedule"] == [{"cron": "17 17 * * *"}]
    assert workflow["permissions"] == {}
    job = workflow["jobs"]["publish"]
    assert "github.ref == 'refs/heads/main'" in job["if"]
    assert "HEAD:refs/heads/docs/installation-stats" in job["steps"][-1]["run"]
    assert "--force" not in job["steps"][-1]["run"]
