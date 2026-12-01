"""Fixed Kiwix image prerequisite admission; no services started.

Only a reviewed release digest anchors the incoming proof. Never load the
incoming Docker archive directly. The caller must hold the lifecycle lock
and supply an exclusive private staging directory. No tags are created.
"""
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile

try:
    from . import portable_image_archive as archive, portable_image_identity as identity
except ImportError:
    import portable_image_archive as archive
    import portable_image_identity as identity

REF=re.compile(r"ghcr\.io/kiwix/kiwix-serve(?::[A-Za-z0-9_.-]+)?@(sha256:[a-f0-9]{64})")
RESERVE=512*1024**2

def pinned_digest(ref):
    match=REF.fullmatch(ref) if isinstance(ref,str) else None
    if not match:raise ValueError("Expected release-pinned Kiwix image")
    return match[1]

def docker(*args,timeout=15):
    return subprocess.run(["docker",*args],check=True,capture_output=True,text=True,timeout=timeout).stdout.strip()

def image_ids():
    values=set(docker("image","ls","--all","--no-trunc","--quiet").splitlines())
    if any(not identity.SHA.fullmatch(x) for x in values):raise ValueError("Invalid Docker image inventory")
    return values

def tags():
    # Include dangling images by ID but compare only real named tags.
    rows=docker("image","ls","--all","--no-trunc","--format","{{json .}}").splitlines()
    result={}
    for line in rows:
        row=json.loads(line)
        if row["Repository"]=="<none>" or row["Tag"]=="<none>":continue
        key=row["Repository"]+":"+row["Tag"]
        if key in result and result[key]!=row["ID"]:raise ValueError("Ambiguous Docker tags")
        result[key]=row["ID"]
    return result

def exact_image(ident,evidence):
    info=json.loads(docker("image","inspect","--format","{{json .}}",ident))
    if (info["Id"]!=ident or info["Os"]+"/"+info["Architecture"]!=evidence["platform"] or
        info["RootFS"]["Layers"]!=evidence["diff_ids"]):
        raise ValueError("Local image identity differs from reviewed evidence")
    return ident

def admit(source,stage,*,reviewed_ref,root_bytes,manifest_bytes,config_bytes,confirmed=False):
    if confirmed is not True:raise ValueError("Confirm exact local image import")
    stage=Path(stage)
    info=stage.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode&0o077:
        raise ValueError("Exclusive private image staging required")
    platform=docker("version","--format","{{.Server.Os}}/{{.Server.Arch}}")
    pin=pinned_digest(reviewed_ref)
    proof=identity.verify(pin,platform,root_bytes,manifest_bytes,config_bytes)
    ident=proof["image_id"]
    # Verify every supplied layer even when the destination already has the image.
    # Reserve bounded local normalization space; Docker checks its own storage.
    if shutil.disk_usage(stage).free<archive.MAX_ARCHIVE+archive.MAX_LAYER+RESERVE:
        raise ValueError("Insufficient space for bounded image verification")
    with tempfile.TemporaryDirectory(prefix="verified-image-",dir=stage) as tmp:
        normalized=Path(tmp)/"image.tar"
        with normalized.open("xb") as out:
            verified=archive.normalize(source,out,pinned_digest=pin,platform=platform,
                root_bytes=root_bytes,manifest_bytes=manifest_bytes,config_bytes=config_bytes)
            out.flush();os.fsync(out.fileno())
        if verified!=proof:raise ValueError("Verified image identity changed")
        before=image_ids()
        original_tags=tags()
        if ident not in before:
            # Only freshly generated tag-free archive reaches native Docker.
            docker("image","load","--input",str(normalized),timeout=900)
        if image_ids()!=before|{ident} or tags()!=original_tags:
            raise ValueError("Unexpected Docker inventory or tag change; inspect manually")
        exact_image(ident,proof)
    return proof
