from datetime import datetime
from functools import wraps

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    url_for,
)
from flask_login import current_user, login_required

from ..models import Audit, db

web = Blueprint("web", __name__)


def now():
    return current_app.config.get("NOW") or datetime.now(
        current_app.config["ZONE"]
    ).replace(tzinfo=None, microsecond=0)


def role(admin):
    def decorate(fn):
        @wraps(fn)
        @login_required
        def guarded(*a, **kw):
            if current_user.admin != admin:
                abort(403)
            return fn(*a, **kw)

        return guarded

    return decorate


def audit(action, detail):
    db.session.add(Audit(actor=current_user.id, action=action, detail=str(detail)))


def done(endpoint, message="تغییرات ذخیره شد."):
    db.session.commit()
    flash(message, "success")
    return redirect(url_for("web." + endpoint))


def invalid(message):
    return render_template("error.html", message=message), 422


@web.context_processor
def navigation():
    menu = [("/", "داشبورد")]
    if current_user.is_authenticated and current_user.admin:
        menu.extend(
            [
                ("/employees", "کارکنان"),
                ("/locations", "محل‌ها"),
                ("/shifts", "شیفت‌ها"),
                ("/assign", "تخصیص"),
                ("/holidays", "تعطیلات"),
                ("/audit", "تغییرات"),
            ]
        )
    return {
        "menu": menu
        + [
            ("/corrections", "اصلاحات"),
            ("/reports", "گزارش‌ها"),
            ("/password", "تغییر رمز"),
        ],
        "today": now().date(),
    }


@web.get("/")
@login_required
def home():
    from .dashboard import dashboard

    return dashboard()
