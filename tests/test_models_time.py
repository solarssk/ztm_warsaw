"""Check calendar boundaries and labels in Warsaw."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.ztm_warsaw.models import (
    next_warsaw_midnight,
)

WARSAW = ZoneInfo("Europe/Warsaw")
FRI = date(2026, 10, 16)


def local(moment):
    """A moment as 'YYYY-MM-DD HH:MM' on the Warsaw clock."""
    return moment.astimezone(WARSAW).strftime("%Y-%m-%d %H:%M")


def warsaw(text):
    """A Warsaw-time moment from 'YYYY-MM-DD HH:MM'."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=WARSAW)
def test_the_next_midnight_in_warsaw_is_one_second_past_it():
    assert next_warsaw_midnight(warsaw("2026-10-16 23:50")) == warsaw("2026-10-17 00:00") + timedelta(seconds=1)



@pytest.mark.parametrize(
    ("departure", "label"),
    [
        ("2026-10-17 12:00", "today"),
        ("2026-10-18 00:30", "tomorrow"),
        ("2026-10-16 23:50", "yesterday"),
        ("2026-10-20 08:00", "Tue"),
    ],
)
def test_the_day_of_a_departure_is_named_in_warsaw_dates(departure, label):
    from custom_components.ztm_warsaw.sensor import _friendly_day

    assert _friendly_day(warsaw(departure), warsaw("2026-10-17 12:00")) == label


def test_a_reading_without_a_moment_has_no_day_label():
    from custom_components.ztm_warsaw.sensor import NOT_AVAILABLE, _friendly_day

    assert _friendly_day(None, warsaw("2026-10-17 12:00")) == NOT_AVAILABLE


def test_a_reading_without_a_usable_time_has_no_moment():
    """``moment`` is for the departures of a timetable, which all have one; a reading without one says so loudly."""
    import pytest

    from custom_components.ztm_warsaw.models import ZTMDepartureDataReading

    with pytest.raises(ValueError):
        ZTMDepartureDataReading(czas="junk").moment
