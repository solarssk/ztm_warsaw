"""Geographic distance checks."""

import math
from custom_components.ztm_warsaw.providers.vehicles import distance_m


def test_distances_are_in_metres():
    assert distance_m(52.0, 21.0, 52.0, 21.0) == 0
    one_degree = distance_m(52.0, 21.0, 53.0, 21.0)
    assert math.isclose(one_degree, 111_195, rel_tol=0.01)
