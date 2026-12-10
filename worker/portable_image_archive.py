"""Normalize a native Docker save to verified, tag-free image archive bytes.

Never load the incoming archive. Only the release-authenticated config and
ordered layer bytes may be copied to a newly generated archive. The caller
owns exclusive private staging and must discard partial output on failure.
"""
import gzip
import hashlib
import io
import json
import re
import tarfile
import tempfile
from contextlib import nullcontext

try:from . import portable_image_identity as identity
except ImportError:import portable_image_identity as identity

MAX_ARCHIVE=4*1024**3
MAX_LAYER=2*1024**3
MAX_MEMBERS=512
BLOCK=1024**2
PATH=re.compile(r"(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+")
CONFIG_PATH=re.compile(r"(?:blobs/sha256/[a-f0-9]{64}|[a-f0-9]{64}\.json)")
LAYER_PATH=re.compile(r"(?:blobs/sha256/[a-f0-9]{64}|[a-f0-9]{64}/layer\.tar)")

class BoundedHeader(tarfile.TarInfo):
    # Native image save uses ordinary members. Refuse extension metadata,
    # which can otherwise allocate memory before member limits are checked.
    def _proc_member(self,bundle):
        if self.type not in (tarfile.REGTYPE,tarfile.AREGTYPE,tarfile.DIRTYPE):
            raise ValueError("Unsupported saved image header")
        return super()._proc_member(bundle)

def valid_path(name):
    return isinstance(name,str) and len(name)<=256 and PATH.fullmatch(name) and all(
        part not in (".","..") for part in name.split("/"))

def add(bundle,name,source,size):
    info=tarfile.TarInfo(name)
    info.size=size;info.mode=0o600
    bundle.addfile(info,source)

def add_bytes(bundle,name,raw):
    add(bundle,name,io.BytesIO(raw),len(raw))

def member_bytes(bundle,members,name,limit):
    member=members.get(name)
    if member is None or not member.isfile() or not 0<member.size<=limit:
        raise ValueError("Missing or oversized image metadata")
    with bundle.extractfile(member) as source:
        raw=source.read(limit+1)
    if len(raw)!=member.size:raise ValueError("Truncated image metadata")
    return raw

def checked_layer(bundle,member,expected,limit,output):
    if not member.isfile() or not 0<member.size<=MAX_LAYER:
        raise ValueError("Invalid saved image layer")
    h=hashlib.sha256();count=0
    with bundle.extractfile(member) as source:
        magic=source.read(2);source.seek(0)
        with (gzip.GzipFile(fileobj=source) if magic==b"\x1f\x8b" else nullcontext(source)) as decoded:
            while chunk:=decoded.read(BLOCK):
                count+=len(chunk)
                if count>limit:raise ValueError("Uncompressed image exceeds transfer limit")
                h.update(chunk);output.write(chunk)
    if not count or "sha256:"+h.hexdigest()!=expected:
        raise ValueError("Saved image layer identity mismatch")
    output.seek(0)
    return count

def _normalize(source,output,review,limit=MAX_ARCHIVE,temporary_dir=None):
    """Copy only the reviewed configuration and layers, never archive tags."""
    source.seek(0,2);length=source.tell();source.seek(0)
    if not 0<length<=limit:raise ValueError("Saved image archive exceeds transfer limit")
    try:
        with tarfile.open(fileobj=source,mode="r:",tarinfo=BoundedHeader) as incoming:
            members={}
            for member in incoming:
                if len(members)>=MAX_MEMBERS or not valid_path(member.name) or member.name in members:
                    raise ValueError("Invalid or duplicate saved image member")
                if not (member.isfile() or member.isdir()) or member.sparse or not 0<=member.size<=limit:
                    raise ValueError("Unsupported saved image member")
                members[member.name]=member
            manifest=json.loads(member_bytes(incoming,members,"manifest.json",identity.MAX_MANIFEST),
                                object_pairs_hook=identity.unique,parse_constant=identity.invalid_constant)
            if not isinstance(manifest,list) or len(manifest)!=1 or not isinstance(manifest[0],dict):
                raise ValueError("Expected one saved image")
            row=manifest[0]
            config=row.get("Config");layers=row.get("Layers")
            if not isinstance(config,str) or not CONFIG_PATH.fullmatch(config):
                raise ValueError("Invalid saved image config path")
            config_bytes=member_bytes(incoming,members,config,identity.MAX_MANIFEST)
            evidence=review(config_bytes)
            if not isinstance(layers,list) or len(layers)!=len(evidence["diff_ids"]) or any(
                not isinstance(x,str) or not LAYER_PATH.fullmatch(x) or x not in members for x in layers):
                raise ValueError("Saved image layer mapping mismatch")
            # Reconstruct rather than pass unreviewed tags or extra blobs to Docker.
            names=["layers/"+str(i)+".tar" for i in range(len(layers))]
            config_name=evidence["image_id"].split(":")[1]+".json"
            total=0
            with tarfile.open(fileobj=output,mode="w",format=tarfile.USTAR_FORMAT) as clean:
                add_bytes(clean,config_name,config_bytes)
                for name,original,expected in zip(names,layers,evidence["diff_ids"]):
                    with tempfile.TemporaryFile(dir=temporary_dir) as layer:
                        size=checked_layer(incoming,members[original],expected,min(MAX_LAYER,limit-total),layer)
                        total+=size
                        add(clean,name,layer,size)
                add_bytes(clean,"manifest.json",json.dumps([{"Config":config_name,"RepoTags":None,"Layers":names}],separators=(",",":")).encode())
            return evidence
    except (tarfile.TarError,EOFError,OSError,UnicodeError,RecursionError) as exc:
        raise ValueError("Invalid saved image archive") from exc


def normalize(source,output,*,pinned_digest,platform,root_bytes,manifest_bytes,config_bytes):
    """Verify before copying; on failure the output is NOT an admissible archive."""
    evidence=identity.verify(pinned_digest,platform,root_bytes,manifest_bytes,config_bytes)
    def review(actual):
        if actual!=config_bytes:raise ValueError("Saved image config differs from reviewed registry config")
        return evidence
    return _normalize(source,output,review,MAX_ARCHIVE)


def normalize_updater(source,output,*,image_id,platform,version,protocol,temporary_dir=None):
    """Rebuild an approved updater Docker save without importing any tags.

    image_id is the publisher-approved config digest, not a mutable local tag.
    The caller must separately authenticate and verify the published archive.
    This function does not load, select or run any image.
    """
    if platform not in identity.PLATFORMS or type(protocol) is not int or protocol!=1:
        raise ValueError("Unsupported updater platform or protocol")
    def review(config_bytes):
        config=identity.checked_json(config_bytes,image_id)
        if (config.get("os"),config.get("architecture"))!=tuple(platform.split("/")):
            raise ValueError("Updater config platform mismatch")
        settings=config.get("config")
        labels=settings.get("Labels") if isinstance(settings,dict) else None
        if (not isinstance(labels,dict) or labels.get("org.aftergrid.component")!="updater"
            or labels.get("org.aftergrid.updater.version")!=version
            or labels.get("org.aftergrid.updater.protocol")!=str(protocol)):
            raise ValueError("Updater config labels differ from approval")
        rootfs=config.get("rootfs")
        diffs=rootfs.get("diff_ids") if isinstance(rootfs,dict) and rootfs.get("type")=="layers" else None
        if not isinstance(diffs,list) or not 1<=len(diffs)<=128 or any(
            not isinstance(x,str) or not identity.SHA.fullmatch(x) for x in diffs):
            raise ValueError("Invalid updater layer identities")
        return {"image_id":image_id,"platform":platform,"diff_ids":diffs}
    return _normalize(source,output,review,1024**3,temporary_dir)
