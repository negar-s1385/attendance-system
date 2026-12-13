from flask import render_template
from flask_login import current_user

from ..models import Attendance, Correction, Employee, Location, Punch
from ..services.reports import headers, line, month_start, report, totals
from ..services.schedule import DAY, Calendar
from . import now


def dashboard():
    t = now()
    d = t.date()
    pending = Correction.query.filter_by(status="Pending")
    if current_user.admin:
        staff = Employee.query.all()
        lines = report([e for e in staff if e.user.enabled], d, d, t, True)
        counts = {
            "کل کارکنان": len(staff),
            "حاضر": sum(x.status == "حاضر" for x in lines),
            "غایب": sum(x.status == "غایب" for x in lines),
            "دارای تأخیر": sum(x.value("late") > 0 for x in lines),
            "درخواست باز": pending.count(),
        }
        events = Punch.query.order_by(Punch.at.desc()).limit(10).all()
        names = {e.id: e.name for e in staff}
        return render_template(
            "admin.html",
            title="داشبورد مدیریت",
            counts=counts,
            lines=lines,
            headers=headers,
            rows=[(x.cells(), None) for x in lines],
            events=events,
            names=names,
        )
    e = current_user.employee
    cal = Calendar([e.id], d - DAY, d + DAY)
    day, s, r = cal.current(e, t)
    status = line(cal, e, day, s, r, t).status if s else "بدون شیفت"
    recent = (
        Attendance.query.filter_by(employee_id=e.id)
        .order_by(Attendance.day.desc())
        .limit(7)
        .all()
    )
    return render_template(
        "employee.html",
        title=e.name + " · " + e.code,
        day=day,
        s=s,
        r=r,
        status=status,
        places=Location.query.filter_by(active=True).all(),
        pending=pending.filter_by(employee_id=e.id).count(),
        totals=totals(report([e], month_start(d), d, t)),
        headers=headers,
        rows=[(line(cal, e, x.day, x.shift, x, t).cells(), None) for x in recent],
    )
