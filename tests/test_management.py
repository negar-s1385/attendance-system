from conftest import login

from app.models import Audit, Employee, Location


def test_staff(client, app):
    login(client)
    assert client.get("/employees").status_code == 403
    client.post("/logout")
    login(client, "admin")
    data = {
        "name": "رضا",
        "code": "44",
        "username": "reza",
        "password": "password-123",
        "hired": "2026-01-01",
        "title": "مدیر فروش",
        "enabled": "y",
    }
    assert (
        client.post("/employees", data=data, follow_redirects=True).status_code == 200
    )
    assert client.post("/employees", data=data).status_code == 409
    data.pop("enabled")
    data.update(password="changed-123", username="new")
    assert client.post("/employees/3", data=data).status_code == 302
    with app.app_context():
        assert not Employee.query.filter_by(code="44").one().user.enabled
        assert Audit.query.count() == 2
    assert client.get("/audit").status_code == 200


def test_places(client, app):
    login(client, "admin")
    data = {"name": "دفتر", "lat": "35.73", "lon": "51.3", "radius": 100, "active": "y"}
    assert (
        client.post("/locations", data=data, follow_redirects=True).status_code == 200
    )
    client.post("/locations", data={**data, "lat": 91, "name": "bad"})
    with app.app_context():
        assert Location.query.one().active
