from flask import render_template, request
from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    FloatField,
    IntegerField,
    PasswordField,
    StringField,
)
from wtforms.validators import (
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    Optional,
)

from ..models import Assignment, Audit, Employee, Employment, Location, User, db
from ..services.schedule import Calendar
from . import audit, done, invalid, now, role, web


def text(label, size=100):
    return StringField(
        label,
        filters=[lambda s: s.strip() if s else s],
        validators=[DataRequired(), Length(max=size)],
    )


def number(label, lo, hi, default=None):
    return IntegerField(
        label, validators=[InputRequired(), NumberRange(lo, hi)], default=default
    )


def flag(b):
    return "فعال" if b else "غیرفعال"


class StaffForm(FlaskForm):
    name = text("نام و نام خانوادگی")
    code = text("کد پرسنلی", 40)
    username = text("نام کاربری", 64)
    password = PasswordField(
        "رمز جدید (۱۰ تا ۱۲۸ نویسه)", validators=[Optional(), Length(min=10, max=128)]
    )
    title = text("سمت شغلی")
    phone = StringField("شماره تماس (اختیاری)", validators=[Length(max=30)])
    hired = DateField("تاریخ استخدام", validators=[DataRequired()])
    enabled = BooleanField("حساب فعال", default=True)


@web.route("/employees", methods=["GET", "POST"])
@web.route("/employees/<int:ident>", methods=["GET", "POST"])
@role(True)
def employees(ident=None):
    e = db.get_or_404(Employee, ident) if ident else None
    f = StaffForm(obj=e)
    if e and request.method == "GET":
        f.username.data = e.user.username
        f.enabled.data = e.user.enabled
    if f.validate_on_submit():
        if not e and not f.password.data:
            return invalid("برای کارمند جدید رمز تعیین کنید.")
        if (
            e
            and e.hired != f.hired.data
            and Assignment.query.filter_by(employee_id=e.id).first()
        ):
            return invalid("پس از تخصیص شیفت، تاریخ استخدام برای حفظ سوابق ثابت است.")
        u = e.user if e else User()
        if not e:
            e = Employee(user=u)
            db.session.add(e)
        if f.password.data:
            if not f.password.data.strip():
                return invalid("رمز معتبر وارد کنید.")
            u.reset(f.password.data)
        if ident and (
            u.enabled != f.enabled.data or u.username != f.username.data.casefold()
        ):
            u.version += 1
        changed = not ident or u.enabled != f.enabled.data
        u.username = f.username.data.casefold()
        u.enabled = f.enabled.data
        for k in ["name", "code", "title", "phone", "hired"]:
            setattr(e, k, f[k].data)
        db.session.flush()
        if changed:
            d = now().date() if ident else min(e.hired, now().date())
            state = Employment.query.filter_by(
                employee_id=e.id, day=d
            ).first() or Employment(employee_id=e.id, day=d)
            state.active = u.enabled
            db.session.add(state)
        audit(
            "ویرایش کارمند" if ident else "ایجاد کارمند",
            f"{e.id} · {e.name} · {e.code} · {u.username} · {e.title} · {flag(u.enabled)}"
            + (" · تعیین رمز" if f.password.data else ""),
        )
        return done("employees")
    staff = Employee.query.all()
    day = now().date()
    calendar = Calendar([x.id for x in staff], day, day)
    rows = [
        (
            [
                x.name,
                x.code,
                x.user.username,
                x.title,
                getattr(calendar.shift(x, day), "name", "—"),
                x.phone,
                x.hired,
                x.user.created.date(),
                flag(x.user.enabled),
            ],
            f"/employees/{x.id}",
        )
        for x in staff
    ]
    return render_template(
        "form.html",
        form=f,
        title="ویرایش کارمند" if e else "مدیریت کارکنان",
        hint="برای حفظ رمز فعلی، کادر رمز را خالی بگذارید."
        if e
        else "پس از ساخت حساب، از بخش تخصیص، شیفت تعیین کنید.",
        headers=[
            "نام",
            "کد",
            "نام کاربری",
            "سمت",
            "شیفت امروز",
            "تماس",
            "استخدام",
            "ایجاد",
            "وضعیت",
            "عملیات",
        ],
        rows=rows,
    )


class PlaceForm(FlaskForm):
    name = text("نام محل")
    lat = FloatField(
        "عرض جغرافیایی",
        validators=[InputRequired(), NumberRange(-90, 90)],
        render_kw={"step": "any"},
    )
    lon = FloatField(
        "طول جغرافیایی",
        validators=[InputRequired(), NumberRange(-180, 180)],
        render_kw={"step": "any"},
    )
    radius = number("شعاع (متر)", 1, 100000, 100)
    active = BooleanField("فعال", default=True)


@web.route("/locations", methods=["GET", "POST"])
@web.route("/locations/<int:ident>", methods=["GET", "POST"])
@role(True)
def locations(ident=None):
    loc = db.get_or_404(Location, ident) if ident else Location()
    f = PlaceForm(obj=loc if ident else None)
    if f.validate_on_submit():
        if not (-90 <= f.lat.data <= 90 and -180 <= f.lon.data <= 180):
            return invalid("مختصات نامعتبر است.")
        f.populate_obj(loc)
        db.session.add(loc)
        audit("ذخیره محل", f"{loc.name} · {loc.radius} متر · {flag(loc.active)}")
        return done("locations")
    return render_template(
        "form.html",
        form=f,
        title="محل‌های مجاز",
        headers=["محل", "عرض", "طول", "شعاع", "وضعیت", "عملیات"],
        rows=[
            ([x.name, x.lat, x.lon, x.radius, flag(x.active)], f"/locations/{x.id}")
            for x in Location.query.all()
        ],
    )


@web.get("/audit")
@role(True)
def logs():
    page = db.paginate(db.select(Audit).order_by(Audit.id.desc()), per_page=50)
    return render_template(
        "audit.html",
        title="سوابق تغییرات",
        page=page,
        headers=["زمان جهانی", "کاربر", "عملیات", "جزئیات"],
        rows=[
            ([x.at.replace(microsecond=0), x.user.username, x.action, x.detail], None)
            for x in page
        ],
    )
