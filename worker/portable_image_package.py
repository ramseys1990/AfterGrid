"""A separate, fixed Kiwix prerequisite bundle, not a private recovery archive."""
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tarfile
import tempfile
import zipfile
from contextlib import contextmanager

try:from . import portable_image_admission as admission,portable_image_archive as archive,portable_image_identity as identity,recovery_assets
except ImportError:import portable_image_admission as admission,portable_image_archive as archive,portable_image_identity as identity,recovery_assets

LIMIT=archive.MAX_ARCHIVE+3*identity.MAX_MANIFEST+65536
BLOCK=1024**2
NAMES={"root.json","config.json","image.tar"}

def exact_raw(ref,expected):
    raw=subprocess.check_output(["docker","buildx","imagetools","inspect","--raw",ref],timeout=60)
    for candidate in (raw,raw.removesuffix(b"\n")):
        if len(candidate)<=identity.MAX_MANIFEST and identity.digest(candidate)==expected:return candidate
    raise ValueError("Exact reviewed registry evidence unavailable")

def evidence_from_registry(ref,platform):
    pin=admission.pinned_digest(ref)
    root=exact_raw(ref,pin)
    value=identity.checked_json(root,pin)
    child=None
    if value.get("mediaType") in tuple(identity.INDEX_TYPES):
        os_name,arch=platform.split("/")
        matches=[x for x in value["manifests"] if x.get("platform",{}).get("os")==os_name and
                 x.get("platform",{}).get("architecture")==arch and
                 x.get("platform",{}).get("variant","") in (("", "v8") if arch=="arm64" else ("",))]
        if len(matches)!=1:raise ValueError("Missing or ambiguous reviewed platform")
        selected,_=identity.descriptor(matches[0],identity.MANIFEST_TYPES)
        child=exact_raw("ghcr.io/kiwix/kiwix-serve@"+selected,selected)
    return root,child

def write(output,source,*,reviewed_ref,platform,root_bytes,manifest_bytes,config_bytes,confirmed=False):
    if confirmed is not True:raise ValueError("Confirm upstream redistribution obligations")
    pin=admission.pinned_digest(reviewed_ref)
    proof=identity.verify(pin,platform,root_bytes,manifest_bytes,config_bytes)
    source.seek(0,2);length=source.tell();source.seek(0)
    if not 0<length<=archive.MAX_ARCHIVE:raise ValueError("Saved image exceeds transfer limit")
    # Verify all layer bytes before publishing a source-side package, too.
    # Discard normalized output here; import independently repeats verification.
    with tempfile.TemporaryFile() as checked:
        if archive.normalize(source,checked,pinned_digest=pin,platform=platform,
                root_bytes=root_bytes,manifest_bytes=manifest_bytes,config_bytes=config_bytes)!=proof:
            raise ValueError("Reviewed image evidence changed")
    source.seek(0)
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as pack:
        pack.writestr("root.json",root_bytes)
        if manifest_bytes is not None:pack.writestr("platform.json",manifest_bytes)
        pack.writestr("config.json",config_bytes)
        with pack.open("image.tar","w",force_zip64=True) as out:
            count=0
            while chunk:=source.read(BLOCK):
                count+=len(chunk)
                if count>length:raise ValueError("Saved image changed")
                out.write(chunk)
            if count!=length:raise ValueError("Saved image changed")
    return proof

@contextmanager
def opened(path,stage):
    """Validate the fixed envelope and spool only the fixed archive member."""
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=LIMIT:
            raise ValueError("Invalid prerequisite package")
        end=zipfile._EndRecData(stream)
        if not end or end[zipfile._ECD_COMMENT_SIZE] or end[zipfile._ECD_DISK_NUMBER] or end[zipfile._ECD_DISK_START] or end[zipfile._ECD_ENTRIES_TOTAL] not in (3,4) or end[zipfile._ECD_ENTRIES_THIS_DISK]!=end[zipfile._ECD_ENTRIES_TOTAL] or not 0<end[zipfile._ECD_SIZE]<=4096:
            raise ValueError("Invalid prerequisite ZIP directory")
        try:
            with zipfile.ZipFile(stream,"r") as pack:
                rows=pack.infolist();names={x.filename for x in rows}
                if len(rows)!=len(names) or names not in (NAMES,NAMES|{"platform.json"}):
                    raise ValueError("Unexpected prerequisite package members")
                for member in rows:
                    mode=(member.external_attr>>16)&0xffff
                    limit=archive.MAX_ARCHIVE if member.filename=="image.tar" else identity.MAX_MANIFEST
                    if (member.is_dir() or stat.S_IFMT(mode) not in (0,stat.S_IFREG) or
                        member.orig_filename!=member.filename or member.compress_type!=zipfile.ZIP_STORED or
                        member.flag_bits&1 or member.compress_size!=member.file_size or not 0<member.file_size<=limit):
                        raise ValueError("Unsafe prerequisite member")
                evidence={"root_bytes":pack.read("root.json"),"config_bytes":pack.read("config.json"),
                          "manifest_bytes":pack.read("platform.json") if "platform.json" in names else None}
                size=pack.getinfo("image.tar").file_size
                if shutil.disk_usage(stage).free<size+archive.MAX_ARCHIVE+archive.MAX_LAYER+admission.RESERVE:
                    raise ValueError("Insufficient temporary image storage")
                with tempfile.TemporaryFile(dir=stage) as saved:
                    with pack.open("image.tar") as source:
                        count=0
                        while chunk:=source.read(BLOCK):
                            count+=len(chunk)
                            if count>size:raise ValueError("Saved image exceeds declared size")
                            saved.write(chunk)
                        if count!=size:raise ValueError("Truncated saved image")
                    saved.seek(0)
                    yield saved,evidence
        except (zipfile.BadZipFile,EOFError,RuntimeError,NotImplementedError) as exc:
            raise ValueError("Invalid prerequisite ZIP") from exc

def import_package(path,stage,*,reviewed_ref,confirmed=False):
    if confirmed is not True:raise ValueError("Confirm reviewed local prerequisite")
    stage=Path(stage)
    info=stage.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode&0o077:raise ValueError("Private staging required")
    with opened(path,stage) as (source,evidence):
        return admission.admit(source,stage,reviewed_ref=reviewed_ref,confirmed=True,**evidence)

def export_package(output,stage,*,reviewed_ref,confirmed=False):
    """Use only the reviewed locally present native image, not app data."""
    if confirmed is not True:raise ValueError("Confirm upstream redistribution obligations")
    stage=Path(stage)
    info=stage.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode&0o077:raise ValueError("Private staging required")
    platform=admission.docker("version","--format","{{.Server.Os}}/{{.Server.Arch}}")
    root,child=evidence_from_registry(reviewed_ref,platform)
    ident=json.loads(admission.docker("image","inspect","--format","{{json .Id}}",reviewed_ref))
    if not identity.SHA.fullmatch(ident):raise ValueError("Reviewed local image unavailable")
    if shutil.disk_usage(stage).free<2*archive.MAX_ARCHIVE+archive.MAX_LAYER+admission.RESERVE:
        raise ValueError("Insufficient temporary image storage")
    with tempfile.TemporaryDirectory(prefix="portable-export-",dir=stage) as tmp:
        path=Path(tmp)/"image.tar"
        recovery_assets.save_images([{"image_id":ident}],path)
        if not 0<path.stat().st_size<=archive.MAX_ARCHIVE:raise ValueError("Saved image exceeds transfer limit")
        with tarfile.open(path,"r:",tarinfo=archive.BoundedHeader) as native:
            members={}
            for member in native:
                if len(members)>=archive.MAX_MEMBERS or not archive.valid_path(member.name) or member.name in members:
                    raise ValueError("Invalid local image archive")
                members[member.name]=member
            rows=json.loads(archive.member_bytes(native,members,"manifest.json",identity.MAX_MANIFEST))
            if not isinstance(rows,list) or len(rows)!=1:raise ValueError("Expected one local image")
            config=archive.member_bytes(native,members,rows[0]["Config"],identity.MAX_MANIFEST)
        proof=identity.verify(admission.pinned_digest(reviewed_ref),platform,root,child,config)
        if proof["image_id"]!=ident:raise ValueError("Local image differs from reviewed registry")
        admission.exact_image(ident,proof)
        with path.open("rb") as source:
            return write(output,source,reviewed_ref=reviewed_ref,platform=platform,root_bytes=root,
                         manifest_bytes=child,config_bytes=config,confirmed=True)
