from app.models import Location
from app.services.geo import check, distance


def test_geo():
    p = Location(lat=0, lon=0, radius=100)
    assert 111194 < distance(0, 0, 1, 0) < 111196
    assert not check(p, 0, 0, 1)
    assert (
        check(p, 0, 0.001, 1) and check(p, 0, 0, 101) and check(p, float("nan"), 0, 10)
    )
