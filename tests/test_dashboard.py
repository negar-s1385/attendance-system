from conftest import login


def test_dashboard(scheduled, app):
    assert "کل کارکنان" in scheduled.get("/").text
    c = app.test_client()
    login(c)
    page = c.get("/").text
    assert "ثبت ورود" in page and "sara" not in page
    for path in [
        "/employees",
        "/shifts",
        "/locations",
        "/assign",
        "/holidays",
        "/audit",
    ]:
        assert c.get(path).status_code == 403
        assert scheduled.get(path).status_code == 200
