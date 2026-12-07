"""Compact social-chat presentation; conversation logic lives in pet_chat."""
from PySide6.QtCore import Qt,QTimer,Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,
    QPlainTextEdit,QScrollArea,QMenu,QSizePolicy,QFrame,QGraphicsDropShadowEffect)

class MessageInput(QPlainTextEdit):
    submitted=Signal()
    def keyPressEvent(self,event):
        if event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter) and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.submitted.emit();event.accept()
        else:super().keyPressEvent(event)

class QuietStatus(QLabel):
    def setText(self,text):
        if text.startswith(('回复完成','已处理','陪你聊天')) or not text:
            super().setText('');self.hide()
        else:
            super().setText('正在输入…' if '正在想' in text else text)
            self.show()

class StopButton(QPushButton):
    def setEnabled(self,value):
        super().setEnabled(value);self.setVisible(value)

class BubbleFeed(QScrollArea):
    def __init__(self):
        super().__init__();self.setWidgetResizable(True);self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.body=QWidget();self.body.setStyleSheet('background:transparent;')
        self.column=QVBoxLayout(self.body);self.column.setContentsMargins(0,6,0,6);self.column.setSpacing(9);self.column.addStretch()
        self.setWidget(self.body);self.rows=[];self.messages=[]
    def set_messages(self,messages):
        messages=messages[-60:]
        bar=self.verticalScrollBar();follow=bar.maximum()-bar.value()<24
        if len(messages)==len(self.messages) and messages[:-1]==self.messages[:-1] and messages:
            self.rows[-1][1].setText(messages[-1][1])
        else:
            for row,label in self.rows:self.column.removeWidget(row);row.deleteLater()
            self.rows=[]
            for role,text in messages:
                row=QWidget();layout=QHBoxLayout(row);layout.setContentsMargins(0,0,0,0)
                bubble=QLabel(text);bubble.setTextFormat(Qt.TextFormat.PlainText);bubble.setWordWrap(True)
                bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                bubble.setMaximumWidth(250)
                bubble.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Minimum)
                color='#ded3f1' if role=='user' else '#ffffff'
                bubble.setStyleSheet(f'QLabel{{background:{color};color:#42384e;border-radius:12px;padding:9px 11px;font-size:13px;}}')
                if role=='user':layout.addStretch();layout.addWidget(bubble)
                else:layout.addWidget(bubble);layout.addStretch()
                self.column.insertWidget(self.column.count()-1,row);self.rows.append((row,bubble))
        self.messages=list(messages)
        if follow:QTimer.singleShot(0,lambda:bar.setValue(bar.maximum()))

def build_chat(chat,pet):
    chat.pet=pet;chat.history=[];chat.worker=None;chat.partial='';chat.transcript=[]
    chat.setWindowTitle(pet.companion_name);chat.resize(340,320);chat.setObjectName('friendChat')
    chat.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground,True)
    chat.setStyleSheet('QWidget#friendChat{background:transparent;} QFrame#chatPanel{background:#faf7ff;border:1px solid #e6d9f2;border-radius:23px;} QPushButton{background:transparent;color:#756486;border:0;padding:5px;} QPushButton:hover{background:#e7dfef;border-radius:10px;} QPlainTextEdit{background:#ffffff;color:#44384f;border:1px solid #e9e2ef;border-radius:16px;padding:7px;font-size:13px;} QScrollArea{background:transparent;} QScrollBar:vertical{width:5px;background:transparent;} QScrollBar::handle:vertical{background:#d3c8df;border-radius:2px;min-height:18px;}')
    outer=QVBoxLayout(chat);outer.setContentsMargins(8,8,8,10)
    panel=QFrame();panel.setObjectName('chatPanel');outer.addWidget(panel)
    shadow=QGraphicsDropShadowEffect(panel);shadow.setBlurRadius(13);shadow.setOffset(0,3);shadow.setColor(QColor(106,78,137,35));panel.setGraphicsEffect(shadow)
    layout=QVBoxLayout(panel);layout.setContentsMargins(14,12,14,12);layout.setSpacing(7)
    head=QHBoxLayout();avatar=QLabel('澜');avatar.setAlignment(Qt.AlignmentFlag.AlignCenter);avatar.setFixedSize(28,28)
    avatar.setStyleSheet('background:#d7c5eb;color:#67507e;border-radius:14px;')
    name=QLabel(pet.companion_name);chat.name_label=name;chat.avatar_label=avatar;avatar.setText(pet.companion_name[:1]);name.setStyleSheet('color:#544362;font-size:14px;font-weight:600;')
    more=QPushButton('•••');more.setFixedWidth(28);more.setToolTip('更多')
    def popup():
        menu=QMenu(chat)
        menu.addAction('重新聊起',chat.clear)
        from companion_memory import open_memory
        menu.addAction('我们的小记忆',lambda:open_memory(chat))
        menu.addAction('今日管家',pet.open_hub)
        menu.addAction('偏好设置',lambda:pet.control_center())
        menu.exec(more.mapToGlobal(more.rect().bottomLeft()))
    more.clicked.connect(popup)
    close=QPushButton('×');close.setFixedWidth(24);close.clicked.connect(chat.hide)
    head.addWidget(avatar);head.addWidget(name);head.addStretch();head.addWidget(more);head.addWidget(close);layout.addLayout(head)
    chat.view=BubbleFeed();layout.addWidget(chat.view,1)
    chat.status=QuietStatus();chat.status.setWordWrap(True);chat.status.setStyleSheet('color:#93829f;font-size:11px;background:transparent;');chat.status.hide();layout.addWidget(chat.status)
    row=QHBoxLayout();row.setSpacing(5)
    chat.input=MessageInput();chat.input.setPlaceholderText('说点什么…');chat.input.setFixedHeight(46);chat.input.submitted.connect(chat.send)
    chat.send_button=QPushButton('发送');chat.send_button.setStyleSheet('background:#cbb8e5;color:#49345d;border-radius:9px;padding:8px;');chat.send_button.clicked.connect(chat.send)
    chat.stop_button=StopButton('停一下');chat.stop_button.setEnabled(False);chat.stop_button.clicked.connect(chat.stop)
    row.addWidget(chat.input,1);row.addWidget(chat.stop_button);row.addWidget(chat.send_button);layout.addLayout(row)

def render_chat(chat):
    messages=[]
    for entry in chat.transcript:
        role='user' if entry.startswith('你：') else 'assistant'
        text=entry.split('：',1)[1] if '：' in entry else entry
        messages.append((role,text))
    if chat.partial:messages.append(('assistant',chat.partial))
    chat.view.set_messages(messages)
