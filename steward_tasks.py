"""Offline, encrypted tasks and reminders for the desktop companion."""
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
import json
import math
import re
import time
import uuid

FILE = 'steward.dpapi'
MAX_TASKS = 200

@dataclass(frozen=True)
class Task:
    id: str
    title: str
    created: float
    due: float | None
    done: bool = False
    notified: bool = False

def clean_title(text):
    text = ' '.join(text.split())
    if not 1 <= len(text) <= 140:
        raise ValueError('事项请写 1–140 个字。')
    return text

class TaskBook:
    def __init__(self, data, cipher):
        self.data, self.cipher = data, cipher
        self.rows = []
        self.bad = False
        try:
            raw = json.loads(cipher(data.read_bytes(FILE), True))
            if not isinstance(raw, list) or len(raw) > MAX_TASKS:
                raise ValueError('事项记录格式不正确')
            rows = [Task(**item) for item in raw]
            if len({r.id for r in rows}) != len(rows):
                raise ValueError('重复事项')
            for r in rows:
                if (not isinstance(r.id, str) or not isinstance(r.title, str)
                        or not 1 <= len(r.title) <= 140 or not math.isfinite(r.created)
                        or (r.due is not None and not math.isfinite(r.due))
                        or type(r.done) is not bool or type(r.notified) is not bool):
                    raise ValueError('事项记录格式不正确')
            self.rows = rows
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError):
            self.bad = True

    def commit(self, rows):
        if self.bad:
            raise ValueError('本机待办无法读取。为保护原记录，暂不写入。')
        self.data.write_bytes(FILE, self.cipher(json.dumps([asdict(x) for x in rows], ensure_ascii=False).encode()))
        self.rows = rows

    def add(self, title, due=None):
        if len(self.rows) >= MAX_TASKS:
            raise ValueError('待办已满（200 条）。请先移除不需要的事项。')
        task = Task(uuid.uuid4().hex, clean_title(title), time.time(), due)
        self.commit(self.rows + [task])
        return task

    def get(self, key):
        return next((r for r in self.rows if r.id == key), None)

    def update(self, key, **changes):
        if self.get(key) is not None:
            self.commit([replace(r, **changes) if r.id == key else r for r in self.rows])

    def remove(self, key):
        if self.get(key) is not None:
            self.commit([r for r in self.rows if r.id != key])

    def upcoming(self):
        return sorted((r for r in self.rows if not r.done), key=lambda r: (r.due is None, r.due or r.created))

    def due(self, now):
        return [r for r in self.upcoming() if r.due is not None and r.due <= now and not r.notified]

    def mark_delivered(self, keys):
        self.commit([replace(r, notified=True) if r.id in keys else r for r in self.rows])

def due_label(stamp):
    return datetime.fromtimestamp(stamp).strftime('%m-%d %H:%M')

def add_command(raw, now=None):
    """Recognize bounded, explicit commands. Never call a network or a model."""
    now = now or datetime.now()
    text = raw.strip()
    m = re.fullmatch(r'(?:请|帮我)?(?:添加|新增|加个)?待办[：:\s]+(.+)', text)
    if m:
        return clean_title(m[1]), None
    m = re.fullmatch(r'(?:请|帮我)?([0-9]{1,4})\s*(分钟|分|小时|天)后提醒我[：:\s]*(.*)', text)
    if m:
        n = int(m[1]) * {'分':1, '分钟':1, '小时':60, '天':1440}[m[2]]
        if not 1 <= n <= 30 * 1440:
            raise ValueError('提醒可设置在 1 分钟至 30 天后。')
        return clean_title(m[3]), now.timestamp() + n * 60
    m = re.fullmatch(r'(?:请|帮我)?(今天|明天|后天)\s*([0-9]{1,2})\s*(?:(?:[:：])([0-9]{2})|点(?:([0-9]{1,2})分)?)\s*提醒我[：:\s]*(.*)', text)
    if m:
        h, minute = int(m[2]), int(m[3] or m[4] or 0)
        if not (0 <= h <= 23 and 0 <= minute <= 59):
            raise ValueError('时间请用 24 小时制，如 14:30。')
        target = (now + timedelta(days={'今天':0,'明天':1,'后天':2}[m[1]])).replace(hour=h, minute=minute, second=0, microsecond=0)
        if target <= now:
            raise ValueError('这个时间已经过了，请换个时间。')
        return clean_title(m[5]), target.timestamp()
    if (re.match(r'^(?:请|帮我)?(?:添加|新增|加个)?待办\b', text)
            or re.match(r'^(?:请|帮我)?(?:提醒我|(?:今天|明天|后天|[0-9]).{0,25}提醒我)', text)):
        raise ValueError('试试「20分钟后提醒我喝水」「明天09:30提醒我开会」或「待办：整理数据」。')
    return None

