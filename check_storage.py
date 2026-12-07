"""Directory containment, link attacks, atomic writes and storage integration."""
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
from storage import DataStore
from companion_memory import MemoryStore
import keyvault
import pet_chat

with tempfile.TemporaryDirectory() as folder:
    base=Path(folder);root=base/'数据';outside=base/'外部.txt';outside.write_text('keep',encoding='utf-8')
    store=DataStore(root)
    store.write_json('settings.json',{'name':'澜澜'})
    assert store.read_json('settings.json')=={'name':'澜澜'}
    for name in ('../外部.txt','..\\外部.txt',str(outside),'settings.json:secret','sub/file.txt','arbitrary.txt'):
        try:store.write_bytes(name,b'bad')
        except PermissionError:pass
        else:raise AssertionError('path accepted: '+name)
    assert outside.read_text(encoding='utf-8')=='keep'
    target=root/'deepseek-settings.json';os.link(outside,target)
    for action in (lambda:store.read_bytes('deepseek-settings.json'),lambda:store.write_bytes('deepseek-settings.json',b'bad')):
        try:action()
        except PermissionError:pass
        else:raise AssertionError('hardlink accepted')
    target.unlink()
    if os.name=='nt':
        import _winapi
        junction=base/'联接';_winapi.CreateJunction(str(root),str(junction))
        try:DataStore(junction).write_bytes('settings.json',b'bad')
        except PermissionError:pass
        else:raise AssertionError('junction accepted')
        junction.rmdir()
    else:
        junction=base/'联接';junction.symlink_to(root,target_is_directory=True)
        try:DataStore(junction).read_bytes('settings.json')
        except PermissionError:pass
        else:raise AssertionError('symlink accepted')
        junction.unlink()
    try:store.write_bytes('settings.json',b'x'*8_000_001)
    except ValueError:pass
    else:raise AssertionError('oversize accepted')
    assert not list(root.glob('*.tmp'))
    with patch.object(keyvault,'DATA',store),patch.object(pet_chat,'DATA',store):
        keyvault.save_key('test-key-for-local-storage')
        assert keyvault.load_key()=='test-key-for-local-storage'
        store.write_json('deepseek-settings.json',{'model':'deepseek-flash'})
        assert pet_chat.settings()['model']=='deepseek-flash'
    memory=MemoryStore(store);memory.learn('我喜欢钢琴');memory.record('one',[{'role':'user','content':'你好'}])
    assert '钢琴' not in MemoryStore(store).context()
    memory.learn('我喜欢钢琴')
    assert '钢琴' in MemoryStore(store).context()
    assert {p.name for p in root.iterdir()}=={'settings.json','deepseek.dpapi','deepseek-settings.json','companion-memory.dpapi'}
    assert outside.read_text(encoding='utf-8')=='keep'
print('PASS filename allowlist, traversal/absolute path/ADS rejection, hardlink and junction rejection, bounded atomic save, key/API/memory integration, outside files unchanged')
