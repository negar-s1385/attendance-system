from .schedule import bounds


def elapsed(delta):
    return max(0, int(delta.total_seconds() // 60))


def calculate(row):
    start, end = bounds(row.shift, row.day)
    row.late = max(0, elapsed(row.arrival - start) - row.shift.grace)
    row.early = row.worked = row.extra = 0
    if row.departure:
        row.early = elapsed(end - row.departure)
        row.worked = max(0, elapsed(row.departure - row.arrival) - row.shift.rest)
        if row.shift.overtime:
            row.extra = min(row.worked, elapsed(row.departure - end))
