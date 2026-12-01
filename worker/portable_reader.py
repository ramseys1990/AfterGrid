"""Private, fixed slots and local Compose selection for the Kiwix prerequisite."""
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
from contextlib import contextmanager

try:from . import portable_image_package as package, portable_image_admission as admission
except ImportError:import portable_image_package as package, portable_image_admission as admission

def directory(state):
    folder=Path(state)/"portable-reader"
    folder.mkdir(mode=0o700,exist_ok=True)
    info=folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode&0o077:raise ValueError("Unsafe reader transfer directory")
    return folder

def reference(modules):
    path=Path(modules)/"kiwix"/"compose.yaml"
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=65536:raise ValueError("Reviewed reader release unavailable")
    matches=re.findall(r"^    image: ([^\s]+)$",path.read_text(),re.MULTILINE)
    if len(matches)!=1:raise ValueError("Expected one reviewed reader reference")
    admission.pinned_digest(matches[0])
    return matches[0]

def slot(state,kind):
    if kind not in ("import","export"):raise ValueError("Unknown transfer slot")
    return directory(state)/(kind+".zip")

def size(path):
    try:info=path.lstat()
    except FileNotFoundError:return None
    if not stat.S_ISREG(info.st_mode) or info.st_mode&0o077:raise ValueError("Unsafe reader transfer slot")
    return info.st_size

def status(state):
    return {kind:{"size_bytes":size(slot(state,kind)),"interrupted":size(slot(state,kind).with_suffix(".pending")) is not None}
            for kind in ("import","export")}

def clear(state,kind):
    path=slot(state,kind)
    for item in (path,path.with_suffix(".pending")):
        if size(item) is not None:item.unlink()

@contextmanager
def stage(state,kind,expected):
    path=slot(state,kind);pending=path.with_suffix(".pending")
    if size(path) is not None or size(pending) is not None:raise ValueError("Clear the existing temporary reader transfer first")
    if type(expected) is not int or not 0<expected<=package.LIMIT:raise ValueError("Invalid reader transfer size")
    if shutil.disk_usage(path.parent).free<expected+admission.RESERVE:raise ValueError("Insufficient reader transfer storage")
    fd=os.open(pending,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb") as out:
            yield out
            if not 0<out.tell()<=package.LIMIT:raise ValueError("Invalid reader transfer output")
            out.flush();os.fsync(out.fileno())
        os.link(pending,path)
    finally:pending.unlink(missing_ok=True)

def open_slot(state,kind):
    path=slot(state,kind)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_mode&0o077 or not 0<info.st_size<=package.LIMIT:
            raise ValueError("Invalid reader transfer")
        return os.fdopen(fd,"rb"),info.st_size
    except Exception:os.close(fd);raise

def atomic_json(path,value):
    fd,tmp=tempfile.mkstemp(prefix=".reader-",dir=path.parent)
    try:
        with os.fdopen(fd,"w") as out:
            json.dump(value,out,sort_keys=True);out.flush();os.fsync(out.fileno())
        os.replace(tmp,path)
    finally:Path(tmp).unlink(missing_ok=True)

def select(state,ref,proof):
    """Only called after authenticated admission, under serialized worker job."""
    admission.pinned_digest(ref)
    ident=proof["image_id"]
    admission.exact_image(ident,proof)
    folder=directory(state)
    # Publish the proof last; a partial override without proof is never used.
    atomic_json(folder/"compose.json",{"services":{"kiwix":{"image":ident,"pull_policy":"never"}}})
    atomic_json(folder/"selection.json",{"format":1,"reference":ref,"proof":proof})

def selection(state,modules,*,check_image=False):
    folder=Path(state)/"portable-reader"
    if not folder.exists() and not folder.is_symlink():return None
    folder=directory(state)
    path=folder/"selection.json"
    if size(path) is None:return None
    if not 0<size(path)<=16384:raise ValueError("Invalid reader selection")
    value=json.loads(path.read_text())
    if not isinstance(value,dict) or set(value)!={"format","reference","proof"} or type(value["format"]) is not int or value["format"]!=1:
        raise ValueError("Invalid reader selection")
    ref=reference(modules)
    if value["reference"]!=ref:return None # New reviewed core release; ordinary install/update policy applies.
    proof=value["proof"]
    if (not isinstance(proof,dict) or set(proof)!={"platform","manifest_digest","image_id","diff_ids"} or
        proof["platform"] not in ("linux/amd64","linux/arm64") or
        not isinstance(proof["image_id"],str) or not admission.identity.SHA.fullmatch(proof["image_id"]) or
        not isinstance(proof["manifest_digest"],str) or not admission.identity.SHA.fullmatch(proof["manifest_digest"]) or
        not isinstance(proof["diff_ids"],list) or len(proof["diff_ids"])>128 or
        any(not isinstance(x,str) or not admission.identity.SHA.fullmatch(x) for x in proof["diff_ids"])):
        raise ValueError("Invalid reader selection identity")
    override=folder/"compose.json"
    if size(override) is None or not 0<size(override)<=4096 or json.loads(override.read_text())!={"services":{"kiwix":{"image":proof["image_id"],"pull_policy":"never"}}}:
        raise ValueError("Invalid reader selection Compose override")
    if check_image:admission.exact_image(proof["image_id"],proof)
    return override,proof
