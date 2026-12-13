from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import FloatField, IntegerField, StringField
from wtforms.validators import AnyOf, InputRequired

from ..models import Attendance, Location, Punch, db
from ..services.geo import check
from ..services.metrics import calculate
from ..services.schedule import DAY, Calendar, window
from . import done, invalid, now, role, web


class GPS(FlaskForm):
    kind = StringField(validators=[AnyOf(["arrival", "departure"])])
    location = IntegerField(validators=[InputRequired()])
    lat = FloatField(validators=[InputRequired()])
    lon = FloatField(validators=[InputRequired()])
    accuracy = FloatField(validators=[InputRequired()])


@web.post("/punch")
@role(False)
def punch():
    f = GPS()
    if not f.validate_on_submit():
        return invalid("موقعیت و نوع تردد را بررسی کنید.")
    p = db.session.get(Location, f.location.data)
    if not p or not p.active:
        return invalid("محل مجاز انتخاب کنید.")
    coords = {"lat": f.lat.data, "lon": f.lon.data, "accuracy": f.accuracy.data}
    error = check(p, **coords)
    if error:
        return invalid(error)
    e = current_user.employee
    t = now()
    k = f.kind.data
    cal = Calendar([e.id], t.date() - DAY, t.date() + DAY)
    d, s, r = cal.current(e, t, k)
    if not s:
        return invalid("برای این روز شیفت کاری ندارید.")
    lo, hi = window(s, d, k)
    if not lo <= t <= hi:
        return invalid("زمان ثبت خارج از بازهٔ شیفت است.")
    if k == "arrival":
        if r:
            return invalid("ورود قبلاً ثبت شده است.")
        r = Attendance(employee_id=e.id, day=d, shift=s, arrival=t)
        db.session.add(r)
    else:
        if not r or r.departure or t <= r.arrival:
            return invalid("ورود باز و معتبر پیدا نشد.")
        r.departure = t
    calculate(r)
    db.session.add(Punch(attendance=r, kind=k, at=t, location=p, **coords))
    return done("home", "تردد در ساعت " + t.strftime("%H:%M") + " ثبت شد.")
