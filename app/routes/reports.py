import csv
from datetime import date
from io import BytesIO, StringIO

from flask import render_template, request, send_file
from flask_login import current_user, login_required
from openpyxl import Workbook

from ..models import Employee, Shift
from ..services.reports import headers, month_start, report, statuses, totals
from ..services.schedule import DAY
from . import invalid, now, web


def safe(value):
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def export(fmt, rows, summary):
    matrix = [
        headers,
        *[[safe(v) for v in cells] for cells, _ in rows],
        [],
        list(summary),
        list(summary.values()),
    ]
    buf = BytesIO()
    if fmt == "csv":
        text = StringIO(newline="")
        csv.writer(text).writerows(matrix)
        buf.write(text.getvalue().encode("utf-8-sig"))
    else:
        book = Workbook()
        ws = book.active
        ws.title = "حضور و غیاب"
        ws.sheet_view.rightToLeft = True
        ws.freeze_panes = "A2"
        for row in matrix:
            ws.append(row)
        for cell in ws[1]:
            ws.column_dimensions[cell.column_letter].width = 20
        book.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="attendance." + fmt)


@web.get("/reports")
@login_required
def reports():
    q = request.args
    t = now()
    d = t.date()
    period = q.get("period", "month")
    if period == "custom":
        try:
            start = date.fromisoformat(q.get("start", ""))
            end = date.fromisoformat(q.get("end", ""))
        except ValueError:
            return invalid("تاریخ‌ها را کامل کنید.")
    else:
        start = {
            "day": d,
            "week": d - DAY * ((d.weekday() + 2) % 7),
            "month": month_start(d),
        }.get(period, d)
        end = d
    if (
        not date(1900, 1, 1) <= start <= end <= date(2100, 12, 31)
        or (end - start).days > 365
    ):
        return invalid("بازهٔ تاریخ حداکثر ۳۶۶ روز است.")
    if current_user.admin:
        staff = Employee.query.filter(
            Employee.name.contains(q.get("name", "").strip(), autoescape=True),
            Employee.code.contains(q.get("code", "").strip(), autoescape=True),
        ).all()
        shifts = Shift.query.all()
    else:
        staff = [current_user.employee]
        shifts = []
    lines = [
        x
        for x in report(staff, start, end, t)
        if (not q.get("shift") or str(x.shift.id) == q["shift"])
        and (not q.get("status") or x.status == q["status"])
        and (not q.get("late") or str(int(x.value("late") > 0)) == q["late"])
    ]
    rows = [(x.cells(), None) for x in lines]
    summary = totals(lines)
    summary["غیبت"] = str(sum(x.status == "غایب" for x in lines))
    if q.get("format") in ("csv", "xlsx"):
        return export(q["format"], rows, summary)
    return render_template(
        "reports.html",
        title="گزارش حضور و غیاب",
        period=period,
        start=start,
        end=end,
        headers=headers,
        rows=rows,
        totals=summary,
        shifts=shifts,
        statuses=statuses,
        q=q,
    )
