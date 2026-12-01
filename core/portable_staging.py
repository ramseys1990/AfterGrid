"""Two private staging slots for portable transfers, no user-supplied path."""
import os
from pathlib import Path
import shutil
import stat
from contextlib import contextmanager

try:from . import portable_packages as p
except ImportError:import portable_packages as p

RESERVE=512*1024**2
MAX_FILE=p.MAX_TOTAL+p.INDEX_LIMIT+65536

def directory(data):
    path=Path(data)/"portable"
    path.mkdir(mode=0o700,exist_ok=True)
    if not stat.S_ISDIR(path.lstat().st_mode):raise ValueError("Unsafe transfer storage")
    return path

def slot(data,kind):
    if kind not in ("export","import"):raise ValueError("Invalid transfer slot")
    return directory(data)/(kind+".zip")

def size(path):
    try:info=path.lstat()
    except FileNotFoundError:return None
    if not stat.S_ISREG(info.st_mode):raise ValueError("Unsafe transfer file")
    return info.st_size

def status(data):
    return {kind:{"size_bytes":size(slot(data,kind)),"interrupted":size(slot(data,kind).with_suffix(".pending")) is not None}
            for kind in ("export","import")}

def clear(data,kind):
    path=slot(data,kind)
    for file in (path,path.with_suffix(".pending")):
        if size(file) is not None:file.unlink()

def capacity(data,expected):
    if type(expected) is not int or not 0<expected<=MAX_FILE:raise ValueError("Transfer size out of bounds")
    if shutil.disk_usage(directory(data)).free<expected+RESERVE:raise ValueError("Not enough temporary transfer storage")

@contextmanager
def stage(data,kind,expected):
    path=slot(data,kind);pending=path.with_suffix(".pending")
    if size(path) is not None or size(pending) is not None:
        raise ValueError("Clear the existing staged transfer first")
    capacity(data,expected)
    fd=os.open(pending,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb") as out:
            yield out
            out.flush();os.fsync(out.fileno())
        os.link(pending,path)
    finally:pending.unlink(missing_ok=True)

def open_export(data):
    path=slot(data,"export")
    # Acquire descriptor before the response leaves the serialized admission
    # context. Clearing a slot cannot change an already-open download.
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=MAX_FILE:raise ValueError("Invalid staged export")
        return os.fdopen(fd,"rb"),info.st_size
    except Exception:os.close(fd);raise
