from collections import defaultdict
from datetime import datetime, timedelta

from ..models import Assignment, Attendance, Employment, Holiday

DAY = timedelta(days=1)


def minutes(n):
    return timedelta(minutes=n)


def bounds(s, d):
    a = datetime.combine(d, s.start)
    b = datetime.combine(d, s.end)
    return a, b + (DAY if b <= a else timedelta())


def window(s, d, kind):
    a, b = bounds(s, d)
    # Forms specify whole minutes, so the last selectable minute is inclusive.
    tail = timedelta(seconds=59)
    if kind == "arrival":
        return a - minutes(s.before), min(b, a + minutes(s.entry_until)) + tail
    return max(a, b - minutes(s.exit_from)), b + minutes(s.after) + tail


class Calendar:
    """Load a bounded calendar once, including the history effective at its start."""

    def __init__(self, ids, start, end):
        self.days_off = {
            h.day for h in Holiday.query.filter(Holiday.day.between(start, end))
        }
        self.rows = {
            (r.employee_id, r.day): r
            for r in Attendance.query.filter(
                Attendance.employee_id.in_(ids), Attendance.day.between(start, end)
            )
        }
        self.assignments = defaultdict(list)
        self.states = defaultdict(list)
        for x in Assignment.query.filter(
            Assignment.employee_id.in_(ids),
            Assignment.day <= end,
            (Assignment.until.is_(None)) | (Assignment.until >= start),
        ).order_by(Assignment.id.desc()):
            self.assignments[x.employee_id].append(x)
        for x in Employment.query.filter(
            Employment.employee_id.in_(ids), Employment.day <= end
        ).order_by(Employment.day.desc()):
            self.states[x.employee_id].append(x)

    def shift(self, e, d):
        row = self.rows.get((e.id, d))
        if row:
            return row.shift
        if d < e.hired or d in self.days_off:
            return None
        if not next((x.active for x in self.states[e.id] if x.day <= d), True):
            return None
        s = next(
            (
                x.shift
                for x in self.assignments[e.id]
                if x.day <= d and (not x.until or d <= x.until)
            ),
            None,
        )
        if s and str(d.weekday()) in s.days:
            return s

    def current(self, e, t, kind=None):
        today = t.date()
        options = []
        for d in [today - DAY, today, today + DAY]:
            s = self.shift(e, d)
            r = self.rows.get((e.id, d))
            if not s:
                continue
            k = kind or ("departure" if r else "arrival")
            lo, hi = window(s, d, k)
            a, b = bounds(s, d)
            if lo <= t <= hi or (not kind and a <= t <= b):
                options.append((not (r and not r.departure), abs(t - a), d, s, r))
        if options:
            return min(options)[2:]
        return today, self.shift(e, today), self.rows.get((e.id, today))
