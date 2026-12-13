from conftest import login

from app.models import User, db


def test_auth(client, app):
    for name in ["admin", "ali"]:
        assert login(client, name).status_code == 302
        assert client.post("/logout").status_code == 302
    with app.app_context():
        u = User.query.filter_by(username="ali").one()
        assert u.password_hash != "example-pass"
        u.enabled = False
        db.session.commit()
    assert login(client).status_code == 401
    for _ in range(5):
        assert login(client, "sara", "bad").status_code == 401
    assert login(client, "sara").status_code == 429


def test_password(client, app):
    other = app.test_client()
    login(other)
    login(client)
    assert (
        client.post(
            "/password", data={"old": "example-pass", "password": "new-example"}
        ).status_code
        == 302
    )
    assert other.post("/logout").location.startswith("/login?")
    assert login(client).status_code == 401
    assert login(client, password="new-example").status_code == 302


def test_csrf(app, client):
    app.config["WTF_CSRF_ENABLED"] = True
    assert login(client).status_code == 400
