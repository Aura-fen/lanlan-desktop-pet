"""Shared local budget for optional conversation cues; explicit tasks stay independent."""
from datetime import datetime

class ConversationRhythm:
    LIMIT = 4
    GAP = 45 * 60
    def __init__(self, saved=None):
        saved = saved if isinstance(saved, dict) else {}
        self.day = str(saved.get('day', ''))
        self.count = max(0, min(self.LIMIT, int(saved.get('count', 0)))) if isinstance(saved.get('count', 0), int) else 0
        value = saved.get('last', 0)
        self.last = float(value) if isinstance(value, (int, float)) else 0
        self.greeting_day = str(saved.get('greeting_day', ''))
        self.kinds = set()
        self.interacted = 0

    def ready(self, now=None, kind='daily'):
        now = now or datetime.now()
        if self.day != now.date().isoformat():
            self.day = now.date().isoformat(); self.count = 0; self.kinds.clear()
        stamp = now.timestamp()
        # A clock rollback or restart never produces a burst of delayed messages.
        if stamp < self.last:
            self.last = stamp
        if self.count >= self.LIMIT or stamp - self.last < self.GAP or stamp - self.interacted < 10 * 60:
            return False
        return kind != 'greeting' or self.greeting_day != self.day

    def take(self, kind, now=None):
        now = now or datetime.now()
        if not self.ready(now, kind): return False
        self.count += 1; self.last = now.timestamp(); self.kinds.add(kind)
        if kind == 'greeting': self.greeting_day = self.day
        return True

    def touch(self, now=None):
        self.interacted = (now or datetime.now()).timestamp()

    def export(self):
        return dict(day=self.day, count=self.count, last=self.last, greeting_day=self.greeting_day)
