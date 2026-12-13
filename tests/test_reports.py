from datetime import datetime
from io import BytesIO

from conftest import login
from openpyxl import load_workbook
from test_punch import post


def test_reports(app, scheduled):
    c = app.test_client()
    login(c)
    post(c)
    app.config["NOW"] = datetime(2026, 3, 2, 18)
    post(c, "departure")
    for period in ["day", "week", "month"]:
        result = scheduled.get("/reports?period=" + period).text
        assert "غایب" in result and "08:15" in result
    url = "/reports?period=custom&start=2026-03-02&end=2026-03-02&format="
    x = scheduled.get(url + "xlsx&late=1&shift=1&code=ali&name=ali")
    sheet = load_workbook(BytesIO(x.data)).active
    assert (
        sheet["A2"].value == "ali"
        and sheet["H2"].value == "08:15"
        and sheet["A3"].value is None
    )
    csv = scheduled.get(url + "csv&status=غایب").data.decode("utf-8-sig")
    assert "sara" in csv and "ali" not in csv and "غایب" in csv
    assert "sara" not in c.get(url + "csv&name=sara").data.decode("utf-8-sig")
