import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from datetime import datetime, timedelta
import tempfile
import time
from unittest.mock import patch
from PySide6.QtWidgets import QSystemTrayIcon

import lanlan_desktop as m
from keyvault import crypt
from steward_tasks import TaskBook, add_command
from storage import DataStore

now = datetime(2026,12,6,15,0)
assert add_command('待办：整理数据',now)==('整理数据',None)
assert add_command('2小时后提醒我检查计算',now)==('检查计算',now.timestamp()+7200)
assert add_command('明天09:30提醒我核对数据',now)==('核对数据',datetime(2026,12,7,9,30).timestamp())
assert add_command('后天9点15分提醒我开会',now)[1]==datetime(2026,12,8,9,15).timestamp()
assert add_command('帮我解释一下这个术语',now) is None
for bad in ('0分钟后提醒我喝水','今天09:30提醒我核对数据','明天25:00提醒我开会','提醒我喝水','20分钟后提醒我'):
    try: add_command(bad,now)
    except ValueError: pass
    else: raise AssertionError(bad)

with tempfile.TemporaryDirectory() as d:
    data = DataStore(Path(d)/'数据')
    b=TaskBook(data,crypt)
    t=b.add('本机保密事项', time.time()-5)
    assert '本机保密事项'.encode() not in data.read_bytes('steward.dpapi')
    b=TaskBook(data,crypt)
    assert not b.bad and b.due(time.time())==[t]
    b.mark_delivered({t.id})
    assert TaskBook(data,crypt).due(time.time()) == []
    b.update(t.id,done=True)
    assert b.upcoming()==[]
    b.update(t.id,done=False,notified=False,due=time.time()+600)
    assert len(b.upcoming())==1 and not b.due(time.time())
    data.write_bytes('steward.dpapi',b'bad')
    bad=TaskBook(data,crypt)
    assert bad.bad
    try: bad.add('不可覆写')
    except ValueError: pass
    else: raise AssertionError('damaged records overwritten')
    assert data.read_bytes('steward.dpapi')==b'bad'

app=m.QApplication([])
w=m.PetWindow(m.resource_path('spritesheet.png'),smoke_output=Path('unused'))
w.timer.stop(); w.ambient_timer.stop(); w.reminder_timer.stop(); w.media.stop.set()
w.show()
w.open_hub()
hub=w.hub
assert hub.isVisible() and '今日管家' in hub.windowTitle()
hub.input.setText('核对图注'); hub.add()
hub.input.setText('明天09:30提醒我整理实验记录'); hub.add()
assert len(w.tasks.rows)==2 and hub.list.count()==2
hub.list.setCurrentRow(0); assert hub.snooze.isEnabled()
hub.delay(); assert w.tasks.upcoming()[0].due > time.time()+590
hub.flip(); assert len(w.tasks.upcoming())==1
hub.list.setCurrentRow(1); hub.flip(); assert len(w.tasks.upcoming())==2
hub.action(lambda: w.focus(25)); assert '专注中' in hub.status.text()
w.resume_life(); hub.refresh_time()
w.open_chat(); chat=w.chat_window
history=chat.history.copy()
with patch.object(chat,'persist',side_effect=AssertionError('local command persisted to chat')), patch('pet_chat.load_key',side_effect=AssertionError('local command reached cloud path')):
    chat.input.setPlainText('待办：汇总本周进度'); chat.send()
    chat.input.setPlainText('明天25:00提醒我'); chat.send()
assert len(w.tasks.rows)==3 and '时间请用' in chat.transcript[-1] and chat.history==history
w.tasks.add('待归档的今天事项',time.time()-60)
w.smoke_output=None
with patch.object(w,'is_fullscreen',return_value=False), patch.object(QSystemTrayIcon,'isSystemTrayAvailable',return_value=True), patch.object(QSystemTrayIcon,'supportsMessages',return_value=True), patch.object(QSystemTrayIcon,'showMessage') as note:
    w.quiet_until=time.monotonic()+60; w.check_reminders(); assert not note.called
    w.quiet_until=0; w.focus_until=time.monotonic()+60; w.check_reminders(); assert not note.called
    w.focus_until=0; w.full_hidden=True; w.check_reminders(); assert not note.called
    w.full_hidden=False; w.check_reminders(); assert note.call_count==1
    assert '待归档的今天事项' not in str(note.call_args)
    w.next_reminder_probe=0; w.check_reminders(); assert note.call_count==1
    assert any(r.notified for r in w.tasks.rows)
w.smoke_output=Path('unused')
hub.note.setText('')
hub.refresh(); app.processEvents()
assert hub.grab().save('../澜澜_今日管家预览.png')
hub.close(); chat.hide(); w.close(); w.cloud_widget.close(); w.bubble.close(); w.tray.hide()
print('PASS local parser, encrypted persisted tasks, damaged-record protection, Qt Today dashboard, focus/quiet, notification dedupe and cloud isolation')

