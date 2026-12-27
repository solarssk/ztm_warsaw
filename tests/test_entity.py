"""The helpers every entity of a stop shares (entity.py): they never raise, whatever the coordinator holds."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from custom_components.ztm_warsaw import entity


class _Broken:
    """A coordinator whose data cannot be read."""

    def __init__(self, error):
        """Remember which error reading the data raises."""
        self._error = error

    @property
    def data(self):
        """Raise instead of giving data."""
        raise self._error


def test_the_stop_record_is_empty_when_there_is_no_coordinator_or_no_data():
    assert entity.stop_info_of(None) == {}
    assert entity.stop_info_of(SimpleNamespace(data=None)) == {}
    assert entity.stop_info_of(SimpleNamespace(data=SimpleNamespace(stop_info=None))) == {}


@pytest.mark.parametrize("error", [AttributeError("no data"), TypeError("not a timetable")])
def test_the_stop_record_is_empty_when_reading_the_data_fails(error):
    assert entity.stop_info_of(_Broken(error)) == {}


def test_the_stop_record_is_what_the_data_holds():
    assert entity.stop_info_of(SimpleNamespace(data=SimpleNamespace(stop_info={"nazwa_zespolu": "Rondo Daszyńskiego"}))) == {"nazwa_zespolu": "Rondo Daszyńskiego"}


@pytest.mark.parametrize("info", [{}, {"szer_geo": "nan", "dlug_geo": "21"}, {"szer_geo": 95, "dlug_geo": 0}])
def test_invalid_stop_has_no_pin(info):
    assert entity.stop_place(info) is None
