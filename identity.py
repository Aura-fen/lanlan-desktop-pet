import re
def clean_name(value):
    value=str(value).strip()
    if not 1<=len(value)<=16 or re.search(r'[\x00-\x1f<>\\/\u202a-\u202e\u2066-\u2069]',value):
        raise ValueError('名字请用1—16个普通文字或数字')
    return value

def refresh(pet):
    name=pet.companion_name
    pet.setWindowTitle(name+' · 陪伴')
    pet.tray.setToolTip(name+' · 桌面陪伴')
    if hasattr(pet,'chat_window'):
        chat=pet.chat_window;chat.setWindowTitle(name);chat.name_label.setText(name);chat.avatar_label.setText(name[:1])
    if hasattr(pet,'menu'):
        actions=pet.menu.actions()
        if actions:actions[0].setText('找'+name)
