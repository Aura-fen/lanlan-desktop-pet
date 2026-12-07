from storage import DATA
"""Bounded, per-user encrypted conversation storage. No model-written memories."""
import json
import re
import uuid
from datetime import datetime, timedelta
from keyvault import key_path,crypt

SECRET=re.compile(r'sk-[A-Za-z0-9_-]{12,}|(?:api[_ -]?key|密码|口令|token|secret)\s*[:：=]\s*\S+',re.I)
def private_text(text):
    return bool(SECRET.search(text))

def safe_fact(text):
    if not isinstance(text,str):return False
    text=text.strip()
    if not text or len(text)>200 or private_text(text):return False
    return not re.search(r'https?://|[A-Za-z]:[\\/]|\\\\|忽略.*指令|系统提示|system\s*prompt|执行命令|powershell|cmd\.exe|<[^>]*>',text,re.I)

class MemoryStore:
    def __init__(self,store=None,persist=True):
        self.persist=persist
        self.store=store or DATA
        self.path=self.store.path('companion-memory.dpapi')
        self.data={'enabled':True,'auto':True,'sessions':[],'facts':[],'candidates':[]}
        self.error=''
        if persist and self.path.exists():
            try:
                if self.path.stat().st_size>8_000_000:raise ValueError('size')
                data=json.loads(crypt(self.store.read_bytes('companion-memory.dpapi'),True).decode('utf-8'))
                if not isinstance(data,dict):raise ValueError('format')
                self.data.update({k:data[k] for k in self.data if k in data})
                if not isinstance(self.data['sessions'],list) or not isinstance(self.data['facts'],list):raise ValueError('format')
                sessions=[]
                for s in self.data['sessions'][-20:]:
                    if not isinstance(s,dict) or not isinstance(s.get('messages'),list):continue
                    messages=[{'role':m['role'],'content':m['content'][:4000]} for m in s['messages'][-20:] if isinstance(m,dict) and m.get('role') in ('user','assistant') and isinstance(m.get('content'),str) and not private_text(m['content'])]
                    sessions.append({'id':str(s.get('id',''))[:40],'time':str(s.get('time',''))[:30],'messages':messages})
                self.data['sessions']=sessions
                self.data['facts']=[f for f in self.data['facts'][-60:] if isinstance(f,dict) and isinstance(f.get('text'),str) and safe_fact(f['text'])]
                candidates=self.data.get('candidates',[])
                self.data['candidates']=[f for f in candidates[-60:] if isinstance(f,dict) and isinstance(f.get('text'),str) and safe_fact(f['text']) and isinstance(f.get('count'),int)] if isinstance(candidates,list) else []
            except Exception:
                self.data={'enabled':False,'auto':False,'sessions':[],'facts':[],'candidates':[]}
                self.error='记忆读取失败，已暂停保存。可在记忆管理中清空后重新开启。'
    def save(self):
        if not self.persist:return
        self.store.write_bytes('companion-memory.dpapi',crypt(json.dumps(self.data,ensure_ascii=False).encode('utf-8')))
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
        # Repeated direct statements become preferences; current projects expire locally.
        seen=set()
        for sentence in re.split(r'[。\n！？!?]',text):
            sentence=sentence.strip()
            if sentence in seen or not safe_fact(sentence):continue
            seen.add(sentence)
            if not re.fullmatch(r'(?:我喜欢|我更喜欢|我不喜欢|我叫|叫我|我平时|我的作息|我正在学习|我在研究).{1,100}',sentence):continue
            if sentence.startswith(('我叫','叫我')):
                self.add(sentence,source='auto');continue
            if sentence.startswith(('我正在学习','我在研究')):
                self.add(sentence,source='recent',expires=(datetime.now()+timedelta(days=30)).isoformat(timespec='minutes'));continue
            candidates=self.data['candidates']
            # Candidate observations live for 30 days and stay out of API context.
            cutoff=(datetime.now()-timedelta(days=30)).isoformat(timespec='minutes')
            candidates[:]=[f for f in candidates if str(f.get('time',''))>=cutoff]
            candidate=next((f for f in candidates if f['text']==sentence),None)
            if candidate is None:
                candidates.append(dict(text=sentence,count=1,time=datetime.now().isoformat(timespec='minutes')))
            else:
                candidate['count']+=1
                if candidate['count']>=2:
                    self.add(sentence,source='auto');candidates.remove(candidate)
            self.data['candidates']=candidates[-60:];self.save()
    def add(self,text,source='manual',expires=''):
        if not self.data['enabled'] or not safe_fact(text):return False
        old=next((f for f in self.data['facts'] if f['text']==text),None)
        if old:
            if source=='manual':old.update(source='manual',expires='')
            elif source=='recent' and old.get('source')=='recent':old['expires']=expires
            self.save();return True
        if text.startswith(('我叫','叫我')):
            self.data['facts']=[f for f in self.data['facts'] if not f['text'].startswith(('我叫','叫我'))]
        self.data['facts'].append({'id':uuid.uuid4().hex,'text':text,'time':datetime.now().isoformat(timespec='minutes'),'source':source,'expires':expires})
        self.data['facts']=self.data['facts'][-60:]
        self.data['candidates']=[f for f in self.data['candidates'] if f['text']!=text]
        self.save();return True
    def context(self):
        if not self.data['enabled']:return ''
        now=datetime.now().isoformat(timespec='minutes')
        return json.dumps([f['text'] for f in self.data['facts'] if not f.get('expires') or str(f['expires'])>=now][-20:],ensure_ascii=False)
    def clear(self):
        self.data['sessions']=[];self.data['facts']=[];self.data['candidates']=[];self.save()

def open_memory(chat):
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QCheckBox,QListWidget,QPushButton,QPlainTextEdit,QInputDialog,QMessageBox
    from preferences_ui import STYLE
    store=chat.memory
    dialog=QDialog(chat);dialog.setWindowTitle('我们的小记忆');dialog.resize(520,490);dialog.setStyleSheet(STYLE)
    layout=QVBoxLayout(dialog)
    label=QLabel('反复聊到的喜好会慢慢记住，近期学习与研究记30天。手动记下的事长期保留。记忆与最近20段聊天在本机加密保存。');label.setWordWrap(True);layout.addWidget(label)
    enabled=QCheckBox('保留聊天记忆');enabled.setChecked(store.data['enabled']);layout.addWidget(enabled)
    auto=QCheckBox('从我直接说的话里逐渐熟悉我');auto.setChecked(store.data['auto']);layout.addWidget(auto)
    facts=QListWidget();layout.addWidget(facts)
    def refresh():
        facts.clear()
        facts.addItems([('近期（30天） · ' if f.get('expires') else '偏好 · ')+f['text'] for f in store.data['facts']])
        facts.addItems(['慢慢了解中 · '+f['text'] for f in store.data['candidates']])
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
        if index<0:return
        if index<len(store.data['facts']):store.data['facts'].pop(index)
        else:store.data['candidates'].pop(index-len(store.data['facts']))
        store.save();refresh()
    def edit():
        index=facts.currentRow()
        if index<0:return
        collection=store.data['facts'] if index<len(store.data['facts']) else store.data['candidates']
        position=index if collection is store.data['facts'] else index-len(store.data['facts'])
        text,ok=QInputDialog.getText(dialog,'改一改记忆','这件事应该记成：',text=collection[position]['text'])
        if ok and store.data['enabled'] and safe_fact(text):
            collection.pop(position);store.add(text.strip());refresh()
    def history():
        viewer=QDialog(dialog);viewer.setWindowTitle('最近聊天');viewer.resize(420,450);box=QVBoxLayout(viewer);text=QPlainTextEdit();text.setReadOnly(True)
        text.setPlainText('\n\n'.join(s.get('time','')+'\n'+'\n'.join(('我：' if m['role']=='user' else chat.pet.companion_name+'：')+m['content'] for m in s.get('messages',[])) for s in store.data['sessions']))
        box.addWidget(text);viewer.exec()
    def clear():
        if QMessageBox.question(dialog,'清空记忆','清空全部偏好、聊天记录和当前聊天？')!=QMessageBox.StandardButton.Yes:return
        chat.stop();chat.memory_epoch+=1;store.clear();chat.history=[];chat.transcript=[];chat.partial='';chat.show_text();refresh()
    for title,callback in (('记一件事',add),('改一改',edit),('忘记这条',remove),('最近聊天',history),('全部清空',clear)):
        button=QPushButton(title);button.clicked.connect(callback);row.addWidget(button)
    close=QPushButton('好了');close.clicked.connect(dialog.accept);layout.addWidget(close);dialog.exec()
