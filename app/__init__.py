from .models import Audit, User, db
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy.exc import IntegrityError, OperationalError
from flask_wtf.csrf import CSRFError
from flask_wtf import CSRFProtect
from flask_login import LoginManager
from flask import Flask, render_template, request
import jdatetime
import click
from zoneinfo import ZoneInfo
from datetime import timedelta
import os
db.session.commit()


def create_app(config=None):
    app = Flask(__name__)
    prod = os.getenv("PRODUCTION") == "1"
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.getenv(
            "DATABASE_URL", "sqlite:///attendance.sqlite"
        ),
        ZONE=ZoneInfo(os.getenv("TIMEZONE", "Asia/Tehran")),
        SESSION_COOKIE_SECURE=prod,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        MAX_CONTENT_LENGTH=256 * 1024,
        SQLALCHEMY_ENGINE_OPTIONS={"hide_parameters": True},
    )
    app.config.update(config or {})
    if len(app.secret_key or "") < 32:
        raise RuntimeError("SECRET_KEY must contain at least 32 characters")
    db.init_app(app)
    login = LoginManager(app)
    login.login_view = "web.login"
    login.login_message = None

    @login.user_loader
    def load(uid):
        ident, _, version = uid.partition(":")
        if ident.isdigit():
            u = db.session.get(User, int(ident))
            if u and u.enabled and str(u.version) == version:
                return u

    @app.before_request
    def secure():
        if prod and not request.is_secure:
            return "اتصال امن لازم است", 400
        if request.method == "POST" and db.engine.dialect.name == "sqlite":
            db.session.execute(db.text("BEGIN IMMEDIATE"))

    CSRFProtect(app)

    @app.after_request
    def headers(r):
        r.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "same-origin",
                "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            }
        )
        if prod:
            r.headers["Strict-Transport-Security"] = "max-age=31536000"
        return r

    @app.errorhandler(IntegrityError)
    @app.errorhandler(StaleDataError)
    @app.errorhandler(OperationalError)
    def conflict(e):
        db.session.rollback()
        return render_template(
            "error.html",
            message="ثبت انجام نشد. تکراری بودن اطلاعات یا تغییر هم‌زمان را بررسی کنید.",
        ), 409

    @app.errorhandler(CSRFError)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(500)
    def error(e):
        db.session.rollback()
        return render_template(
            "error.html",
            message={
                400: "فرم منقضی شده است. دوباره تلاش کنید.",
                403: "دسترسی مجاز نیست.",
                404: "صفحه پیدا نشد.",
            }.get(e.code, "درخواست انجام نشد."),
        ), e.code

    @app.cli.command("init-db")
    def init():
        db.create_all()

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    @click.password_option()
    def admin(username, password):
        username = username.strip().casefold()
        if (
            not 1 <= len(username) <= 64
            or not password.strip()
            or not 10 <= len(password) <= 128
            or User.query.filter_by(username=username).first()
        ):
            raise click.ClickException(
                "نام کاربری تکراری یا مشخصات نامعتبر است")
        u = User(username=username, admin=True)
        u.reset(password)
        db.session.add(u)
        db.session.flush()
        db.session.add(Audit(actor=u.id, action="ایجاد مدیر", detail=username))
        db.session.commit()

    @app.cli.command("ensure-admin")
    def ensure_admin():
        password = os.getenv("INITIAL_ADMIN_PASSWORD", "")
        username = "manager"

        if not 10 <= len(password) <= 128:
            raise click.ClickException("رمز مدیر تنظیم نشده یا نامعتبر است")

        existing = User.query.filter_by(username=username).first()
        if existing:
            click.echo("مدیر قبلاً ساخته شده است")
            return

        u = User(username=username, admin=True)
        u.reset(password)
        db.session.add(u)
        db.session.flush()
        db.session.add(Audit(actor=u.id, action="ایجاد مدیر", detail=username))
        db.session.commit()
        click.echo("مدیر با موفقیت ساخته شد")
    app.jinja_env.filters["jalali"] = lambda d: (
        jdatetime.date.fromgregorian(date=d).strftime("%Y/%m/%d") if d else "—"
    )
    app.jinja_env.filters["clock"] = lambda d: d.strftime(
        "%H:%M") if d else "—"
    app.jinja_env.filters["duration"] = lambda m: f"{m // 60:02}:{m % 60:02}"
    from .routes import auth, corrections, management, planning, punch, reports, web  # noqa: F401

    app.register_blueprint(web)
    return app
