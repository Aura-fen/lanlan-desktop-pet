"""Per-user Windows DPAPI credential storage, outside distributable files."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path

def key_path():
    return Path(os.environ['LOCALAPPDATA'])/'GPTCompanionPet'/'deepseek.dpapi'

class Blob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_byte))]

def crypt(data,decrypt=False):
    buffer=ctypes.create_string_buffer(data)
    source=Blob(len(data),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_byte)))
    result=Blob()
    dll=ctypes.windll.crypt32
    function=dll.CryptUnprotectData if decrypt else dll.CryptProtectData
    function.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    if not function(ctypes.byref(source),None,None,None,None,1,ctypes.byref(result)):
        raise OSError('Windows 密钥保护失败')
    try:return ctypes.string_at(result.data,result.size)
    finally:
        ctypes.windll.kernel32.LocalFree.argtypes=[ctypes.c_void_p]
        ctypes.windll.kernel32.LocalFree(result.data)

def save_key(value):
    value=value.strip()
    if not value:raise ValueError('请输入 API 密钥')
    if len(value)>512 or any(ord(c)<33 or ord(c)>126 for c in value):raise ValueError('密钥格式有误')
    path=key_path();path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(crypt(value.encode('utf-8')))

def load_key():
    path=key_path()
    if not path.exists():return ''
    return crypt(path.read_bytes(),True).decode('utf-8')
