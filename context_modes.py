from storage import DATA
"""Game overlay and local Windows media-session companion modes."""
import asyncio
import ctypes
import os
from pathlib import Path
import sys
import threading
import time
from PySide6.QtCore import QPoint,Qt
from PySide6.QtWidgets import QInputDialog

MUSIC_APPS=('spotify','qqmusic','cloudmusic','music.ui','zunemusic','applemusic','musicbee','foobar','aimp','yesplaymusic')
GAME_EXES=('cs2.exe','dota2.exe','league of legends.exe','valorant-win64-shipping.exe','genshinimpact.exe','yuanshen.exe','starrail.exe','zenlesszonezero.exe','eldenring.exe','palworld-win64-shipping.exe','terraria.exe','stardew valley.exe')

class MediaMonitor:
    def __init__(self):
        self.playing=False
        self.source=''
        self.available=False
        self.error=''
        self.browser=False
        self.stop=threading.Event()
        self.thread=threading.Thread(target=self.run,daemon=True)
        self.thread.start()

    async def watch(self):
        import winrt.windows.foundation
        import winrt.windows.foundation.collections
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager,GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status
        manager=await Manager.request_async()
        self.available=True
        while not self.stop.is_set():
            active=[]
            try:
                for session in manager.get_sessions():
                    source=session.source_app_user_model_id.lower()
                    if session.get_playback_info().playback_status==Status.PLAYING:
                        if self.browser or any(app in source for app in MUSIC_APPS): active.append(source)
                self.playing=bool(active)
                self.source=active[0] if active else ''
                self.error=''
            except Exception as exc:
                self.playing=False;self.error=type(exc).__name__
            await asyncio.sleep(2)

    def run(self):
        initialized=False
        try:
            from winrt.runtime import init_apartment,uninit_apartment,ApartmentType
            init_apartment(ApartmentType.MULTI_THREADED);initialized=True
            asyncio.run(self.watch())
        except Exception as exc:
            self.error=type(exc).__name__;self.playing=False
        finally:
            if initialized: uninit_apartment()

def foreground_executable():
    if sys.platform!='win32': return ''
    from ctypes import wintypes
    user=ctypes.windll.user32;kernel=ctypes.windll.kernel32
    user.GetForegroundWindow.restype=wintypes.HWND
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    pid=wintypes.DWORD()
    user.GetWindowThreadProcessId(user.GetForegroundWindow(),ctypes.byref(pid))
    if pid.value==os.getpid(): return ''
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x1000,False,pid.value)
    if not handle:return ''
    try:
        buffer=ctypes.create_unicode_buffer(32768);size=wintypes.DWORD(32768)
        return buffer.value.lower() if kernel.QueryFullProcessImageNameW(handle,0,buffer,ctypes.byref(size)) else ''
    finally:kernel.CloseHandle(handle)

def game_path(path,custom=''):
    name=path.replace('\\','/').split('/')[-1].lower()
    names={item.strip().lower() for item in custom.split(';') if item.strip()}
    return bool(path) and (name in GAME_EXES or name in names or name.endswith('-win64-shipping.exe') or '/steamapps/common/' in path.replace('\\','/'))

def install(base):
    class ContextPet(base):
        def __init__(self,*args,**kwargs):
            self.context_ready=False;self.game_active=False;self.game_forced=False
            self.context_snapshot=None;self.context_state=None;self.normal_game=None;self.next_context_probe=0
            self.manual_context_until=0
            self.observed_game=False;self.observed_music=False;self.activity_pending=None
            self.activity_started=time.monotonic();self.game_since=0;self.game_reminded=0;self.session_reminded=False
            super().__init__(*args,**kwargs)
            for key,value in dict(auto_game=True,auto_music=True,browser_music=False,game_list='',mouse_passthrough=False).items():self.preferences.setdefault(key,value)
            self.apply_mouse_passthrough(self.preferences['mouse_passthrough'],save=False)
            self.media=MediaMonitor()
            self.context_ready=True
            self.tray.setToolTip('澜澜 · 游戏与音乐陪伴')
            self.game_auto.setChecked(self.preferences['auto_game'])
            self.music_auto.setChecked(self.preferences['auto_music'])
            self.browser_action.setChecked(self.preferences['browser_music'])
            from PySide6.QtWidgets import QApplication
            QApplication.instance().aboutToQuit.connect(self.media.stop.set)

        def make_menu(self):
            menu=super().make_menu()
            modes=menu.addMenu('游戏与音乐模式')
            self.game_toggle=modes.addAction('游戏模式（鼠标穿透，托盘退出）')
            self.game_toggle.setCheckable(True)
            self.game_toggle.toggled.connect(self.set_forced_game)
            self.game_auto=modes.addAction('自动识别游戏')
            self.game_auto.setCheckable(True)
            self.game_auto.toggled.connect(lambda value:self.set_option('auto_game',value))
            modes.addAction('设置游戏程序名单…',self.edit_games)
            self.music_auto=modes.addAction('播放音乐时自动听歌')
            self.music_auto.setCheckable(True)
            self.music_auto.toggled.connect(lambda value:self.set_option('auto_music',value))
            self.browser_action=modes.addAction('浏览器媒体也触发听歌')
            self.browser_action.setCheckable(True)
            self.browser_action.toggled.connect(lambda value:self.set_option('browser_music',value))
            self.media_status=modes.addAction('媒体检测：连接中…');self.media_status.setEnabled(False)
            return menu

        def set_option(self,key,value):
            if not self.context_ready:return
            self.preferences[key]=value;self.save_config();self.next_context_probe=0

        def set_forced_game(self,value):
            self.game_forced=value;self.next_context_probe=0

        def apply_mouse_passthrough(self,enabled,save=True):
            self.preferences['mouse_passthrough']=bool(enabled)
            visible=self.isVisible() and not getattr(self,'opening_active',False) and not getattr(self,'full_hidden',False)
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating,True)
            self.setWindowFlag(Qt.WindowType.WindowTransparentForInput,bool(enabled or self.game_active))
            if hasattr(self,'passthrough_action'):
                self.passthrough_action.blockSignals(True);self.passthrough_action.setChecked(bool(enabled));self.passthrough_action.blockSignals(False)
            if visible:self.show()
            if save:self.save_config()

        def edit_games(self):
            text,accepted=QInputDialog.getText(self,'游戏识别名单','填写游戏 exe 文件名，多个用英文分号隔开：',text=self.preferences['game_list'])
            if accepted:self.preferences['game_list']=text;self.save_config()

        def set_game(self,active):
            if active==self.game_active:return
            self.game_active=active
            if active:
                self.normal_game=(self.scale,self.pos(),self.windowOpacity())
                self.move_home()
                self.setWindowOpacity(self.preferences.get('opacity',100)/100)
                self.bubble.hide();self.cloud_widget.hide()
            self.setWindowFlag(Qt.WindowType.WindowTransparentForInput,bool(active or self.preferences.get('mouse_passthrough',False)))
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating,True)
            if not active and self.normal_game:
                scale,point,opacity=self.normal_game
                self.set_scale(scale);self.move(self.clamp_position(point));self.setWindowOpacity(opacity)
                self.normal_game=None
            self.full_hidden=False;self.show()
            self.tray.setToolTip(self.companion_name+(' · 鼠标穿透陪伴' if active else ' · 桌面陪伴'))

        def is_fullscreen(self):
            return False if self.game_active else super().is_fullscreen()

        def say(self,*args,**kwargs):
            if not self.game_active:super().say(*args,**kwargs)

        def switch_context(self,wanted):
            if wanted==self.context_state:return
            if wanted and self.context_state is None:
                self.context_snapshot={key:getattr(self,key) for key in ('state','frame_index','frame_time','action_until','sleep_until','next_auto_at','pending')}
            self.context_state=wanted
            if wanted:
                self.pending=None
                super().start_action(wanted,duration=365*86400)
            elif self.context_snapshot:
                saved=self.context_snapshot;self.context_snapshot=None
                for key,value in saved.items():setattr(self,key,value)
                if self.action_until and self.action_until<time.monotonic():self.finish_action()
                self.render()

        def update_context(self):
            now=time.monotonic()
            path=foreground_executable()
            detected=(game_path(path,self.preferences['game_list']) if path else self.observed_game) if self.preferences['auto_game'] else False
            playing=self.preferences['auto_music'] and self.media.playing
            if detected!=self.observed_game:
                self.activity_pending=('开游戏啦？我在旁边陪你，玩累了记得歇会儿。' if detected else '玩得怎么样？回来歇一会儿也好。',now+300)
                self.game_since=now if detected else 0;self.game_reminded=0
            elif playing!=self.observed_music:
                self.activity_pending=('放音乐啦，我也陪你安静听会儿。' if playing else '音乐停了，想不想聊两句？',now+300)
            self.observed_game=detected;self.observed_music=playing
            self.set_game(self.game_forced)
            self.media.browser=self.preferences['browser_music']
            self.media_status.setText('媒体检测：'+('已连接' if self.media.available and not self.media.error else self.media.error or '连接中…'))
            # Activity observations are conversation cues, not automatic pet-mode commands.
            self.switch_context(None)
            self.companion_reaction(now)

        def companion_reaction(self,now):
            if not self.preferences.get('proactive',True) or not self.preferences.get('bubbles',True):return
            if self.focus_until or self.quiet_until or self.game_active or self.full_hidden or not self.isVisible():return
            if now-getattr(self,'last_tip',0)<15*60:return
            if self.activity_pending:
                message,expires=self.activity_pending
                self.activity_pending=None
                if now>expires:return
            elif self.game_since and now-self.game_since>=45*60 and now-self.game_reminded>=45*60:
                message='玩了一阵子啦，活动一下手腕、喝口水吧。';self.game_reminded=now
            elif not self.observed_game and not self.session_reminded and now-self.activity_started>=2*3600:
                message='在电脑前待了好一阵啦，看看远处，让眼睛歇一歇。';self.session_reminded=True
            else:return
            if hasattr(self,'chat_window') and self.chat_window.isVisible():
                self.chat_window.transcript.append('澜澜：'+message);self.chat_window.show_text()
            else:self.say(message,9)
            self.last_tip=now

        def activity_context(self):
            return '本机仅观察到的陪伴提示：'+('有游戏程序在前台。' if self.observed_game else '当前没有识别到游戏前台。')+('音乐播放器正在播放。' if self.observed_music else '当前未检测到音乐播放。')+'这些只是状态，不包含屏幕内容；自然地聊，不必主动汇报检测结果。'

        def ambient(self):
            if self.context_ready and self.state!='boot' and not getattr(self,'opening_active',False):
                now=time.monotonic()
                if now>=self.next_context_probe:
                    self.next_context_probe=now+2
                    self.update_context()
            super().ambient()
            if self.game_active:
                self.cloud_widget.hide();self.bubble.hide()

        def tick(self):
            if self.context_state and not self.focus_until and not self.quiet_until:
                if self.pending:
                    super().tick()
                else:self.frame_index=0;self.render()
                return
            super().tick()

        def start_action(self,name,*,duration=None,manual=False):
            if self.context_ready and manual:
                self.context_state=None;self.context_snapshot=None
                self.manual_context_until=time.monotonic()+(duration or 600)
            super().start_action(name,duration=duration,manual=manual)

        def focus(self,minutes):
            self.switch_context(None);super().focus(minutes)

        def quiet(self,minutes):
            self.switch_context(None);super().quiet(minutes)

        def save_config(self):
            super().save_config()
            if self.smoke_output is None and self.game_active and self.normal_game:
                from lanlan_desktop import config_path
                import json
                path=config_path();data=DATA.read_json('settings.json')
                scale,point,opacity=self.normal_game
                data.update(scale=scale,x=point.x(),y=point.y())
                DATA.write_json('settings.json',data)

    return ContextPet
