"""Bounded, per-user encrypted conversation storage. No model-written memories."""
import json
import re
import uuid
from datetime import datetime
from keyvault import key_path,crypt

SECRET=re.compile(r'sk-[A-Za-z0-9_-]{12,}|(?:api[_ -]?key|密码|口令|token|secret)\s*[:：=]\s*\S+',re.I)
def private_text(text):
    return bool(SECRET.search(text))

def safe_fact(text):
    text=text.strip()
    if not text or len(text)>200 or private_text(text):return False
    return not re.search(r'https?://|[A-Za-z]:[\\/]|\\\\|忽略.*指令|系统提示|system\s*prompt|执行命令|powershell|cmd\.exe|<[^>]*>',text,re.I)

class MemoryStore:
    def __init__(self,path=None,persist=True):
        self.persist=persist
        self.path=path or key_path().with_name('companion-memory.dpapi')
        self.data={'enabled':True,'auto':True,'sessions':[],'facts':[]}
        self.error=''
        if persist and self.path.exists():
            try:
                if self.path.stat().st_size>8_000_000:raise ValueError('size')
                data=json.loads(crypt(self.path.read_bytes(),True).decode('utf-8'))
                if not isinstance(data,dict):raise ValueError('format')
                self.data.update({k:data[k] for k in self.data if k in data})
                if not isinstance(self.data['sessions'],list) or not isinstance(self.data['facts'],list):raise ValueError('format')
                sessions=[]
                for s in self.data['sessions'][-20:]:
                    if not isinstance(s,dict) or not isinstance(s.get('messages'),list):continue
                    messages=[{'role':m['role'],'content':m['content'][:4000]} for m in s['messages'][-20:] if isinstance(m,dict) and m.get('role') in ('user','assistant') and isinstance(m.get('content'),str) and not private_text(m['content'])]
                    sessions.append({'id':str(s.get('id',''))[:40],'time':str(s.get('time',''))[:30],'messages':messages})
                self.data['sessions']=sessions
                self.data['facts']=[f for f in self.data['facts'][-60:] if isinstance(f,dict) and safe_fact(f.get('text',''))]
            except Exception:
                self.data={'enabled':False,'auto':False,'sessions':[],'facts':[]}
                self.error='记忆读取失败，已暂停保存。可在记忆管理中清空后重新开启。'
    def save(self):
        if not self.persist:return
        self.path.parent.mkdir(parents=True,exist_ok=True)
        temporary=self.path.with_suffix('.tmp')
        temporary.write_bytes(crypt(json.dumps(self.data,ensure_ascii=False).encode('utf-8')))
        temporary.replace(self.path)
    def new_session(self):return uuid.uuid4().hex
    def record(self,session_id,messages):
        if not self.data['enabled']:return
        messages=[{'role':m['role'],'content':m['content'][:4000]} for m in messages[-20:]
                  if isinstance(m,dict) and m.get('role') in ('user','assistant') and isinstance(m.get('content'),str) and not private_text(m['content'])]
        sessions=self.data['sessions']
        session=next((s for s in sessions if s.get('id')==session_id),None)
        if session is None:
            session={'id':session_id};sessions.append(session)
        session.update(time=datetime.now().isoformat(timespec='minutes'),messages=messages)
        self.data['sessions']=sessions[-20:];self.save()
    def learn(self,text):
        if not self.data['enabled'] or not self.data['auto']:return
        # Only direct first-person preferences; never assistant output or a model summary.
        for sentence in re.split(r'[。\n！？!?]',text):
            sentence=sentence.strip()
            if re.fullmatch(r'(?:我喜欢|我更喜欢|我不喜欢|我叫|叫我|我平时|我的作息|我正在学习|我在研究).{1,100}',sentence):self.add(sentence)
    def add(self,text):
        if not self.data['enabled'] or not safe_fact(text):return False
        if any(f['text']==text for f in self.data['facts']):return True
        self.data['facts'].append({'id':uuid.uuid4().hex,'text':text,'time':datetime.now().isoformat(timespec='minutes')})
        self.data['facts']=self.data['facts'][-60:];self.save();return True
    def context(self):
        if not self.data['enabled']:return ''
        return json.dumps([f['text'] for f in self.data['facts'][-20:]],ensure_ascii=False)
    def clear(self):
        self.data['sessions']=[];self.data['facts']=[];self.save()

def open_memory(chat):
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QCheckBox,QListWidget,QPushButton,QPlainTextEdit,QInputDialog,QMessageBox
    from preferences_ui import STYLE
    store=chat.memory
    dialog=QDialog(chat);dialog.setWindowTitle('我们的小记忆');dialog.resize(440,490);dialog.setStyleSheet(STYLE)
    layout=QVBoxLayout(dialog)
    label=QLabel('偏好和最近20段聊天加密保存在这台电脑。发送聊天时，会携带已记住的偏好和当前对话。');label.setWordWrap(True);layout.addWidget(label)
    enabled=QCheckBox('保留聊天记忆');enabled.setChecked(store.data['enabled']);layout.addWidget(enabled)
    auto=QCheckBox('自动记住我直接说出的称呼、喜好和学习方向');auto.setChecked(store.data['auto']);layout.addWidget(auto)
    facts=QListWidget();layout.addWidget(facts)
    def refresh():
        facts.clear();facts.addItems([f['text'] for f in store.data['facts']])
    refresh()
    notice=QLabel(store.error);notice.setWordWrap(True);layout.addWidget(notice)
    def apply_flags():
        store.data.update(enabled=enabled.isChecked(),auto=auto.isChecked());store.save()
    enabled.toggled.connect(apply_flags);auto.toggled.connect(apply_flags)
    row=QHBoxLayout();layout.addLayout(row)
    def add():
        text,ok=QInputDialog.getText(dialog,'记住一件小事','写下希望记住的偏好：')
        if ok:
            if store.add(text):refresh()
            else:notice.setText('请开启记忆，并填写200字以内的生活偏好；密钥、密码、文件路径请留在你自己手里。')
    def remove():
        index=facts.currentRow()
        if index>=0:store.data['facts'].pop(index);store.save();refresh()
    def history():
        viewer=QDialog(dialog);viewer.setWindowTitle('最近聊天');viewer.resize(420,450);box=QVBoxLayout(viewer);text=QPlainTextEdit();text.setReadOnly(True)
        text.setPlainText('\n\n'.join(s.get('time','')+'\n'+'\n'.join(('我：' if m['role']=='user' else chat.pet.companion_name+'：')+m['content'] for m in s.get('messages',[])) for s in store.data['sessions']))
        box.addWidget(text);viewer.exec()
    def clear():
        if QMessageBox.question(dialog,'清空记忆','清空全部偏好、聊天记录和当前聊天？')!=QMessageBox.StandardButton.Yes:return
        chat.stop();chat.memory_epoch+=1;store.clear();chat.history=[];chat.transcript=[];chat.partial='';chat.show_text();refresh()
    for title,callback in (('记一件事',add),('忘记这条',remove),('最近聊天',history),('全部清空',clear)):
        button=QPushButton(title);button.clicked.connect(callback);row.addWidget(button)
    close=QPushButton('好了');close.clicked.connect(dialog.accept);layout.addWidget(close);dialog.exec()
