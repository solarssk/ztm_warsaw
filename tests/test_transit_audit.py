"""Check the daily audit offline with changes and malformed provider records."""

from scripts.transit_audit import audit


def test_audit_reports_deltas_and_schema_loss():
    sign = dict(name="Łąka", stopCode="01", stopId="pl-Warszawa_123401", lat=52.2, lon=21)
    changed = dict(sign, stopId="pl-Warszawa_223401")
    snapshot, report = audit([sign, changed, dict(sign, stopId="pl-Warszawa_bad"),
                              dict(sign, stopId="pl-Polish-Trains_foo")],
                             {"old": []}, {"stops": [["test", "warsaw", "Laka", "01"]]})
    assert report["unknown"] == ["pl-Warszawa_bad"]
    assert report["ambiguous"] == [["laka", "01"]]
    assert report["zbiorkom"] == []
    assert not report["lost"]
    assert set(report["changes"]) == {"old", *snapshot}
    assert "Rail platform without station" in report["errors"]
    assert any("Unexpected count" in error for error in report["errors"])
    assert audit([sign, sign], {}, None)[1]["errors"][-1] == "Duplicate stop identifiers"
