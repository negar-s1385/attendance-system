from datetime import datetime

from flask import render_template
from flask_login import current_user, login_required
from flask_wtf import FlaskForm
from wtforms import DateField, SelectField, TextAreaField, TimeField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, Length

from ..models import Attendance, Correction, db, utc
from ..services.metrics import calculate
from ..services.schedule import DAY, Calendar, window
from . import audit, done, invalid, now, role, web


class RequestForm(FlaskForm):
    day = DateField("تاریخ کاری شیفت", validators=[DataRequired()])
    kind = SelectField(
        "نوع اصلاح",
        choices=[SelectChoice("arrival", "ورود"), SelectChoice("departure", "خروج")],
    )
    time = TimeField("ساعت پیشنهادی", validators=[DataRequired()])
    reason = TextAreaField("دلیل درخواست", validators=[DataRequired(), Length(max=500)])


class ReviewForm(FlaskForm):
    status = SelectField(
        choices=[SelectChoice("Approved", "تأیید"), SelectChoice("Rejected", "رد")]
    )
    decision = TextAreaField(validators=[Length(max=500)])


def valid_order(r, k, t):
    if k == "departure":
        return r and t > r.arrival
    return not r or not r.departure or t < r.departure


@web.get("/corrections")
@login_required
def corrections():
    q = Correction.query
    if not current_user.admin:
        q = q.filter_by(employee_id=current_user.employee.id)
    return render_template(
        "corrections.html",
        title="درخواست‌های اصلاح",
        form=RequestForm(),
        items=q.order_by(
            (Correction.status == "Pending").desc(), Correction.id.desc()
        ).all(),
    )


@web.post("/corrections")
@role(False)
def submit():
    f = RequestForm()
    if not f.validate_on_submit():
        return invalid("تمام فیلدها و دلیل تا ۵۰۰ نویسه را وارد کنید.")
    d = f.day.data
    k = f.kind.data
    e = current_user.employee
    if d > now().date() + DAY:
        return invalid("تاریخ معتبر نیست.")
    cal = Calendar([e.id], d, d)
    s = cal.shift(e, d)
    r = cal.rows.get((e.id, d))
    if not s:
        return invalid("در این روز شیفت ندارید.")
    lo, hi = window(s, d, k)
    t = datetime.combine(lo.date(), f.time.data)
    if t < lo:
        t += DAY
    old = getattr(r, k, None)
    if t > hi or t > now() or not valid_order(r, k, t) or old == t:
        return invalid("زمان پیشنهادی، بازهٔ مجاز و ترتیب ورود و خروج را بررسی کنید.")
    c = Correction(
        employee_id=e.id,
        shift_id=s.id,
        day=d,
        kind=k,
        previous=old,
        proposed=t,
        reason=f.reason.data,
    )
    db.session.add(c)
    db.session.flush()
    audit("درخواست اصلاح", f"#{c.id} · {old or '—'} ← {t}")
    return done("corrections", "درخواست برای مدیر ارسال شد.")


@web.post("/corrections/<int:ident>")
@role(True)
def review(ident):
    c = db.get_or_404(Correction, ident)
    f = ReviewForm()
    if c.status != "Pending" or not f.validate_on_submit():
        return invalid("درخواست قابل بررسی نیست.")
    note = (f.decision.data or "").strip()
    if f.status.data == "Rejected":
        if not note:
            return invalid("دلیل رد را بنویسید.")
    else:
        cal = Calendar([c.employee_id], c.day, c.day)
        s = cal.shift(c.employee, c.day)
        r = cal.rows.get((c.employee_id, c.day))
        if (
            not s
            or s.id != c.shift_id
            or getattr(r, c.kind, None) != c.previous
            or not valid_order(r, c.kind, c.proposed)
        ):
            return invalid("برنامه یا تردد تغییر کرده است. درخواست جدید لازم است.")
        if not r:
            r = Attendance(employee_id=c.employee_id, day=c.day, shift=s)
            db.session.add(r)
        setattr(r, c.kind, c.proposed)
        r.corrected = True
        calculate(r)
    c.status = f.status.data
    c.reviewer = current_user.id
    c.reviewed = utc()
    c.decision = note
    audit(
        "تأیید اصلاح" if c.status == "Approved" else "رد اصلاح",
        f"#{ident} · {c.previous or '—'} ← {c.proposed} · {note}",
    )
    return done("corrections")
