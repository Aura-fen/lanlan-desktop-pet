from storage import DATA
"""One coherent preferences window with four lightweight pages."""
import json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QTabWidget,
    QWidget,QFormLayout,QCheckBox,QSpinBox,QComboBox,QLineEdit,QPushButton,QScrollArea)

STYLE='''QDialog{background:#f8f6fb;color:#4e415b;} QLabel{color:#62536f;} QTabWidget::pane{border:1px solid #e8e1ef;border-radius:10px;background:white;} QTabBar::tab{background:transparent;color:#93839e;padding:10px 20px;border:0;} QTabBar::tab:selected{color:#654b82;border-bottom:2px solid #b298ce;} QCheckBox{color:#645470;padding:4px;} QSpinBox,QComboBox,QLineEdit{background:#faf8fc;color:#50405f;border:1px solid #e0d6e9;border-radius:6px;padding:6px;} QPushButton{background:#ebe3f3;color:#675079;border:0;border-radius:7px;padding:8px 17px;} QPushButton:hover{background:#dfd1ed;} QScrollArea{border:0;background:white;}'''

def open_preferences(pet,initial=0):
    from pet_chat import settings,config_path
    from keyvault import key_path,save_key
    dialog=QDialog(pet);dialog.setWindowTitle(pet.companion_name+' · 偏好设置');dialog.resize(480,500);dialog.setStyleSheet(STYLE)
    outer=QVBoxLayout(dialog);outer.setContentsMargins(20,18,20,16);outer.setSpacing(10)
    title=QLabel('按你的习惯来');title.setStyleSheet('font-size:18px;color:#5c456e;font-weight:600;');outer.addWidget(title)
    sub=QLabel('让她舒服地陪在桌面上。');sub.setStyleSheet('color:#9b8ca5;font-size:12px;');outer.addWidget(sub)
    tabs=QTabWidget();outer.addWidget(tabs,1)
    forms=[]
    for name in ('日常','陪伴','外观','连接'):
        page=QWidget();page.setObjectName('preferencePage');page.setStyleSheet('QWidget#preferencePage{background:white;}');form=QFormLayout(page);form.setContentsMargins(18,20,18,18);form.setSpacing(13);form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(page);tabs.addTab(scroll,name);forms.append(form)
    fields={}
    def check(form,key,text,value):
        box=QCheckBox(text);box.setChecked(value);form.addRow(box);fields[key]=box;return box
    def spin(form,key,label,value,minimum,maximum,suffix):
        box=QSpinBox();box.setRange(minimum,maximum);box.setValue(value);box.setSuffix(suffix);form.addRow(label,box);fields[key]=box;return box
    pet_name=QLineEdit(pet.companion_name);pet_name.setMaxLength(16);forms[0].addRow('她的名字',pet_name)
    data_location=QLabel(str(DATA.root));data_location.setWordWrap(True);data_location.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse);forms[0].addRow('对话保存位置',data_location)
    pref=pet.preferences
    from PySide6.QtWidgets import QGridLayout
    clock_widget=QWidget();clock=QGridLayout(clock_widget);clock.setContentsMargins(0,0,0,6);clock.setSpacing(10)
    for i,(key,label) in enumerate((('wake','起床'),('study','上午学习'),('lunch','午休'),('afternoon','下午学习'),('evening','晚间放松'),('bedtime','睡觉'))):
        box=QSpinBox();box.setRange(0,23);box.setValue(pref[key]);box.setSuffix(' 点');box.setMinimumWidth(70);fields[key]=box
        clock.addWidget(QLabel(label),i//2,(i%2)*2);clock.addWidget(box,i//2,(i%2)*2+1)
    forms[0].addRow(clock_widget)
    check(forms[0],'weekend','周末多睡一会儿',pref['weekend'])
    check(forms[0],'late','今晚晚睡一小时',pref['late'])
    check(forms[0],'startup','登录电脑后自动回来',pref['startup'])
    for key,text,value in (('proactive','偶尔打招呼、关心我',pref['proactive']),('bubbles','显示简短气泡',pref['bubbles']),('mouse_passthrough','鼠标穿透（可从托盘恢复点击）',pref.get('mouse_passthrough',False)),('auto_game','围绕玩游戏聊两句',pref['auto_game']),('auto_music','围绕听音乐聊两句',pref['auto_music']),('browser_music','也留意浏览器媒体状态',pref['browser_music']),('fullscreen','全屏应用中暂时隐藏',pref['fullscreen'])):
        check(forms[1],key,text,value)
    spin(forms[1],'rest_minutes','学习多久提醒休息',pref['rest_minutes'],20,120,' 分钟')
    game_list=QLineEdit(pref.get('game_list',''));game_list.setPlaceholderText('选填：game.exe；多个用英文分号分开');forms[1].addRow('补充游戏名单',game_list)
    normal=pet.normal_game if pet.game_active and pet.normal_game else None
    current_scale=normal[0] if normal else pet.scale
    scale=QComboBox();scale.addItems(['小一点 · 75%','刚刚好 · 100%','大一点 · 125%','再大些 · 150%']);scale.setCurrentIndex((.75,1,1.25,1.5).index(current_scale));forms[2].addRow('澜澜的大小',scale)
    spin(forms[2],'opacity','不透明度',pref['opacity'],30,100,' %')
    spin(forms[2],'frequency','好奇与舒展间隔',pref['frequency'],2,30,' 分钟').setToolTip('较明显的小动作有随机停顿；眨眼另按20—45秒的低频节奏安排。')
    check(forms[2],'micro','轻眨眼、好奇观察与舒缓小动作',pref['micro'])
    check(forms[2],'cloud','小云偶尔出来玩',pref['cloud'])
    check(forms[2],'roaming','偶尔散步',pet.roaming)
    check(forms[2],'follow_cursor','鼠标靠近时看一眼',pet.follow_cursor)
    memory_button=QPushButton('我们的小记忆');memory_button.clicked.connect(lambda: (pet.open_chat(),__import__('companion_memory').open_memory(pet.chat_window)));forms[1].addRow(memory_button)
    text=QLabel('聊天使用 DeepSeek。日常提醒和常见短指令在本机处理。');text.setWordWrap(True);forms[3].addRow(text)
    model=QComboBox();model.setEditable(True);model.addItems(['deepseek-flash','deepseek-v4-pro','deepseek-chat','deepseek-reasoner']);model.setCurrentText(settings().get('model','deepseek-flash'));forms[3].addRow('聊天模型',model)
    key=QLineEdit();key.setEchoMode(QLineEdit.EchoMode.Password);key.setPlaceholderText('已保存，留空即可' if key_path().exists() else '填写你的 API 密钥');forms[3].addRow('API 密钥',key)
    hint=QLabel('密钥由当前 Windows 账户加密保存。发送的聊天、当前对话和已记住的偏好交给 DeepSeek 处理。');hint.setWordWrap(True);hint.setStyleSheet('color:#a093ab;font-size:11px;');forms[3].addRow(hint)
    note=QLabel('');note.setWordWrap(True);note.setStyleSheet('color:#ad657a;font-size:12px;');outer.addWidget(note)
    footer=QHBoxLayout();footer.addWidget(QLabel('GPT桌宠 4.4 · 统一管家'));footer.addStretch();cancel=QPushButton('取消');save=QPushButton('保存');save.setStyleSheet('background:#bda4d8;color:white;');footer.addWidget(cancel);footer.addWidget(save);outer.addLayout(footer)
    def accept():
        values={key:(widget.isChecked() if isinstance(widget,QCheckBox) else widget.value()) for key,widget in fields.items()}
        hours=[values[k] for k in ('wake','study','lunch','afternoon','evening','bedtime')]
        if hours!=sorted(set(hours)):
            tabs.setCurrentIndex(0);note.setText('把几个时间按一天的先后顺序排好就行。');return
        schedule_changed=any(values[k]!=pref[k] for k in ('wake','study','lunch','afternoon','evening','bedtime','weekend','late'))
        try:
            from identity import clean_name,refresh
            new_name=clean_name(pet_name.text())
            if values['startup']!=pref['startup']:pet.set_startup(values['startup'])
            if key.text().strip():save_key(key.text())
            DATA.write_json('deepseek-settings.json',{'model':model.currentText().strip()})
            roaming=values.pop('roaming');gaze=values.pop('follow_cursor')
            pref.update(values);pref['game_list']=game_list.text().strip()
            pet.set_roaming(roaming);pet.set_follow_cursor(gaze)
            pet.game_auto.setChecked(pref['auto_game']);pet.music_auto.setChecked(pref['auto_music']);pet.browser_action.setChecked(pref['browser_music']);pet.apply_mouse_passthrough(pref['mouse_passthrough'],save=False)
            new_scale=(.75,1,1.25,1.5)[scale.currentIndex()]
            if pet.game_active and pet.normal_game:
                pet.normal_game=(new_scale,pet.normal_game[1],pref['opacity']/100)
            else:pet.set_scale(new_scale);pet.setWindowOpacity(pref['opacity']/100)
            pet.config['companion_name']=new_name;refresh(pet)
            pet.micro_director.configure(pref['frequency'],__import__('time').monotonic())
            if schedule_changed:pet.apply_schedule()
            pet.save_config();pet.next_context_probe=0;dialog.accept()
        except Exception:note.setText('保存时遇到问题，检查一下连接配置或文件夹权限吧。')
    save.clicked.connect(accept);cancel.clicked.connect(dialog.reject);tabs.setCurrentIndex(max(0,min(3,initial)));dialog.exec()
