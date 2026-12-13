from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from conftest import login

from app.models import Attendance, Punch, Shift
from app.services.metrics import calculate


def post(c, k="arrival", **kw):
    return c.post(
        "/punch",
        data={"kind": k, "lat": 35, "lon": 51, "location": 1, "accuracy": 10, **kw},
    ).status_code


def test_punch(scheduled, app):
    c = app.test_client()
    login(c)
    assert post(c, lat=34) == post(c, accuracy=101) == 422
    assert post(c, at="1990-01-01") == 302
    assert post(c) == 422
    app.config["NOW"] = datetime(2026, 3, 2, 18)
    other = app.test_client()
    login(other, "sara")
    assert post(other, "departure") == 422
    assert post(c, "departure") == 302 and post(c, "departure") == 422
    with app.app_context():
        r = Attendance.query.one()
        assert (r.late, r.early, r.extra, r.worked) == (10, 0, 60, 495)
        assert Punch.query.count() == 2 and r.arrival.year == 2026


def test_night(scheduled, app):
    scheduled.post(
        "/assign", data={"employees": [1], "shift_id": 2, "day": "2026-03-02"}
    )
    c = app.test_client()
    login(c)
    app.config["NOW"] = datetime(2026, 3, 2, 22)
    assert post(c) == 302
    app.config["NOW"] = datetime(2026, 3, 3, 5, 30)
    assert post(c, "departure") == 302
    with app.app_context():
        r = Attendance.query.one()
        assert r.day.day == 2 and r.worked == 420 and r.early == 30


def test_concurrent(scheduled, app):
    clients = [app.test_client(), app.test_client()]
    for c in clients:
        login(c)
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(post, clients)) == [302, 422]
    with app.app_context():
        assert Attendance.query.count() == Punch.query.count() == 1


def test_edges():
    t = datetime(2026, 1, 1, 9)
    s = Shift(
        start=t.time(), end=t.replace(hour=17).time(), rest=30, grace=5, overtime=False
    )
    r = Attendance(
        day=t.date(),
        shift=s,
        arrival=t + timedelta(minutes=5),
        departure=t + timedelta(minutes=10),
    )
    calculate(r)
    assert r.late == r.worked == r.extra == 0
    r.departure = t + timedelta(hours=9)
    calculate(r)
    assert r.extra == 0
    s.overtime = True
    calculate(r)
    calculate(r)
    assert r.extra == 60


def test_last_minute(app, scheduled):
    c = app.test_client()
    login(c)
    app.config["NOW"] = datetime(2026, 3, 2, 14, 0, 59)
    assert post(c) == 302
    app.config["NOW"] = datetime(2026, 3, 2, 21, 1)
    assert post(c, "departure") == 422
