from conftest import login
from test_punch import post

from app.models import Attendance, Audit, Correction, Punch


def test_review(app, scheduled):
    c = app.test_client()
    login(c)
    post(c)
    data = {
        "day": "2026-03-02",
        "kind": "arrival",
        "time": "09:00",
        "reason": "دلیل شخصی",
    }
    assert c.post("/corrections", data=data).status_code == 302
    assert c.post("/corrections", data=data).status_code == 409
    other = app.test_client()
    login(other, "sara")
    assert "دلیل شخصی" not in other.get("/corrections").text
    assert c.post("/corrections/1", data={"status": "Approved"}).status_code == 403
    assert (
        scheduled.post(
            "/corrections/1", data={"status": "Approved"}, follow_redirects=True
        ).status_code
        == 200
    )
    assert (
        scheduled.post(
            "/corrections/1", data={"status": "Rejected", "decision": "x"}
        ).status_code
        == 422
    )
    assert other.post("/corrections", data=data).status_code == 302
    assert (
        scheduled.post("/corrections/2", data={"status": "Rejected"}).status_code == 422
    )
    assert (
        scheduled.post(
            "/corrections/2", data={"status": "Rejected", "decision": "تداخل"}
        ).status_code
        == 302
    )
    assert "تداخل" in other.get("/corrections").text
    with app.app_context():
        r = Attendance.query.one()
        x = Correction.query.first()
        assert (
            r.late == 0
            and r.corrected
            and r.arrival == x.proposed
            and x.previous == Punch.query.one().at
        )
        assert (
            x.reviewed
            and x.reviewer == 1
            and Audit.query.filter_by(action="تأیید اصلاح").one()
        )


def test_forgot_both_night(app, scheduled):
    from datetime import datetime

    scheduled.post(
        "/assign", data={"employees": [1], "shift_id": 2, "day": "2026-03-02"}
    )
    c = app.test_client()
    login(c)
    app.config["NOW"] = datetime(2026, 3, 3, 7)
    for i, (kind, time) in enumerate([("arrival", "22:01"), ("departure", "06:15")], 1):
        assert (
            c.post(
                "/corrections",
                data={
                    "kind": kind,
                    "day": "2026-03-02",
                    "time": time,
                    "reason": "فراموشی",
                },
            ).status_code
            == 302
        )
        assert (
            scheduled.post(f"/corrections/{i}", data={"status": "Approved"}).status_code
            == 302
        )
    with app.app_context():
        r = Attendance.query.one()
        assert (
            r.corrected
            and not r.punches
            and r.departure.day == 3
            and r.extra == 15
            and r.worked == 464
        )


def test_stale_request(app, scheduled):
    c = app.test_client()
    login(c)
    c.post(
        "/corrections",
        data={
            "kind": "arrival",
            "day": "2026-03-02",
            "time": "09:00",
            "reason": "تأخیر",
        },
    )
    assert post(c) == 302
    assert (
        scheduled.post("/corrections/1", data={"status": "Approved"}).status_code == 422
    )
    with app.app_context():
        assert not Attendance.query.one().corrected
