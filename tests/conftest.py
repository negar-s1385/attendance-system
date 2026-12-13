import secrets
from datetime import date, datetime

import pytest

from app import create_app
from app.models import Employee, User, db


@pytest.fixture
def app(tmp_path):
    a = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": secrets.token_hex(32),
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + str(tmp_path / "test.db"),
            "NOW": datetime(2026, 3, 2, 9, 15),
        }
    )
    with a.app_context():
        db.create_all()
        for name in ["admin", "ali", "sara"]:
            u = User(username=name, admin=name == "admin")
            u.reset("example-pass")
            db.session.add(u)
            if not u.admin:
                db.session.add(
                    Employee(
                        user=u,
                        name=name,
                        code=name,
                        title="کارشناس",
                        hired=date(2026, 1, 1),
                    )
                )
        db.session.commit()
    return a


@pytest.fixture
def client(app):
    return app.test_client()


def login(c, name="ali", password="example-pass"):
    return c.post("/login", data={"username": name, "password": password})


@pytest.fixture
def scheduled(client):
    login(client, "admin")
    data = {
        "name": "روز",
        "start": "09:00",
        "end": "17:00",
        "days": list("0123456"),
        "before": 60,
        "after": 240,
        "entry_until": 300,
        "exit_from": 300,
        "rest": 30,
        "grace": 5,
        "overtime": "y",
        "active": "y",
    }
    for shift in [data, {**data, "name": "شب", "start": "22:00", "end": "06:00"}]:
        assert client.post("/shifts", data=shift).status_code == 302
    assert (
        client.post(
            "/assign", data={"employees": [1, 2], "day": "2026-03-02", "shift_id": 1}
        ).status_code
        == 302
    )
    assert (
        client.post(
            "/locations",
            data={"name": "دفتر", "lat": 35, "lon": 51, "radius": 100, "active": "y"},
        ).status_code
        == 302
    )
    return client
