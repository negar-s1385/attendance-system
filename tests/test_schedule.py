from app.models import Employee
from app.services.schedule import DAY, Calendar


def test_schedule(scheduled, app):
    c = scheduled
    assert (
        c.post(
            "/assign",
            data={
                "employees": [2],
                "shift_id": 2,
                "day": "2026-03-03",
                "until": "2026-03-03",
            },
        ).status_code
        == 302
    )
    assert (
        c.post("/holidays", data={"day": "2026-03-05", "name": "تعطیل"}).status_code
        == 302
    )
    assert c.post("/shifts/1", data={}, follow_redirects=True).status_code == 200
    with app.app_context():
        d = app.config["NOW"].date()
        a, b = Employee.query.all()
        cal = Calendar([1, 2], d, d + 3 * DAY)
        assert cal.shift(a, d + DAY).id == 1
        assert [cal.shift(b, d + i * DAY).id for i in range(3)] == [1, 2, 1]
        assert not cal.shift(a, d + 3 * DAY)
