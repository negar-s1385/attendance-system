from flask import render_template
from flask_wtf import FlaskForm
from wtforms import BooleanField, DateField, SelectField, SelectMultipleField, TimeField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, Optional

from ..models import Assignment, Employee, Holiday, Shift, db
from ..services.schedule import bounds
from . import audit, done, invalid, now, role, web
from .management import flag, number, text

week = [
    (str(i), s)
    for i, s in zip(
        [5, 6, 0, 1, 2, 3, 4],
        ["شنبه", "یکشنبه", "دوشنبه", "سه\u200cشنبه", "چهارشنبه", "پنجشنبه", "جمعه"],
    )
]


class ShiftForm(FlaskForm):
    name = text("عنوان شیفت")
    start = TimeField("شروع", validators=[DataRequired()])
    end = TimeField("پایان", validators=[DataRequired()])
    days = SelectMultipleField(
        "روزهای کاری",
        choices=[SelectChoice(i, n) for i, n in week],
        validators=[DataRequired()],
        default=list("560123"),
        render_kw={"size": 7},
    )
    before = number("اجازه ورود پیش از شروع", 0, 720, 60)
    entry_until = number("اجازه ورود پس از شروع", 0, 1440, 240)
    exit_from = number("اجازه خروج پیش از پایان", 0, 1440, 240)
    after = number("اجازه خروج پس از پایان", 0, 720, 180)
    rest = number("استراحت", 0, 1439, 30)
    grace = number("مهلت تأخیر", 0, 1439, 5)
    overtime = BooleanField("احتساب اضافه‌کاری پس از پایان", default=True)
    active = BooleanField("فعال برای تخصیص جدید", default=True)


@web.route("/shifts", methods=["GET", "POST"])
@web.route("/shifts/<int:ident>", methods=["GET", "POST"])
@role(True)
def shifts(ident=None):
    s = db.get_or_404(Shift, ident) if ident else None
    f = ShiftForm(obj=s)
    frozen = s and Assignment.query.filter_by(shift_id=s.id).first()
    if frozen:
        for k in list(f._fields):
            if k not in ("active", "csrf_token"):
                del f[k]
    if f.validate_on_submit():
        s = s or Shift()
        f.populate_obj(s)
        if not frozen:
            s.days = "".join(s.days)
            a, b = bounds(s, now().date())
            length = (b - a).total_seconds() / 60
            if (
                s.start == s.end
                or max(s.rest, s.grace) >= length
                or length + s.before + s.after > 1440
            ):
                return invalid(
                    "زمان استراحت و مهلت باید از شیفت کوتاه‌تر باشند و بازه همراه حاشیه‌ها حداکثر ۲۴ ساعت باشد."
                )
        db.session.add(s)
        audit("ذخیره شیفت", f"{s.name} · {s.start}–{s.end} · {flag(s.active)}")
        return done("shifts")
    return render_template(
        "form.html",
        title="شیفت‌های کاری",
        form=f,
        hint="برای تغییر ساعات شیفت تخصیص‌یافته، شیفت دیگری بسازید. غیرفعال‌سازی فقط تخصیص جدید را می‌بندد."
        if frozen
        else "همهٔ بازه‌ها به دقیقه هستند. برای انتخاب چند روز از Ctrl یا ⌘ استفاده کنید.",
        headers=[
            "شیفت",
            "شروع",
            "پایان",
            "روزها",
            "استراحت",
            "ورود (قبل / بعد)",
            "خروج (قبل / بعد)",
            "مهلت",
            "اضافه‌کاری",
            "وضعیت",
            "عملیات",
        ],
        rows=[
            (
                [
                    x.name,
                    x.start,
                    x.end,
                    "، ".join(n for i, n in week if i in x.days),
                    x.rest,
                    f"{x.before} / {x.entry_until}",
                    f"{x.exit_from} / {x.after}",
                    x.grace,
                    flag(x.overtime),
                    flag(x.active),
                ],
                f"/shifts/{x.id}",
            )
            for x in Shift.query.all()
        ],
    )


class AssignForm(FlaskForm):
    employees = SelectMultipleField(
        "کارکنان (انتخاب چند نفر با Ctrl یا ⌘)", coerce=int, validators=[DataRequired()]
    )
    shift_id = SelectField("شیفت", coerce=int, validators=[DataRequired()])
    day = DateField(
        "از تاریخ", validators=[DataRequired()], default=lambda: now().date()
    )
    until = DateField("تا تاریخ (اختیاری)", validators=[Optional()])


@web.route("/assign", methods=["GET", "POST"])
@role(True)
def assign():
    f = AssignForm()
    staff = {x.id: x for x in Employee.query.all()}
    f.employees.choices = [
        SelectChoice(str(i), e.name + " · " + e.code)
        for i, e in staff.items()
        if e.user.enabled
    ]
    f.shift_id.choices = [
        SelectChoice(str(s.id), s.name) for s in Shift.query.filter_by(active=True)
    ]
    if f.validate_on_submit():
        d = f.day.data
        end = f.until.data
        if d < now().date() or (end and end < d):
            return invalid("بازه را از امروز یا آینده انتخاب کنید.")
        for i in set(f.employees.data):
            db.session.add(
                Assignment(employee_id=i, shift_id=f.shift_id.data, day=d, until=end)
            )
            audit(
                "تخصیص شیفت",
                f"{staff[i].code} · شیفت {f.shift_id.data} · {d} تا {end or 'باز'}",
            )
        return done("assign")
    return render_template(
        "form.html",
        title="تخصیص شیفت",
        form=f,
        hint="آخرین تخصیص در بازهٔ انتخابی اولویت دارد. برای یک روز، شروع و پایان را یکسان وارد کنید.",
        headers=["کارمند", "شیفت", "از", "تا"],
        rows=[
            (
                [staff[x.employee_id].name, x.shift.name, x.day, x.until or "ادامه‌دار"],
                None,
            )
            for x in Assignment.query.order_by(Assignment.id.desc())
        ],
    )


class HolidayForm(FlaskForm):
    day = DateField("تاریخ", validators=[DataRequired()])
    name = text("مناسبت")
    remove = BooleanField("لغو تعطیلی همین تاریخ")


@web.route("/holidays", methods=["GET", "POST"])
@role(True)
def holidays():
    f = HolidayForm()
    if f.validate_on_submit():
        if f.day.data < now().date():
            return invalid("تغییر روز گذشته مجاز نیست.")
        h = Holiday.query.filter_by(day=f.day.data).first()
        if f.remove.data:
            if not h:
                return invalid("این روز تعطیل نیست.")
            db.session.delete(h)
        else:
            db.session.add(Holiday(day=f.day.data, name=f.name.data))
        audit(
            "لغو تعطیلی" if f.remove.data else "تعطیلی", f"{f.day.data} · {f.name.data}"
        )
        return done("holidays")
    return render_template(
        "form.html",
        title="تقویم تعطیلات",
        form=f,
        headers=["تاریخ", "مناسبت"],
        rows=[
            ([x.day, x.name], None) for x in Holiday.query.order_by(Holiday.day.desc())
        ],
    )
