"""Pure wall-clock schedule for the desktop pet; no input or activity tracking."""
from dataclasses import dataclass
from datetime import datetime, time, timedelta

HOUR_KEYS = ('wake', 'study', 'lunch', 'afternoon', 'evening', 'bedtime')
PLANS = {
    'morning': (('stretch', 0), ('working', 480), ('sit', 90), ('wave', 0), ('music', 180)),
    'study': (('working', 720), ('review', 8), ('stretch', 0), ('sit', 120), ('working', 600)),
    'noon': (('sit', 120), ('music', 180), ('sleep', 720), ('sit', 120)),
    'afternoon': (('working', 720), ('review', 8), ('stretch', 0), ('sit', 120), ('working', 600)),
    'evening': (('fish', 180), ('music', 300), ('sit', 180), ('stroll', 3), ('stretch', 0)),
}

@dataclass(frozen=True)
class Slot:
    name: str
    ends_at: datetime


def hours_valid(hours):
    return len(hours) == len(HOUR_KEYS) and list(hours) == sorted(set(hours)) and all(0 <= h <= 23 for h in hours)


def daily_starts(day, prefs):
    wake = prefs['wake']
    bed = prefs['bedtime']
    if prefs['weekend'] and day.weekday() >= 5:
        # A short custom day still has at least one waking hour.
        wake = min(bed - 1, max(wake, 9))
    bed = min(23, bed + int(prefs['late']))
    values = (wake, prefs['study'], prefs['lunch'], prefs['afternoon'], prefs['evening'], bed)
    return [(datetime.combine(day, time(hour)), name) for hour, name in zip(values,
            ('morning', 'study', 'noon', 'afternoon', 'evening', 'night'))
            if name in ('morning', 'night') or wake <= hour < bed]


def current_slot(now, prefs):
    day = now.date()
    starts = daily_starts(day, prefs)
    for index, (start, name) in reversed(list(enumerate(starts))):
        if start <= now:
            end = starts[index + 1][0] if index + 1 < len(starts) else daily_starts(day + timedelta(days=1), prefs)[0][0]
            return Slot(name, end)
    return Slot('night', starts[0][0])

