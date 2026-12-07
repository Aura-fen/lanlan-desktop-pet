import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
import tempfile
import json
from companion_rhythm import ConversationRhythm
from companion_memory import MemoryStore
from storage import DataStore
from keyvault import crypt

now=datetime(2026,12,7,8)
r=ConversationRhythm()
assert r.take('greeting',now)
assert not r.take('activity',now+timedelta(minutes=10))
r=ConversationRhythm(r.export())
assert not r.take('greeting',now+timedelta(hours=1))
for hours in (1,2,3):assert r.take('rest',now+timedelta(hours=hours))
assert r.take('period',now+timedelta(hours=7))
assert r.count==5
r=ConversationRhythm(r.export())
assert r.take('activity',now+timedelta(hours=8))
assert not r.take('rest',now+timedelta(hours=8,minutes=10))
unlimited=ConversationRhythm()
for minutes in range(0,16*60,45):
    assert unlimited.take('rest',now+timedelta(minutes=minutes))
assert unlimited.count>4
assert r.take('greeting',now+timedelta(days=1))
r=ConversationRhythm();r.touch(now)
assert not r.take('daily',now+timedelta(minutes=9))
assert r.take('daily',now+timedelta(minutes=11))
assert not r.take('daily',now-timedelta(hours=1))

with tempfile.TemporaryDirectory() as folder:
    m=MemoryStore(DataStore(folder))
    m.learn('我喜欢安静的音乐。我喜欢安静的音乐。')
    assert m.context()=='[]' and len(m.data['candidates'])==1
    m=MemoryStore(DataStore(folder));m.learn('我喜欢安静的音乐。')
    assert '音乐' in m.context() and not m.data['candidates']
    m.learn('我在研究催化剂');assert '催化剂' in m.context()
    future=datetime.now()+timedelta(days=31)
    with patch('companion_memory.datetime') as clock:
        clock.now.return_value=future
        assert '催化剂' not in m.context() and '音乐' in m.context()
    m.add('我在研究催化剂')
    with patch('companion_memory.datetime') as clock:
        clock.now.return_value=future;assert '催化剂' in m.context()
    m.learn('我叫小白');m.learn('叫我小紫')
    assert '小白' not in m.context() and '小紫' in m.context()
    assert '催化剂'.encode() not in m.path.read_bytes()
    m.data['enabled']=False;m.learn('我喜欢钢琴');assert not m.data['candidates']
    m.clear();assert not m.data['facts'] and not m.data['candidates']
    # An existing 4.4 profile retains its facts and chats after loading the new schema.
    legacy=dict(enabled=True,auto=True,facts=[dict(id='old',text='我喜欢紫色',time='2026-12-06')],sessions=[dict(id='chat',time='2026-12-06',messages=[dict(role='user',content='你好')])])
    m.store.write_bytes('companion-memory.dpapi',crypt(json.dumps(legacy,ensure_ascii=False).encode()))
    migrated=MemoryStore(m.store)
    assert '紫色' in migrated.context() and migrated.data['sessions'][0]['messages'][0]['content']=='你好'
    assert migrated.data['candidates']==[]

import lanlan_desktop as appmodule
app=appmodule.QApplication([])
w=appmodule.PetWindow(appmodule.resource_path('spritesheet.png'),smoke_output=Path('unused'))
w.timer.stop();w.ambient_timer.stop();w.reminder_timer.stop();w.media.stop.set();w.micro_timer.stop()
w.preferences['fullscreen']=False;w.show();w.state='idle';w.pending=None
w.rhythm=ConversationRhythm();w.last_tip=0
w.focus_until=1;assert not w.proactive_say('focus');w.focus_until=0
w.observed_game=True;assert not w.proactive_say('game');w.observed_game=False
w.open_chat();assert not w.proactive_say('chat');w.chat_window.hide()
assert w.proactive_say('安静陪你一会儿',8)
assert not w.proactive_say('重复提示')
for old,intermediate in (('working','stretch'),('music','stretch'),('sleep','sit')):
    w.pending=None;w.state=old;w.render();w.finish_action()
    assert w.state==intermediate and w.pending[0]=='idle'
    deadline=w.pending[3]
    with patch('time.monotonic',return_value=deadline+.01):w.tick()
    assert w.state=='idle' and w.pending is None
w.pending=None;w.start_action('sleep',manual=True);assert w.pending and w.pending[0]=='sleep'
w.start_action('wave',manual=True);assert w.pending is None and w.state=='wave'
w.chat_window.hide();w.close();w.cloud_widget.close();w.bubble.close();w.tray.hide()
print('PASS unlimited daily prompts with shared spacing, restart and clock rollback, conversation quiet gap, encrypted staged memories, expiry and explicit pinning, manual interruption and wake/work transitions')
