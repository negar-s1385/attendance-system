from dataclasses import dataclass

import jdatetime

from .schedule import DAY, Calendar, window


@dataclass
class Line:
    employee: object
    day: object
    shift: object
    row: object
    status: str

    def value(self, k):
        return getattr(self.row, k, 0)

    def cells(self):
        r = self.row

        def stamp(t):
            return (
                t.strftime("%H:%M")
                + (
                    " (+1)"
                    if t.date() > self.day
                    else " (-1)"
                    if t.date() < self.day
                    else ""
                )
                if t
                else "—"
            )

        return [
            self.employee.name,
            self.employee.code,
            self.day.isoformat(),
            self.shift.name,
            self.status,
            stamp(r.arrival) if r else "—",
            stamp(r.departure) if r else "—",
            *[duration(self.value(k)) for k in metrics],
            "بله" if r and r.corrected else "خیر",
        ]


metrics = {"worked": "کارکرد", "late": "تأخیر", "early": "تعجیل", "extra": "اضافه‌کاری"}
headers = [
    "کارمند",
    "کد",
    "تاریخ کاری",
    "شیفت",
    "وضعیت",
    "ورود",
    "خروج",
    *metrics.values(),
    "اصلاح",
]
statuses = ["حاضر", "کامل", "غایب", "در انتظار", "ناقص"]


def duration(m):
    return f"{m // 60:02}:{m % 60:02}"


def month_start(d):
    return jdatetime.date.fromgregorian(date=d).replace(day=1).togregorian()


def totals(lines):
    return {
        v: duration(sum(line.value(k) for line in lines)) for k, v in metrics.items()
    }


def line(cal, e, d, s, r, t):
    if r:
        status = (
            "ناقص" if not r.departure and t > window(s, d, "departure")[1] else r.status
        )
    else:
        status = "غایب" if t > window(s, d, "arrival")[1] else "در انتظار"
    return Line(e, d, s, r, status)


def report(staff, start, end, t, current=False):
    cal = Calendar(
        [e.id for e in staff],
        start - DAY if current else start,
        end + DAY if current else end,
    )
    result = []
    for i in range((end - start).days + 1):
        for e in staff:
            d = end - DAY * i
            if current:
                d, s, r = cal.current(e, t)
            else:
                s = cal.shift(e, d)
                r = cal.rows.get((e.id, d))
            if s:
                result.append(line(cal, e, d, s, r, t))
    return result
