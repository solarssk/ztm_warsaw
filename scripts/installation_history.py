"""Refresh the README chart from public Home Assistant installation totals.

Run in the data branch's working directory. The initial daily series comes
from https://ha-analytics.vaskivskyi.com/history/ztm_warsaw/total.json.
Subsequent observations go straight to Home Assistant Analytics.
"""

from datetime import UTC, date, datetime, timedelta
import json
from pathlib import Path
from urllib.request import Request, urlopen

SOURCE = "https://analytics.home-assistant.io/custom_integrations.json"
HISTORY = Path("history.json")
CHART = Path("installations.svg")


def _count(value: object) -> int:
    """Reject missing, malformed and empty results before changing the published history."""
    if type(value) is not int or value < 1:
        raise ValueError("Expected a positive installation count")
    return value


def observe() -> int:
    """Only request public aggregate data. The tracker never contacts a user's instance."""
    request = Request(SOURCE, headers={"User-Agent": "ztm_warsaw (+https://github.com/solarssk/ztm_warsaw)"})
    with urlopen(request, timeout=20) as response:
        payload = json.loads(response.read(4 * 1024 * 1024))
    return _count(payload["ztm_warsaw"]["total"])


def series(history: dict[str, int], today: date, count: int) -> dict[date, int]:
    """Record one observation per UTC date, preserving gaps and refusing clock regressions."""
    rows = {date.fromisoformat(day): _count(total) for day, total in history.items()}
    if not rows or max(rows) > today:
        raise ValueError("History missing or dated in the future")
    rows[today] = _count(count)
    return dict(sorted(rows.items()))


def _ceiling(maximum: int) -> int:
    """Give the vertical axis four evenly spaced intervals with readable integer ticks."""
    magnitude = 10 ** max(0, len(str(maximum)) - 2)
    return next(4 * step * magnitude for step in (1, 2, 5, 10, 15, 20, 25) if 4 * step * magnitude >= maximum)


def render(rows: dict[date, int]) -> str:
    """Trace changes at their real dates and label the latest observation in the SVG itself."""
    first, last = min(rows), max(rows)
    span = (last - first).days
    top = _ceiling(max(rows.values()))

    def x(day: date) -> float:
        """Leave room for the first date and last count on both desktop and mobile."""
        return round(76 + 754 * (day - first).days / max(1, span), 2)

    def y(value: int) -> float:
        """Measure installations from zero, including any dips in usage."""
        return round(236 - 200 * value / top, 2)

    segments = []
    areas = []
    previous = None
    for day, count in sorted(rows.items()):
        if previous is None or (day - previous).days > 1:
            segments.append(f"M{x(day)} {y(count)}")
            areas.append(f"M{x(day)} 236 V{y(count)}")
        elif count != rows[previous]:
            change = f"H{x(day)} V{y(count)}"
            segments.append(change)
            areas.append(change)
        if day == last or day + timedelta(days=1) not in rows:
            segments.append(f"H{x(day)}")
            areas.append(f"H{x(day)} V236 Z")
        previous = day
    grid = []
    for value in range(0, top + 1, top // 4):
        grid.append(f'  <path class="grid" d="M76 {y(value)} H830"/>')
        grid.append(f'  <text text-anchor="end" x="59" y="{y(value) + 5}">{value}</text>')
    ticks = sorted({first + timedelta(days=span * n // 4) for n in range(5)})
    for tick in ticks:
        label = tick.isoformat() if tick in (first, last) else tick.strftime("%Y-%m")
        grid.append(f'  <text text-anchor="middle" x="{x(tick)}" y="273">{label}</text>')
    latest = rows[last]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="944" height="300" viewBox="0 0 944 300" role="img" aria-labelledby="title">
  <title id="title">Home Assistant Analytics · ztm_warsaw · {first} – {last} · {latest}</title>
  <style>
    text {{ font: 16px system-ui, sans-serif; font-variant-numeric: tabular-nums; fill: #475569 }}
    .surface {{ fill: #fff; stroke: #d7e1eb }}
    .grid {{ stroke: #dce5ef }}
    .series {{ stroke: #066fd1 }}
    .point {{ fill: #066fd1; stroke: white; stroke-width: 3 }}
    .value {{ font-size: 20px; font-weight: bold; fill: #075caa }}
    @media (prefers-color-scheme: dark) {{
      text {{ fill: #bfd0e1 }}
      .surface {{ fill: #101923; stroke: #334455 }}
      .grid {{ stroke: #304357 }}
      .series {{ stroke: #55bfff }}
      .point {{ fill: #55bfff; stroke: #101923 }}
      .value {{ fill: #79ceff }}
    }}
  </style>
  <rect class="surface" x=".5" y=".5" width="943" height="299" rx="14"/>
{chr(10).join(grid)}
  <defs>
    <linearGradient id="wash" x1="0" x2="0" y1="0" y2="1">
      <stop stop-color="#159bea" stop-opacity=".26"/>
      <stop offset="1" stop-color="#159bea" stop-opacity=".035"/>
    </linearGradient>
  </defs>
  <path fill="url(#wash)" d="{' '.join(areas)}"/>
  <path class="series" fill="none" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" d="{' '.join(segments)}"/>
  <circle class="point" cx="{x(first)}" cy="{y(rows[first])}" r="5"/>
  <circle class="point" cx="{x(last)}" cy="{y(latest)}" r="7"/>
  <text class="value" x="{x(last) + 15}" y="{y(latest) + 7}">{latest}</text>
</svg>
"""


def main() -> None:
    """Produce both files before the workflow attempts a single atomic Git update."""
    history = json.loads(HISTORY.read_text(encoding="utf-8"))
    rows = series(history, datetime.now(UTC).date(), observe())
    chart = render(rows)
    data = {day.isoformat(): count for day, count in rows.items()}
    HISTORY.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    CHART.write_text(chart, encoding="utf-8")


if __name__ == "__main__":
    main()
