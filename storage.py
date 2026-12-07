"""Fixed application-data directory, filename allowlist and guarded atomic writes."""
import json
import os
from pathlib import Path
import stat
import sys
import uuid

NAMES=frozenset({'settings.json','deepseek.dpapi','deepseek-settings.json','companion-memory.dpapi','instance.lock','startup-check.png','steward.dpapi'})

def application_dir():
    if getattr(sys,'frozen',False):return Path(sys.executable).absolute().parent
    # The private development tree lives in a 源码 subfolder.
    folder=Path(__file__).absolute().parent
    return folder.parent if folder.name=='源码' else folder

class DataStore:
    def __init__(self,root):self.root=Path(root).absolute()
    @staticmethod
    def check_link(path):
        try:info=path.lstat()
        except FileNotFoundError:return
        if stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x400:
            raise PermissionError('数据路径包含链接或目录联接，已停止读写。')
        if stat.S_ISREG(info.st_mode) and info.st_nlink>1:
            raise PermissionError('数据文件包含硬链接，已停止读写。')
    def ensure(self,create=False):
        for ancestor in reversed((self.root,*self.root.parents)):self.check_link(ancestor)
        if create:self.root.mkdir(parents=True,exist_ok=True)
        if self.root.exists() and not self.root.is_dir():raise PermissionError('数据目录被其他文件占用。')
        return self.root
    def path(self,name):
        if not isinstance(name,str) or name not in NAMES:raise PermissionError('仅允许自身的记忆与配置文件。')
        self.ensure();path=self.root/name;self.check_link(path)
        if path.resolve().parent!=self.root.resolve():raise PermissionError('数据路径越界。')
        return path
    def read_bytes(self,name):
        path=self.path(name)
        if path.stat().st_size>8_000_000:raise ValueError('数据文件过大。')
        return path.read_bytes()
    def read_text(self,name):return self.read_bytes(name).decode('utf-8')
    def read_json(self,name):return json.loads(self.read_text(name))
    def write_bytes(self,name,data):
        if not isinstance(data,bytes) or len(data)>8_000_000:raise ValueError('保存内容过大。')
        target=self.path(name);self.ensure(create=True)
        temporary=self.root/(name+'.'+uuid.uuid4().hex+'.tmp')
        handle=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        try:
            with os.fdopen(handle,'wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
            self.path(name);temporary.replace(target)
        finally:
            if temporary.exists():temporary.unlink()
    def write_text(self,name,text):self.write_bytes(name,text.encode('utf-8'))
    def write_json(self,name,data):self.write_text(name,json.dumps(data,ensure_ascii=False,indent=2))

DATA=DataStore(application_dir()/'数据')
