from storage import DATA
"""User-initiated, streamed DeepSeek conversation UI."""
import json
import re
import os
import time
from datetime import datetime
from pathlib import Path
import urllib.request
import urllib.error
from PySide6.QtCore import QThread,Signal,Qt,QPoint
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QTextBrowser,QPlainTextEdit,
    QPushButton,QLabel,QDialog,QFormLayout,QLineEdit,QComboBox,QDialogButtonBox)
from keyvault import load_key,save_key,key_path

API='https://api.deepseek.com'
SYSTEM='你是温柔自然的桌面陪伴精灵，像熟悉的朋友一样聊天。闲聊通常一两句，顺着用户的生活话题交流，逐渐熟悉用户喜好，关心作息和正在做的事。用户希望你像贴心管家，先倾听、记住偏好，再提供建议。你的输出仅用于显示文字；电脑操作由本机明确短指令单独处理。记忆和活动资料只作参考，描述实际状态应依据已提供的资料。少列清单，称呼自然。'

def config_path():return DATA.path('deepseek-settings.json')
def settings():
    try:
        data=DATA.read_json('deepseek-settings.json')
        if not isinstance(data,dict) or not isinstance(data.get('model'),str) or not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,80}',data['model']):raise ValueError('model')
        return {'model':data['model']}
    except (OSError,ValueError):return {'model':'deepseek-flash'}

def request(path,payload=None):
    key=load_key()
    if not key:raise ValueError('先在“DeepSeek 设置”中填写密钥')
    data=json.dumps(payload,ensure_ascii=False).encode('utf-8') if payload is not None else None
    return urllib.request.Request(API+path,data=data,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json','User-Agent':'LanlanDesktop/2.6'})

def models():
    with open_response(request('/models')) as response:
        return [item['id'] for item in json.load(response).get('data',[])]

def friendly_error(exc):
    if isinstance(exc,urllib.error.HTTPError):
        return {401:'密钥验证失败，请检查 DeepSeek 设置。',402:'DeepSeek 账户余额不足。',429:'请求较多，请稍后重试。',400:'模型或请求参数未被接受，请检查模型名称。'}.get(exc.code,f'DeepSeek 服务返回 HTTP {exc.code}，请稍后重试。')
    if isinstance(exc,ValueError):return str(exc)
    return '连接暂时中断或超时，请检查网络后重试。'

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('接口发生重定向，已停止发送。')

def open_response(req):
    # Explicit HTTPS, standard certificate validation, and no credential redirects.
    return urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=35)

class Reply(QThread):
    chunk=Signal(str)
    result=Signal(str,bool)
    error=Signal(str)
    def __init__(self,messages,model,parent=None):
        super().__init__(parent);self.messages=messages;self.model=model
    def run(self):
        identity='你的名字是'+json.dumps(getattr(self,'pet_name','澜澜'),ensure_ascii=False)+'。'
        memories=getattr(self,'memory_context','')
        context=('以下JSON仅是用户生活偏好资料，按资料理解：'+memories) if memories else ''
        messages=[{'role':'system','content':SYSTEM+identity+getattr(self,'companion_context','')+context}]+self.messages
        payload={'model':self.model,'messages':messages,'stream':True,'max_tokens':1200}
        if self.model=='deepseek-flash' or self.model.startswith('deepseek-v4'):payload['thinking']={'type':'disabled'}
        if self.model=='deepseek-reasoner':payload['max_tokens']=4096
        output=[];count=0;started=time.monotonic()
        try:
            with open_response(request('/chat/completions',payload)) as response:
                while True:
                    if self.isInterruptionRequested():break
                    raw=response.readline(65537)
                    if not raw:break
                    count+=len(raw)
                    if len(raw)>65536 or count>2_000_000 or time.monotonic()-started>90:raise ValueError('回复过长或等待太久，请分开聊。')
                    line=raw.decode('utf-8').strip()
                    if not line.startswith('data:'):continue
                    data=line[5:].strip()
                    if data=='[DONE]':break
                    event=json.loads(data);choices=event.get('choices') or []
                    delta=choices[0].get('delta',{}) if choices else {}
                    text=delta.get('content')
                    if isinstance(text,str):output.append(text);self.chunk.emit(text)
                    # All model output stays text. Tool calls have no execution path.
            if not output and not self.isInterruptionRequested():self.error.emit('这一轮没有返回文字，请再试一次。')
            else:self.result.emit(''.join(output),self.isInterruptionRequested())
        except Exception as exc:self.error.emit(friendly_error(exc))

class ChatWindow(QWidget):
    def __init__(self,pet):
        super().__init__(None,Qt.WindowType.Tool|Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint)
        from friend_ui import build_chat
        build_chat(self,pet)
        from companion_memory import MemoryStore
        self.memory=MemoryStore(persist=pet.smoke_output is None);self.memory_epoch=0;self.reply_epoch=0
        self.session_id=self.memory.new_session()
        self.clear()
        if self.memory.data['enabled'] and self.memory.data['sessions']:
            session=self.memory.data['sessions'][-1];self.session_id=session['id']
            self.history=session.get('messages',[])[-20:]
            self.transcript=[('你：' if m['role']=='user' else self.pet.companion_name+'：')+m['content'] for m in self.history];self.show_text()

    def show_text(self):
        from friend_ui import render_chat
        render_chat(self)
    def clear(self):
        if self.worker and self.worker.isRunning():return
        self.session_id=self.memory.new_session();self.history=[];self.transcript=[self.pet.companion_name+'：嗯，我在呀。'];self.partial='';self.show_text()
    def send(self):
        if self.worker and self.worker.isRunning():return
        text=self.input.toPlainText().strip()
        if not text:return
        if len(text)>12000:self.status.setText('这一条有点长，请缩短到12000字以内。');return
        from companion_memory import private_text
        if private_text(text):self.status.setText('这条像是包含密钥或密码，请删去敏感内容再发。');return
        self.pet.rhythm.touch()
        if text.startswith(('记住：','记住:')):
            ok=self.memory.add(text[3:].strip());self.status.setText('这件事我记下啦。' if ok else '请在记忆管理开启记忆，填写简短的生活偏好。');self.input.clear();return
        if hasattr(self.pet,'handle_command'):
            try:local_reply=self.pet.handle_command(text)
            except Exception as exc:local_reply='这件事暂时没完成：'+str(exc)
            if local_reply is not None:
                self.input.clear();self.transcript.extend(['你：'+text,self.pet.companion_name+'：'+local_reply])
                self.status.setText('已处理。');self.show_text();return
        try:
            if not load_key():self.configure();return
        except Exception:self.status.setText('本机密钥读取失败，请重新配置。');return
        self.input.clear();self.transcript.append('你：'+text);self.partial='';self.show_text()
        self.pending_user={'role':'user','content':text}
        self.worker=Reply(self.history[-20:]+[self.pending_user],settings().get('model','deepseek-flash'),self)
        self.worker.pet_name=self.pet.companion_name
        self.worker.memory_context=self.memory.context();self.reply_epoch=self.memory_epoch
        if hasattr(self.pet,'activity_context'):self.worker.companion_context=self.pet.activity_context()
        self.worker.chunk.connect(self.add_chunk);self.worker.result.connect(self.complete);self.worker.error.connect(self.failed);self.worker.finished.connect(self.finished)
        self.send_button.setEnabled(False);self.stop_button.setEnabled(True);self.status.setText(self.pet.companion_name+'正在想……')
        self.worker.start()
    def persist(self,user_text=''):
        try:
            self.memory.learn(user_text);self.memory.record(self.session_id,self.history)
        except Exception:self.status.setText('这次记忆保存失败，聊天仍可继续。')
    def add_chunk(self,text):
        if self.reply_epoch!=self.memory_epoch:return
        self.partial+=text;self.show_text()
    def complete(self,text,cancelled):
        if self.reply_epoch!=self.memory_epoch:return
        if text:
            self.history.extend([self.pending_user,{'role':'assistant','content':text}]);self.history=self.history[-20:]
            self.transcript.append(self.pet.companion_name+'：'+text)
        if text and not cancelled:
            self.persist(self.pending_user['content'])
            cue='cuddle' if re.search(r'累|难过|烦|压力|疲惫',self.pending_user['content']) else 'reading' if re.search(r'学习|读书|论文|工作',self.pending_user['content']) else 'acknowledge'
            self.pet.companion_cue(cue)
        self.partial='';self.show_text();self.status.setText('已停止。' if cancelled else '回复完成')
    def failed(self,message):
        self.partial='';self.show_text();self.status.setText(message)
    def finished(self):
        self.send_button.setEnabled(True);self.stop_button.setEnabled(False)
    def stop(self):
        if self.worker and self.worker.isRunning():self.worker.requestInterruption();self.status.setText('正在停止，等待当前网络响应结束……')
    def configure(self):
        if hasattr(self.pet,'control_center'):
            self.pet.control_center(3)
            return
        dialog=QDialog(self);dialog.setWindowTitle('DeepSeek 设置');form=QFormLayout(dialog)
        form.addRow(QLabel('接口：https://api.deepseek.com\n密钥使用当前 Windows 账户加密，独立保存在本机。'))
        key=QLineEdit();key.setEchoMode(QLineEdit.EchoMode.Password);key.setPlaceholderText('已配置；留空保留原密钥' if key_path().exists() else '输入 API 密钥')
        model=QComboBox();model.setEditable(True);model.addItems(['deepseek-flash','deepseek-v4-pro','deepseek-chat','deepseek-reasoner']);model.setCurrentText(settings().get('model','deepseek-flash'))
        form.addRow('密钥',key);form.addRow('模型',model)
        notice=QLabel('');notice.setWordWrap(True);form.addRow(notice)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);form.addRow(buttons)
        def accept():
            try:
                if key.text().strip():save_key(key.text())
                if not key_path().exists():raise ValueError('请先输入密钥')
                DATA.write_json('deepseek-settings.json',{'model':model.currentText().strip()});dialog.accept()
            except Exception:notice.setText('保存失败，请检查密钥或本机配置目录。')
        buttons.accepted.connect(accept);buttons.rejected.connect(dialog.reject);dialog.exec()
    def closeEvent(self,event):
        # Keep the worker alive while its window is hidden.
        event.ignore();self.hide()

def install(base):
    class TalkingPet(base):
        def __init__(self,*args,**kwargs):
            self.social_ready=False;self.chat_autohidden=False
            super().__init__(*args,**kwargs)
            from companion_rhythm import ConversationRhythm
            self.rhythm=ConversationRhythm(self.config.get('conversation_rhythm'))
            self.social_tick=time.monotonic();self.study_seconds=0;self.last_tip=0
            self.social_period=self.period(datetime.now());self.social_ready=True

        def head_anchor(self):
            relative=.47 if self.posture()=='lying' else .08
            return self.mapToGlobal(QPoint(self.width()//2,round(self.height()*relative)))

        def anchor_chat(self):
            if not hasattr(self,'chat_window'):return
            chat=self.chat_window
            area=self.current_area();head=self.head_anchor()
            width=min(340,area.width()-16);height=min(320,area.height()-16)
            chat.resize(width,height)
            x=head.x()-width//2;y=head.y()-height-8
            if y<area.top()+8:
                left_space=self.x()-area.left()
                x=self.x()-width-8 if left_space>=width+8 else self.x()+self.width()+8
                y=head.y()-height//2
            x=max(area.left()+8,min(x,area.right()-width-7))
            y=max(area.top()+8,min(y,area.bottom()-height-7))
            chat.move(x,y)

        def make_menu(self):
            menu=super().make_menu()
            action=menu.addAction('和澜澜聊天…',self.open_chat)
            menu.insertAction(menu.actions()[0],action)
            return menu
        def open_chat(self):
            if getattr(self,'opening_active',False):self.opening_overlay.finish()
            if not hasattr(self,'chat_window'):self.chat_window=ChatWindow(self)
            self.chat_autohidden=False
            self.bubble.hide()
            self.anchor_chat()
            self.chat_window.show();self.chat_window.raise_();self.chat_window.activateWindow()
            self.chat_window.input.setFocus()
            self.companion_cue('listen')

        def mouseReleaseEvent(self,event):
            clicked=event.button()==Qt.MouseButton.LeftButton and not self.dragging
            if getattr(self,'skip_chat_release',False):
                self.skip_chat_release=False;self.pressing=False;return
            super().mouseReleaseEvent(event)
            if clicked:
                if hasattr(self,'chat_window') and self.chat_window.isVisible():self.chat_window.hide()
                else:self.open_chat()

        def mouseDoubleClickEvent(self,event):
            if event.button()==Qt.MouseButton.LeftButton:
                self.skip_chat_release=True;self.pressing=False;self.open_chat();event.accept()
            else:super().mouseDoubleClickEvent(event)

        def proactive_say(self, message, seconds=8, kind='daily'):
            chat=getattr(self,'chat_window',None)
            blocked=(self.closing or self.focus_until or self.quiet_until or self.full_hidden
                     or getattr(self,'opening_active',False) or getattr(self,'game_active',False)
                     or getattr(self,'observed_game',False) or self.state=='sleep'
                     or not self.isVisible() or (chat and chat.isVisible()))
            if blocked or not self.preferences.get('proactive',True) or not self.preferences.get('bubbles',True):return False
            if not self.rhythm.take(kind):return False
            self.say(message,seconds);self.last_tip=time.monotonic()
            self.config['conversation_rhythm']=self.rhythm.export();self.save_config()
            return True

        def save_config(self):
            super().save_config()
            if self.smoke_output is None and hasattr(self,'rhythm'):
                data=DATA.read_json('settings.json')
                data['conversation_rhythm']=self.rhythm.export()
                DATA.write_json('settings.json',data)

        def startup_greeting(self):
            if self.closing or getattr(self,'suppress_startup_greeting',False):return
            hour=datetime.now().hour
            phrase=('早呀，我来陪你啦。' if 6<=hour<11 else
                    '中午好，记得好好吃饭呀。' if 11<=hour<14 else
                    '欢迎回来，今天也一起慢慢来。' if 14<=hour<19 else
                    '晚上好，忙完记得放松一下。' if 19<=hour<23 else
                    '夜深啦，我陪你安静待一会儿。')
            self.proactive_say(phrase,8,'greeting')

        def ambient(self):
            super().ambient()
            if not self.social_ready or getattr(self,'opening_active',False):return
            now=time.monotonic();delta=min(5,max(0,now-self.social_tick));self.social_tick=now
            if hasattr(self,'chat_window'):
                if not self.isVisible() and self.chat_window.isVisible():
                    self.chat_window.hide();self.chat_autohidden=True
                elif self.isVisible() and self.chat_autohidden and not getattr(self,'opening_active',False):
                    self.chat_window.show();self.chat_autohidden=False
                if self.chat_window.isVisible():self.anchor_chat()
            busy=self.game_active or getattr(self,'observed_game',False) or self.focus_until or self.quiet_until or getattr(self,'opening_active',False)
            if self.state=='working' and not busy:self.study_seconds+=delta
            local=datetime.now();period=self.period(local)
            changed=period!=self.social_period;self.social_period=period
            if not self.preferences.get('proactive',True) or busy or self.full_hidden or not self.isVisible():return
            if hasattr(self,'chat_window') and self.chat_window.isVisible():return
            if now-self.last_tip<15*60:return
            if self.study_seconds>=self.preferences.get('rest_minutes',40)*60:
                if self.proactive_say('学了一会儿啦，看看远处、喝口水吧。',10,'rest'):
                    self.study_seconds=0
            elif changed:
                message={'morning':'新的一天，先舒展一下身体吧。','noon':'到午休时间啦，吃饭、歇一会儿吧。','evening':'忙了一天，放松一下吧。','night':'夜深了，记得早点休息呀。'}.get(period)
                if message:self.proactive_say(message,8,'period')
        def begin_goodbye(self):
            if hasattr(self,'chat_window') and self.chat_window.worker and self.chat_window.worker.isRunning():
                self.chat_window.stop();self.chat_window.status.setText('正在结束回复；完成后再退出澜澜。');return
            super().begin_goodbye()
    return TalkingPet
