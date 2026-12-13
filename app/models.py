import sqlite3
from datetime import UTC, datetime
from typing import ClassVar

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine
from werkzeug.security import generate_password_hash

db = SQLAlchemy()


@event.listens_for(Engine, "connect")
def configure(conn, _):
    if isinstance(conn, sqlite3.Connection):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")


def col(kind, **kw):
    return db.Column(kind, nullable=False, **kw)


def key(table):
    return db.Column(
        db.ForeignKey(table + ".id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )


def utc():
    return datetime.now(UTC).replace(tzinfo=None)


class User(UserMixin, db.Model):
    id = col(db.Integer, primary_key=True)
    username = col(db.String(64), unique=True)
    password_hash = col(db.String(256))
    admin = col(db.Boolean, default=False)
    enabled = col(db.Boolean, default=True)
    version = col(db.Integer, default=1)
    failures = col(db.Integer, default=0)
    locked = db.Column(db.DateTime)
    created = col(db.DateTime, default=utc)
    employee = db.relationship("Employee", uselist=False, back_populates="user")

    def get_id(self):
        return f"{self.id}:{self.version}"

    def reset(self, password):
        self.password_hash = generate_password_hash(password)
        self.version = (self.version or 0) + 1
        self.failures = 0
        self.locked = None


class Employee(db.Model):
    id = col(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("user.id"), nullable=False, unique=True)
    user = db.relationship(User, back_populates="employee")
    name = col(db.String(100), index=True)
    code = col(db.String(40), unique=True)
    phone = col(db.String(30), default="")
    title = col(db.String(100))
    hired = col(db.Date)


class Employment(db.Model):
    id = col(db.Integer, primary_key=True)
    employee_id = key("employee")
    day = col(db.Date)
    active = col(db.Boolean)
    __table_args__ = (db.UniqueConstraint("employee_id", "day"),)


class Location(db.Model):
    id = col(db.Integer, primary_key=True)
    name = col(db.String(100), unique=True)
    lat = col(db.Float)
    lon = col(db.Float)
    radius = col(db.Integer)
    active = col(db.Boolean, default=True)
    __table_args__ = (
        db.CheckConstraint(
            "radius > 0 AND lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180"
        ),
    )


class Shift(db.Model):
    id = col(db.Integer, primary_key=True)
    name = col(db.String(100), unique=True)
    start = col(db.Time)
    end = col(db.Time)
    days = col(db.String(7))
    before = col(db.Integer)
    after = col(db.Integer)
    entry_until = col(db.Integer)
    exit_from = col(db.Integer)
    rest = col(db.Integer)
    grace = col(db.Integer)
    overtime = col(db.Boolean)
    active = col(db.Boolean, default=True)


class Assignment(db.Model):
    id = col(db.Integer, primary_key=True)
    employee_id = key("employee")
    shift_id = key("shift")
    shift = db.relationship(Shift)
    day = col(db.Date, index=True)
    until = db.Column(db.Date)


class Holiday(db.Model):
    id = col(db.Integer, primary_key=True)
    day = col(db.Date, unique=True)
    name = col(db.String(100))


class Attendance(db.Model):
    id = col(db.Integer, primary_key=True)
    employee_id = key("employee")
    day = col(db.Date, index=True)
    shift_id = key("shift")
    shift = db.relationship(Shift)
    arrival = col(db.DateTime)
    departure = db.Column(db.DateTime)
    late = col(db.Integer, default=0)
    early = col(db.Integer, default=0)
    extra = col(db.Integer, default=0)
    worked = col(db.Integer, default=0)
    corrected = col(db.Boolean, default=False)
    revision = col(db.Integer, default=1)
    __mapper_args__: ClassVar = {"version_id_col": revision}
    __table_args__ = (
        db.UniqueConstraint("employee_id", "day"),
        db.CheckConstraint("departure IS NULL OR departure > arrival"),
    )

    @property
    def status(self):
        return "کامل" if self.departure else "حاضر"


class Punch(db.Model):
    id = col(db.Integer, primary_key=True)
    attendance_id = key("attendance")
    attendance = db.relationship(Attendance, backref="punches")
    location_id = key("location")
    location = db.relationship(Location)
    kind = col(db.String(12))
    at = col(db.DateTime, index=True)
    lat = col(db.Float)
    lon = col(db.Float)
    accuracy = col(db.Float)
    __table_args__ = (db.UniqueConstraint("attendance_id", "kind"),)


class Correction(db.Model):
    id = col(db.Integer, primary_key=True)
    employee_id = key("employee")
    employee = db.relationship(Employee)
    shift_id = key("shift")
    day = col(db.Date)
    kind = col(db.String(12))
    proposed = col(db.DateTime)
    previous = db.Column(db.DateTime)
    reason = col(db.String(500))
    status = col(db.String(12), default="Pending", index=True)
    decision = db.Column(db.String(500))
    reviewer = db.Column(db.ForeignKey("user.id"))
    reviewed = db.Column(db.DateTime)
    created = col(db.DateTime, default=utc)
    revision = col(db.Integer, default=1)
    __mapper_args__: ClassVar = {"version_id_col": revision}
    __table_args__ = (
        db.Index(
            "one_pending",
            "employee_id",
            "day",
            "kind",
            unique=True,
            sqlite_where=db.text("status='Pending'"),
            postgresql_where=db.text("status='Pending'"),
        ),
    )


class Audit(db.Model):
    id = col(db.Integer, primary_key=True)
    actor = key("user")
    user = db.relationship(User)
    at = col(db.DateTime, default=utc, index=True)
    action = col(db.String(100))
    detail = col(db.Text)
