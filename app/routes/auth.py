from datetime import timedelta

from flask import flash, redirect, render_template, session
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf import FlaskForm
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import PasswordField, StringField
from wtforms.validators import DataRequired, Length

from ..models import User, db, utc
from . import audit, web

DUMMY = generate_password_hash("unused")


class Login(FlaskForm):
    username = StringField("نام کاربری", validators=[DataRequired(), Length(max=64)])
    password = PasswordField("رمز عبور", validators=[DataRequired(), Length(max=128)])


class Change(FlaskForm):
    old = PasswordField("رمز کنونی", validators=[DataRequired(), Length(max=128)])
    password = PasswordField(
        "رمز جدید (۱۰ تا ۱۲۸ نویسه)",
        validators=[DataRequired(), Length(min=10, max=128)],
    )


@web.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect("/")
    f = Login()
    status = 200
    if f.validate_on_submit():
        u = (
            User.query.filter_by(username=f.username.data.strip().casefold())
            .with_for_update()
            .first()
        )
        t = utc()
        if u and u.locked and u.locked > t:
            status = 429
            flash("ورود موقتاً محدود است. پس از ۱۵ دقیقه دوباره تلاش کنید.")
        elif (
            check_password_hash(u.password_hash if u else DUMMY, f.password.data)
            and u
            and u.enabled
        ):
            u.failures = 0
            u.locked = None
            db.session.commit()
            session.clear()
            session.permanent = True
            login_user(u)
            return redirect("/")
        else:
            if u:
                u.failures += 1
                if u.failures >= 5:
                    u.locked = t + timedelta(minutes=15)
                    u.failures = 0
                db.session.commit()
            status = 401
            flash("نام کاربری یا رمز عبور معتبر نیست.")
    return render_template("login.html", form=f), status


@web.post("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect("/login")


@web.route("/password", methods=["GET", "POST"])
@login_required
def password():
    f = Change()
    if f.validate_on_submit():
        if check_password_hash(current_user.password_hash, f.old.data):
            current_user.reset(f.password.data)
            audit("تغییر رمز", current_user.id)
            db.session.commit()
            logout_user()
            session.clear()
            return redirect("/login")
        flash("رمز کنونی درست نیست.")
    return render_template("form.html", form=f, title="تغییر رمز عبور")
