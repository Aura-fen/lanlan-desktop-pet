"""A lightweight Today dashboard; only direct clicks and typed local commands act."""
from html import escape
import math
import time
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout)
from steward_tasks import due_label

ROLE = Qt.ItemDataRole.UserRole

STYLE = """
QDialog {background:#f7f3fb;color:#42334f;}
QLabel#title {font-size:24px;font-weight:700;color:#493456;}
QLabel#subtitle, QLabel#hint {color:#6e5c7d;}
QLabel#status {font-size:14px;color:#59446f;font-weight:600;}
QLabel#section {font-size:17px;font-weight:600;color:#493456;}
QFrame#mode {background:#eee4f7;border-radius:13px;}
QPushButton {background:#ede5f5;color:#554168;border-radius:8px;padding:8px 12px;}
QPushButton:hover {background:#e1d4ef;}
QPushButton:focus, QLineEdit:focus {border:1px solid #8a6aa8;}
QPushButton:disabled {color:#8b8190;background:#f3edf5;}
QPushButton#primary {background:#765893;color:white;}
QLineEdit,QListWidget {background:white;color:#453653;border:1px solid #e8deef;border-radius:9px;padding:7px;}
QListWidget::item {padding:7px;border-radius:5px;}
QListWidget::item:selected {background:#e6d7f3;color:#493456;}
"""

class TodayHub(QDialog):
    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.setWindowTitle('今日管家 · ' + pet.companion_name)
        self.resize(520, 520)
        self.setMinimumSize(435, 465)
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self); layout.setContentsMargins(20, 18, 20, 16); layout.setSpacing(10)
        head = QLabel('今日管家'); head.setObjectName('title'); layout.addWidget(head)
        sub = QLabel('把要做的事交给澜澜，专注时少打扰。'); sub.setObjectName('subtitle'); layout.addWidget(sub)

        mode = QFrame(); mode.setObjectName('mode')
        modes = QVBoxLayout(mode); modes.setContentsMargins(12, 10, 12, 10)
        self.status = QLabel(); self.status.setObjectName('status'); modes.addWidget(self.status)
        shortcuts = QHBoxLayout(); modes.addLayout(shortcuts)
        for label, fn in [('专注 25 分钟', lambda: pet.focus(25)), ('安静 30 分钟', lambda: pet.quiet(30)),
                          ('恢复日常', pet.resume_life)]:
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, action=fn: self.action(action))
            shortcuts.addWidget(button)
        layout.addWidget(mode)

        self.heading = QLabel('待办与提醒'); self.heading.setObjectName('section'); layout.addWidget(self.heading)
        self.list = QListWidget(); self.list.setAccessibleName('待办与提醒'); layout.addWidget(self.list, 1)
        self.list.currentItemChanged.connect(lambda *_: self.update_buttons())
        row = QHBoxLayout(); layout.addLayout(row)
        self.complete = QPushButton('标记完成'); self.complete.clicked.connect(self.flip)
        self.snooze = QPushButton('延后 10 分钟'); self.snooze.clicked.connect(self.delay)
        self.remove = QPushButton('移除'); self.remove.clicked.connect(self.delete)
        for b in (self.complete, self.snooze, self.remove): row.addWidget(b)

        entry = QHBoxLayout(); layout.addLayout(entry)
        self.input = QLineEdit(); self.input.setMaxLength(190)
        self.input.setAccessibleName('新增待办或提醒')
        self.input.setPlaceholderText('写一件待办，或输入：20分钟后提醒我喝水')
        self.input.returnPressed.connect(self.add); entry.addWidget(self.input, 1)
        create = QPushButton('添加'); create.setObjectName('primary'); create.clicked.connect(self.add); entry.addWidget(create)
        self.note = QLabel(); self.note.setTextFormat(Qt.TextFormat.PlainText)
        self.note.setObjectName('hint'); self.note.setWordWrap(True); layout.addWidget(self.note)
        self.timer = QTimer(self); self.timer.setInterval(1000); self.timer.timeout.connect(self.refresh_time)
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def key(self):
        row = self.list.currentItem()
        return row.data(ROLE) if row else None

    def refresh_time(self):
        order = self.pet.tasks.upcoming()
        overdue = sum(r.due is not None and r.due <= time.time() for r in order)
        self.heading.setText(f'待办与提醒 · {len(order)} 件未完成' + (f' · {overdue} 件已到期' if overdue else ''))
        now = time.monotonic()
        mode, end = ('专注中', self.pet.focus_until) if self.pet.focus_until else ('安静中', self.pet.quiet_until)
        if end:
            left = math.ceil(max(0, end-now)) if math.isfinite(end) else None
            status = f'{mode} · {left // 60:02}:{left % 60:02} 剩余' if left is not None else f'{mode} · 手动恢复'
        else:
            status = '日常陪伴 · 等你安排'
        self.status.setText(status)
        if self._rows_signature != (self.pet.tasks.rows, overdue):
            self.refresh_list(overdue)

    def refresh_list(self, overdue):
        selected = self.key()
        self.list.clear()
        rows = self.pet.tasks.upcoming() + [r for r in reversed(self.pet.tasks.rows) if r.done]
        for r in rows:
            prefix = '已完成' if r.done else '已到期' if r.due is not None and r.due <= time.time() else '待办'
            item = QListWidgetItem(prefix + ('  ' + due_label(r.due) if r.due is not None else '') + '  ·  ' + r.title)
            item.setToolTip("<p>" + escape(r.title) + "</p>"); item.setData(ROLE, r.id); self.list.addItem(item)
            if r.id == selected: self.list.setCurrentItem(item)
        if not rows:
            item = QListWidgetItem('还没有事项。可以先写下今天最想完成的一件事。')
            item.setFlags(Qt.ItemFlag.NoItemFlags); self.list.addItem(item)
        self._rows_signature = (self.pet.tasks.rows, overdue)
        self.update_buttons()

    def refresh(self):
        self._rows_signature = None
        self.refresh_time()
        if self.pet.tasks.bad:
            self.note.setText('无法读取待办。已保护原记录，不会覆写。')
        elif not self.note.text():
            self.note.setText('只存在这台电脑。提醒需澜澜运行；专注、安静或全屏结束后补提醒。')

    def update_buttons(self):
        row = self.pet.tasks.get(self.key())
        self.complete.setText('恢复待办' if row and row.done else '标记完成')
        self.complete.setEnabled(bool(row)); self.remove.setEnabled(bool(row))
        self.snooze.setEnabled(bool(row and not row.done and row.due is not None))

    def action(self, fn):
        try:
            fn()
            self.refresh()
        except (OSError, ValueError) as exc:
            self.note.setText(str(exc))

    def add(self):
        text = self.input.text().strip()
        if not text: return
        def submit():
            self.note.setText(self.pet.add_hub_item(text))
            self.input.clear()
        self.action(submit)

    def flip(self):
        row = self.pet.tasks.get(self.key())
        if row: self.action(lambda: self.pet.tasks.update(row.id, done=not row.done))

    def delay(self):
        row = self.pet.tasks.get(self.key())
        if row and not row.done and row.due is not None:
            self.action(lambda: self.pet.tasks.update(row.id, due=time.time()+600, notified=False))

    def delete(self):
        key = self.key()
        if key and QMessageBox.question(self, '移除事项', '确定移除这条本地事项吗？') == QMessageBox.StandardButton.Yes:
            self.action(lambda: self.pet.tasks.remove(key))

