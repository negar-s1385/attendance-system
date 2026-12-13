import secrets
import sqlite3
from datetime import timedelta

from conftest import login

from app import create_app
from app.models import User, db, utc


def test_production(monkeypatch, tmp_path):
    monkeypatch.setenv("PRODUCTION", "1")
    db_file = tmp_path / "prod.db"
    app = create_app(
        {
            "SECRET_KEY": secrets.token_hex(32),
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
        }
    )
    cli = app.test_cli_runner()
    assert cli.invoke(args=["init-db"]).exit_code == 0
    pw = secrets.token_urlsafe(20)
    assert (
        cli.invoke(
            args=["create-admin", "--username", "manager"], input=f"{pw}\n{pw}\n"
        ).exit_code
        == 0
    )
    with (
        sqlite3.connect(db_file) as source,
        sqlite3.connect(tmp_path / "backup.db") as target,
    ):
        source.backup(target)
        assert target.execute("pragma integrity_check").fetchone() == ("ok",)
        assert target.execute("select username from user").fetchone() == ("manager",)
    c = app.test_client()
    assert c.get("/login").status_code == 400
    response = c.get("/login", base_url="https://localhost")
    assert (
        response.status_code == 200 and "Strict-Transport-Security" in response.headers
    )
    assert all(
        s in response.headers["Set-Cookie"]
        for s in ("Secure", "HttpOnly", "SameSite=Lax")
    )


def test_unlocked_after_expiry(client, app):
    with app.app_context():
        u = User.query.filter_by(username="ali").one()
        u.locked = utc() - timedelta(seconds=1)
        db.session.commit()
    assert login(client).status_code == 302


def test_disable_and_reset(scheduled, app):
    c = app.test_client()
    login(c)
    data = {
        "username": "ali",
        "name": "علی",
        "code": "ali",
        "title": "کارشناس",
        "hired": "2026-01-01",
        "password": "replacement-pass",
    }
    assert scheduled.post("/employees/1", data=data).status_code == 302
    assert c.get("/reports").status_code == 302
    assert login(c, "ali", "replacement-pass").status_code == 401
    assert (
        scheduled.post(
            "/employees/1", data={**data, "enabled": "y", "password": ""}
        ).status_code
        == 302
    )
    assert login(c).status_code == 401
    assert login(c, "ali", "replacement-pass").status_code == 302
