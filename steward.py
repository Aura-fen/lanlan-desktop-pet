from storage import DATA
from steward_tasks import TaskBook,add_command,due_label
from keyvault import crypt
"""Allowlisted desktop companion tools and a compact control center."""
import ctypes
from ctypes import wintypes
import json
import os
import re
import shutil
import time
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMenu,QDialog,QVBoxLayout,QLabel,QPushButton,QGridLayout,QCheckBox,QLineEdit,QDialogButtonBox

TOOLS=[]

def computer_status():
    class Memory(ctypes.Structure):
        _fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(name,ctypes.c_ulonglong) for name in ('total','available','page_total','page_available','virtual_total','virtual_available','extended')]
    memory=Memory();memory.length=ctypes.sizeof(memory)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):raise OSError('内存状态读取失败')
    disk=shutil.disk_usage(os.environ.get('SystemDrive','C:')+'\\')
    class Power(ctypes.Structure):
        _fields_=[('ac',wintypes.BYTE),('flag',wintypes.BYTE),('percent',wintypes.BYTE),('reserved',wintypes.BYTE),('remaining',wintypes.DWORD),('full',wintypes.DWORD)]
    power=Power();ok=ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(power))
    return {'memory_used_percent':memory.load,'memory_available_GB':round(memory.available/1024**3,1),'system_disk_free_GB':round(disk.free/1024**3,1),'power':'接通电源' if ok and power.ac==1 else '电池供电' if ok and power.ac==0 else '未知','battery_percent':power.percent if ok and power.percent<=100 else None}

def execute(pet,name,args):
    if not isinstance(args,dict):raise ValueError('操作参数格式错误')
    if name=='computer_status':return computer_status()
    if name!='pet_control':raise ValueError('未知操作')
    action=args.get('action');minutes=args.get('minutes',25 if action=='focus' else 30)
    if isinstance(minutes,bool) or not isinstance(minutes,int) or not 1<=minutes<=180:raise ValueError('时长请设为1—180分钟')
    if action=='focus':pet.focus(minutes)
    elif action=='quiet':pet.quiet(minutes)
    elif action=='resume':pet.resume_life();pet.manual_context_until=0
    elif action in ('game_on','game_off'):
        if action=='game_off':pet.game_auto.setChecked(False)
        pet.game_toggle.setChecked(action=='game_on');pet.next_context_probe=0;pet.update_context()
    elif action in ('music_auto_on','music_auto_off'):pet.music_auto.setChecked(action=='music_auto_on')
    elif action=='home':pet.move_home()
    elif action=='settings':QTimer.singleShot(0,pet.control_center)
    elif action in ('wave','pat','sit','sleep','working','music','fish','stretch'):
        pet.switch_context(None)
        pet.start_action(action,manual=True)
    else:raise ValueError('未知桌宠动作')
    return {'done':True,'action':action,'minutes':minutes if action in ('focus','quiet') else None}

def local_command(pet,text):
    text=text.strip().rstrip('。！!')
    fixed={'进入游戏模式':('game_on','游戏模式已开启，退出时找托盘里的我就好。'),'退出游戏模式':('game_off','已退出游戏模式，自动游戏识别也暂停了。'),'恢复日常':('resume','好，继续按平常的作息陪你。'),'恢复作息':('resume','好，继续按平常的作息陪你。'),'听音乐':('music','好呀，躺着听一会儿。'),'睡一会儿':('sleep','那我侧躺休息一会儿。'),'回到右下角':('home','我回到右下角啦。'),'打开设置':('settings','管家设置已经打开。'),'关闭自动听歌':('music_auto_off','自动听歌已关闭。'),'开启自动听歌':('music_auto_on','自动听歌已开启。')}
    if text in fixed:
        action,reply=fixed[text];execute(pet,'pet_control',{'action':action});return reply
    match=re.fullmatch(r'(?:请|帮我|陪我)?(安静|专注)(?:一下|一会儿|一会|半小时|一小时|(?:\s*\d+\s*(?:分钟|分|小时)))',text)
    if match:
        mode=match.group(1);number=re.search(r'\d+',text)
        minutes=30 if '半小时' in text else 60 if '一小时' in text else int(number.group())*(60 if '小时' in text else 1) if number else 25 if mode=='专注' else 30
        execute(pet,'pet_control',{'action':'focus' if mode=='专注' else 'quiet','minutes':minutes})
        return f'好，我陪你{mode}{minutes}分钟。'
    if text in ('电脑状态','看看电脑状态','查看电脑状态'):
        info=execute(pet,'computer_status',{})
        return f"现在内存用了{info['memory_used_percent']}%，还有{info['memory_available_GB']}GB可用；系统盘剩余{info['system_disk_free_GB']}GB，当前{info['power']}。"
    return None

class PreviewStore:
    payload = None
    def read_bytes(self, name):
        if self.payload is None:
            raise FileNotFoundError
        return self.payload
    def write_bytes(self, name, data):
        self.payload = data

def install(base):
    class Steward(base):
        @property
        def companion_name(self):
            from identity import clean_name
            try:return clean_name(getattr(self,'config',{}).get('companion_name','GPT桌宠'))
            except ValueError:return 'GPT桌宠'
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            from identity import refresh
            refresh(self)
            self.tasks = (TaskBook(PreviewStore(), lambda data, decrypt=False: data)
                          if self.smoke_output is not None else TaskBook(DATA, crypt))
            self.next_reminder_probe = 0
            self.hub = None
            self.reminder_timer = QTimer(self)
            self.reminder_timer.setInterval(1000)
            self.reminder_timer.timeout.connect(self.check_reminders)
            self.reminder_timer.start()
            self.tray.messageClicked.connect(self.open_hub)

        def save_config(self):
            super().save_config()
            if self.smoke_output is None:
                from lanlan_desktop import config_path
                path=config_path();data=DATA.read_json('settings.json');data['companion_name']=self.companion_name
                DATA.write_json('settings.json',data)
        def make_menu(self):
            # Keep inherited option actions alive for the mode manager, behind the center.
            self.advanced_menu=super().make_menu()
            menu=QMenu(self)
            menu.addAction('找'+self.companion_name,self.open_chat)
            menu.addAction('今日管家',self.open_hub)
            menu.addAction('管家设置',self.control_center)
            self.passthrough_action=menu.addAction('鼠标穿透');self.passthrough_action.setCheckable(True)
            self.passthrough_action.setChecked(bool(self.config.get('life',{}).get('mouse_passthrough',False)))
            self.passthrough_action.toggled.connect(self.apply_mouse_passthrough)
            menu.addAction('安静 / 恢复',self.toggle_quiet)
            menu.addAction('看一次小彩蛋',lambda:QTimer.singleShot(280,self.preview_scene))
            menu.addSeparator()
            menu.addAction('挥手退出',self.begin_goodbye)
            return menu
        def toggle_quiet(self):
            if self.quiet_until:self.resume_life()
            else:self.quiet(30)
        def handle_command(self,text):
            stripped = text.strip().rstrip('。！!')
            if stripped in ('今日管家','打开今日管家','查看待办','查看提醒','我的待办'):
                QTimer.singleShot(0, self.open_hub)
                return '「今日管家」在这里，可以查看待办、提醒和专注计时。'
            if stripped in ('管家能做什么','管家帮助','本地指令'):
                return '试试「待办：整理数据」「20分钟后提醒我喝水」「明天09:30提醒我开会」「陪我专注25分钟」或「查看待办」。这些指令不会发给聊天模型。'
            return self.add_hub_item(text, free_title=False) or local_command(self,text)

        def control_center(self,initial=0):
            from preferences_ui import open_preferences
            open_preferences(self,initial)

        def open_hub(self):
            if self.hub is None:
                from steward_ui import TodayHub
                self.hub = TodayHub(self)
            self.hub.show()
            self.hub.raise_()
            self.hub.activateWindow()


        def add_hub_item(self, text, free_title=True):
            parsed = add_command(text)
            if parsed is None and not free_title:
                return None
            title, due = parsed if parsed is not None else (text, None)
            self.tasks.add(title, due)
            return f'已设提醒：{due_label(due)}。' if due is not None else '已加入本地待办。'


        def check_reminders(self):
            if (self.closing or self.smoke_output is not None or self.tasks.bad or self.quiet_until
                    or self.focus_until or self.game_active or getattr(self,'observed_game',False) or getattr(self,'opening_active',False) or self.full_hidden or not self.isVisible()):
                return
            from PySide6.QtWidgets import QSystemTrayIcon
            now = time.time()
            if now < self.next_reminder_probe:
                return
            self.next_reminder_probe = now + 5
            if self.preferences['fullscreen'] and self.is_fullscreen():
                return
            ready = self.tasks.due(now)
            if not ready:
                return
            supports_tray = QSystemTrayIcon.isSystemTrayAvailable() and QSystemTrayIcon.supportsMessages()
            if not supports_tray and not self.preferences['bubbles']:
                return
            try:
                self.tasks.mark_delivered({item.id for item in ready})
            except (OSError, ValueError):
                return
            message = f'{len(ready)} 条本地提醒已到时间，到「今日管家」查看。'
            if supports_tray:
                self.tray.showMessage('澜澜管家', message)
            else:
                self.say(message, 10)


    return Steward
