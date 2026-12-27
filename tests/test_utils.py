"""The icon of a line by its number."""

import pytest

from custom_components.ztm_warsaw.utils import get_line_icon, get_line_type


@pytest.mark.parametrize(
    ("line", "icon"),
    [
        ("5", "mdi:tram"),
        ("18", "mdi:tram"),
        ("S1", "mdi:train"),
        ("S12", "mdi:train"),
        ("M1", "mdi:train-variant"),
        ("151", "mdi:bus"),
        ("N25", "mdi:bus"),
        ("L-1", "mdi:bus"),
        ("523", "mdi:bus"),
        ("ZZZ", "mdi:bus"),
    ],
)
def test_line_icons(line, icon):
    assert get_line_icon(line) == icon


@pytest.mark.parametrize(("line", "mode", "expected"), [
    ("5", "TRAM", "Tram line"), ("5", None, "Tram line"),
    ("M1", "SUBWAY", "Metro line"), ("M1", None, "Metro line"),
    ("S4", "SUBURBAN", "Urban rail"), ("S4", None, "Urban rail"),
    ("WKD", None, "Urban rail"), ("R1", None, "Regional rail"),
    ("R1", "REGIONAL_RAIL", "Regional rail"), ("R1", "REGIONAL_FAST_RAIL", "Regional rail"),
    ("1", "LONG_DISTANCE", "Rail"), ("1", "HIGHSPEED_RAIL", "Rail"), ("1", "RAIL", "Rail"), ("EN406", "NIGHT_RAIL", "Rail"),
    ("5", "BUS", "Normal bus"), ("M1", "BUS", "Normal bus"), ("S4", "BUS", "Normal bus"),
    ("T1", "BUS", "Normal bus"), ("R1", "BUS", "Normal bus"), ("WKD", "BUS", "Normal bus"),
    ("N25", "BUS", "Night bus"), ("Q1", "BUS", "Normal bus"), ("Q1", None, "unknown"),
    ("151", None, "Normal bus"), ("5", "UNKNOWN", "Fast bus"),
])
def test_provider_mode_takes_precedence(line, mode, expected):
    assert get_line_type(line, mode) == expected
