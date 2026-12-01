"""Portable data-only resources. No extraction paths, Docker, network or state DB."""
import hashlib
import os
from pathlib import Path
import stat
import zipfile
from contextlib import contextmanager

try:
    from . import marketplace as m, content_index as c, ui_themes as t
except ImportError:
    import marketplace as m, content_index as c, ui_themes as t

MAX_ITEMS=16
INDEX_LIMIT=128*1024
MAX_ZIM=512*1024**3
MAX_TOTAL=1024**4
BLOCK=1024*1024
OMISSIONS=["applications and Docker images","maps and routing","private application data and backups"]

def entry_path(item):
    return ("themes/"+item["sha256"]+".json" if item["type"]=="theme" else "content/"+item["sha256"]+".zim")

def validate_index(value,core_version):
    m.fields(value,"format items omissions")
    m.integer(value["format"],1,1)
    if value["omissions"]!=OMISSIONS:raise ValueError("Unsupported portable package scope")
    items=value["items"]
    if not isinstance(items,list) or not 1<=len(items)<=MAX_ITEMS:raise ValueError("Select one to sixteen resources")
    total=0;paths=set();ids=set();names=set()
    version=m.version(core_version.removesuffix("-dev"))
    for item in items:
        m.fields(item,"type id version size_bytes sha256 manifest")
        kind=item["type"]
        if kind not in ("theme","content"):raise ValueError("Only portable data resources supported")
        m.match(item["sha256"],m.SHA)
        m.integer(item["size_bytes"],1,t.MAX_BYTES if kind=="theme" else MAX_ZIM)
        if kind=="theme":
            m.match(item["id"],r"(?:local|community)\.[a-z0-9]+(?:[.-][a-z0-9]+)*",64)
            m.match(item["version"],r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}",20)
            if item["manifest"] is not None:raise ValueError("Local theme must not claim catalog provenance")
        else:
            manifest=c.validate_manifest(item["manifest"])
            if manifest["license"].strip().lower()=="private":raise ValueError("Private content cannot be transferred")
            a=manifest["acquisition"]
            compat=manifest["compatibility"]
            if a["kind"]!="kiwix-zim" or not m.version(compat["core_min"])<=version<m.version(compat["core_max_exclusive"]):
                raise ValueError("Unsupported or incompatible content archive")
            if (item["id"],item["version"],item["size_bytes"],item["sha256"])!=(manifest["id"],manifest["version"],a["size_bytes"],a["sha256"]):
                raise ValueError("Archive identity differs from manifest")
            name=a["key"].rsplit("/",1)[-1]
            if name in names:raise ValueError("Conflicting archive destination")
            names.add(name)
        path=entry_path(item)
        ident=(kind,item["id"])
        if path in paths or ident in ids:raise ValueError("Duplicate portable resource")
        paths.add(path);ids.add(ident);total+=item["size_bytes"]
    if total>MAX_TOTAL or len(m.canonical(value))>INDEX_LIMIT:raise ValueError("Portable package too large")
    return value

def theme_item(package):
    t.validate(package)
    if package["license"].strip().lower()=="private":raise ValueError("Private theme cannot be exported")
    raw=m.canonical(package)
    if len(raw)>t.MAX_BYTES:raise ValueError("Theme exceeds portable size limit")
    return {"type":"theme","id":package["theme"]["id"],"version":package["version"],
            "size_bytes":len(raw),"sha256":m.digest(raw),"manifest":None},raw

def content_item(manifest):
    c.validate_manifest(manifest)
    if manifest["license"].strip().lower()=="private":raise ValueError("Private content cannot be transferred")
    a=manifest["acquisition"]
    if a["kind"]!="kiwix-zim":raise ValueError("Only exact Kiwix archives supported")
    return {"type":"content","id":manifest["id"],"version":manifest["version"],
            "size_bytes":a["size_bytes"],"sha256":a["sha256"],"manifest":manifest}

@contextmanager
def regular_file(path):
    path=Path(path)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):raise ValueError("Expected regular package file")
        with os.fdopen(fd,"rb",closefd=False) as stream:yield stream
    finally:os.close(fd)

def transfer(source,item,destination=None):
    h=hashlib.sha256();count=0
    while True:
        block=source.read(BLOCK)
        if not block:break
        count+=len(block)
        if count>item["size_bytes"]:raise ValueError("Resource exceeds declared size")
        h.update(block)
        if destination is not None:destination.write(block)
    if count!=item["size_bytes"] or h.hexdigest()!=item["sha256"]:
        raise ValueError("Portable resource checksum or size mismatch")

def write_archive(output,resources,core_version,*,redistribution_confirmed=False):
    """Write into a caller-owned exclusive staging file; never change sources."""
    if redistribution_confirmed is not True:raise ValueError("Confirm redistribution rights first")
    if not isinstance(resources,list) or not 1<=len(resources)<=MAX_ITEMS:raise ValueError("Invalid resource selection")
    index=validate_index({"format":1,"items":[item for item,_ in resources],"omissions":OMISSIONS},core_version)
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as archive:
        archive.writestr("manifest.json",m.canonical(index))
        for item,source in resources:
            path=entry_path(item)
            if item["type"]=="theme":
                if not isinstance(source,bytes):raise ValueError("Expected validated theme bytes")
                package=t.parse(source)
                expected,raw=theme_item(package)
                if expected!=item or raw!=source:raise ValueError("Theme bytes differ from declared package")
                archive.writestr(path,raw)
            else:
                with regular_file(source) as stream:
                    if os.fstat(stream.fileno()).st_size!=item["size_bytes"]:raise ValueError("Archive size changed")
                    with archive.open(path,"w",force_zip64=True) as dest:transfer(stream,item,dest)
    return index

class VerifiedArchive:
    """Use the same open file descriptor for review and local byte copying.

    Never use ZipFile.extract/extractall. Callers choose fixed local destinations.
    """
    def __init__(self,archive,index):
        self.archive=archive;self.index=index
        self.fingerprint=m.digest(m.canonical(index))
    def copy_content(self,item,destination):
        if item not in self.index["items"] or item["type"]!="content":raise ValueError("Unknown content member")
        with self.archive.open(entry_path(item)) as source:transfer(source,item,destination)
    def theme(self,item):
        if item not in self.index["items"] or item["type"]!="theme":raise ValueError("Unknown theme member")
        raw=self.archive.read(entry_path(item))
        package=t.parse(raw)
        expected,canonical=theme_item(package)
        if expected!=item or raw!=canonical:raise ValueError("Theme identity mismatch")
        return package

@contextmanager
def verified_archive(path,core_version):
    with regular_file(path) as stream:
        # Bound the central directory before zipfile constructs entry objects.
        size=os.fstat(stream.fileno()).st_size
        if not 22<=size<=MAX_TOTAL+INDEX_LIMIT+65536:raise ValueError("Portable file size out of bounds")
        # No arbitrary ZIP comment, multi-disk or huge central directory.
        # stdlib's EOCD reader handles normal and ZIP64 archives.
        end=zipfile._EndRecData(stream)
        if not end or end[zipfile._ECD_COMMENT_SIZE] or end[zipfile._ECD_DISK_NUMBER] or end[zipfile._ECD_DISK_START] or not 2<=end[zipfile._ECD_ENTRIES_TOTAL]<=MAX_ITEMS+1 or end[zipfile._ECD_ENTRIES_THIS_DISK]!=end[zipfile._ECD_ENTRIES_TOTAL] or not 0<end[zipfile._ECD_SIZE]<=16384:
            raise ValueError("Invalid portable ZIP directory")
        try:
            with zipfile.ZipFile(stream,"r") as archive:
                infos=archive.infolist()
                names={i.filename:i for i in infos}
                if len(infos)!=len(names) or len(infos)!=end[zipfile._ECD_ENTRIES_TOTAL] or "manifest.json" not in names:
                    raise ValueError("Duplicate or missing portable members")
                for info in infos:
                    mode=(info.external_attr>>16)&0xffff
                    if info.is_dir() or (stat.S_IFMT(mode) not in (0,stat.S_IFREG)) or info.compress_type!=zipfile.ZIP_STORED or info.compress_size!=info.file_size or info.flag_bits&1 or info.orig_filename!=info.filename:
                        raise ValueError("Unsafe portable archive member")
                manifest=names["manifest.json"]
                if not 0<manifest.file_size<=INDEX_LIMIT:raise ValueError("Portable index exceeds limit")
                raw=archive.read(manifest)
                index=validate_index(m.parse(raw,INDEX_LIMIT),core_version)
                if raw!=m.canonical(index):raise ValueError("Portable index must be canonical")
                expected={"manifest.json",*(entry_path(x) for x in index["items"])}
                if set(names)!=expected:raise ValueError("Unexpected portable members")
                pack=VerifiedArchive(archive,index)
                for item in index["items"]:
                    if names[entry_path(item)].file_size!=item["size_bytes"]:raise ValueError("Resource size mismatch")
                    if item["type"]=="theme":pack.theme(item)
                    else:
                        with archive.open(entry_path(item)) as source:transfer(source,item)
                yield pack
        except (zipfile.BadZipFile,NotImplementedError,RuntimeError,EOFError) as exc:
            raise ValueError("Invalid or corrupt portable archive") from exc
