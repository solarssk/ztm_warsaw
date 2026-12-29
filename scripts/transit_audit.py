"""Replay a regional snapshot against the shipped search and compare the last good run."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/ztm_warsaw/providers"))
import catalog  # noqa: E402


def audit(rows, previous, other):
    """Report exact lookup failures independently of optional third-party coverage."""
    entries = catalog.build(rows)
    snapshot = {p.ident: [p.name, p.code, p.lat, p.lon] for p in entries}
    counts = Counter(p.ident.split("_")[0] for p in entries)
    errors = []
    for prefix, minimum in [(catalog.CITY, 6000), (catalog.WKD, 20), (catalog.RAIL, 300)]:
        old = sum(key.startswith(prefix) for key in previous)
        if counts[prefix[:-1]] < max(minimum, old * 0.95):
            errors.append("Unexpected count for " + prefix)
    if len(snapshot) != len(entries):
        errors.append("Duplicate stop identifiers")
    missing = [r["stopId"] for r in rows if r["stopId"].startswith(catalog.CITY)
               and r["stopId"] not in snapshot and not r["stopId"].startswith(catalog.CITY + "R-")
               and "REGIONAL_RAIL" not in r.get("modes", [])]
    if missing:
        errors.append("Unrecognized WTP stops")
    queries = defaultdict(set)
    signs = defaultdict(set)
    for p in entries:
        queries[p.name].add(p.ident)
        if p.group:
            queries[p.group].add(p.ident)
            queries[f"{p.name} {p.code}"].add(p.ident)
            signs[p.key, p.code].add(p.group)
    lost = {}
    for query, expected in queries.items():
        absent = expected.difference(p.ident for p in catalog.find(entries, query))
        if absent:
            lost[query] = sorted(absent)
    if lost:
        errors.append("Unreachable catalog entries")
    if any(r["stopId"].startswith(catalog.RAIL) and not r.get("parentId") for r in rows):
        errors.append("Rail platform without station")
    changes = {key: [previous.get(key), snapshot.get(key)] for key in previous.keys() | snapshot.keys()
               if previous and previous.get(key) != snapshot.get(key)}
    report = dict(counts=counts, queries=len(queries), errors=errors, lost=lost, unknown=missing,
                  ambiguous=[list(k) for k, groups in signs.items() if len(groups) > 1], changes=changes)
    report["zbiorkom"] = compare(entries, other)
    return snapshot, report


def compare(entries, other):
    """Compare names and numbers only, without using the optional feed as a gate."""
    try:
        keys = {(catalog.normalize(row[2]), row[3]) for row in other["stops"] if row[1] == "warsaw"}
    except (TypeError, KeyError, IndexError, AttributeError):
        return "Unavailable"
    return [p.ident for p in entries if p.group and (p.key, p.code) not in keys]


def read(path, default):
    """Treat an absent baseline or optional data source separately from the required map."""
    try:
        return json.loads(Path(path).read_bytes())
    except (FileNotFoundError, ValueError):
        return default


def main():
    """Produce data artifacts and a short summary without publishing provider strings as commands."""
    snapshot, report = audit(json.loads(Path("map.json").read_bytes()),
                             read("previous/catalog.json", {}), read("other.json", None))
    Path("catalog.json").write_text(json.dumps(snapshot, sort_keys=True))
    Path("report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"Checked {len(snapshot)} records and {report['queries']} searches. "
          f"Changes: {len(report['changes'])}. Ambiguous signs: {len(report['ambiguous'])}.")
    print(*report["errors"], sep="\\n")
    return int(bool(report["errors"]))


if __name__ == "__main__":
    sys.exit(main())
