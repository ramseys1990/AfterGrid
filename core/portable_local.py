"""Bridge verified portable data to existing local theme and Kiwix storage.

No catalog import, download job, Docker operation or network fallback.
Caller serializes admin mutation and uses existing content backup admission.
"""
import json
import os
from pathlib import Path
import shutil
import tempfile
from contextlib import contextmanager

try:
    from . import portable_packages as p, marketplace as m, marketplace_content as mc, ui_themes as t, downloads as d
except ImportError:
    import portable_packages as p, marketplace as m, marketplace_content as mc, ui_themes as t, downloads as d

@contextmanager
def library_lock(manager):
    if not manager.admission.acquire(blocking=False):raise ValueError("Library operation active")
    try:
        if not manager.operation.acquire(blocking=False):raise ValueError("Finish active downloads first")
        try:
            with manager.db() as con:
                if con.execute("SELECT 1 FROM downloads WHERE state IN ('queued','downloading','verifying','indexing')").fetchone():
                    raise ValueError("Finish active downloads first")
            yield
        finally:manager.operation.release()
    finally:manager.admission.release()

def available(con,manager):
    """Only installed theme objects and exact catalog ZIMs present in Library."""
    result=[]
    for package in t.packages(con):
        if package["license"].strip().lower()=="private":continue
        item,_=p.theme_item(package)
        result.append({"type":"theme","id":item["id"],"version":item["version"],"name":package["theme"]["name"],"size_bytes":item["size_bytes"]})
    cached=mc.cached(con)
    if cached and manager.content.is_dir() and not manager.content.is_symlink():
        for entry in cached["index"]["catalog"]["packages"]:
            manifest=entry["manifest"]
            a=manifest["acquisition"]
            if a["kind"]!="kiwix-zim" or manifest["license"].strip().lower()=="private":continue
            name=d.safe_name(Path(a["key"]).name);path=manager.content/name
            if path.is_symlink() or not path.is_file() or path.stat().st_size!=a["size_bytes"] or not d.matching_books(manager.content,name):continue
            result.append({"type":"content","id":manifest["id"],"version":manifest["version"],"name":manifest["name"],"size_bytes":a["size_bytes"]})
    return result

def sources(con,manager,choices):
    if not isinstance(choices,list) or not 1<=len(choices)<=p.MAX_ITEMS:raise ValueError("Select one to sixteen resources")
    allowed={(x["type"],x["id"],x["version"]) for x in available(con,manager)}
    themes={(x["theme"]["id"],x["version"]):x for x in t.packages(con)}
    cache=mc.cached(con)
    content={(e["manifest"]["id"],e["manifest"]["version"]):e["manifest"] for e in cache["index"]["catalog"]["packages"]} if cache else {}
    result=[];seen=set()
    for choice in choices:
        m.fields(choice,"type id version")
        if any(not isinstance(v,str) for v in choice.values()):raise ValueError("Invalid selection")
        key=(choice["type"],choice["id"],choice["version"])
        if key not in allowed or key in seen:raise ValueError("Resource is unavailable or selected twice")
        seen.add(key)
        if key[0]=="theme":result.append(p.theme_item(themes[key[1:]]))
        else:
            manifest=content[key[1:]]
            item=p.content_item(manifest)
            result.append((item,manager.content/d.safe_name(Path(manifest["acquisition"]["key"]).name)))
    return result

def export(con,manager,choices,out,core_version,confirmed):
    with library_lock(manager):
        return p.write_archive(out,sources(con,manager,choices),core_version,redistribution_confirmed=confirmed)

def local_content_state(manager,item):
    a=item["manifest"]["acquisition"]
    name=d.safe_name(Path(a["key"]).name)
    root=manager.content
    if root.is_symlink() or not root.is_dir() or (root/".removed").is_symlink():
        raise ValueError("Local Library storage unavailable")
    target=root/name;partial=root/(name+".part");removed=root/".removed"/name
    if any(x.is_symlink() for x in (target,partial,removed)) or partial.exists() or removed.exists():
        raise ValueError("Existing partial, removed archive or unsafe path; inspect Library")
    with manager.db() as con:
        rows=con.execute("SELECT key,state,size,digest FROM downloads WHERE name=? OR key=?",(name,a["key"])).fetchall()
        for row in rows:
            if tuple(row)!=(a["key"],"complete",item["size_bytes"],item["sha256"]):
                raise ValueError("Existing native download identity conflicts")
        if rows and not target.is_file():raise ValueError("Recorded archive missing; inspect Library")
    if not target.exists():return "new",target
    if not target.is_file():raise ValueError("Archive destination is not a regular file")
    with p.regular_file(target) as stream:p.transfer(stream,item)
    return ("present" if d.matching_books(root,name) else "index existing"),target

def inspect(con,manager,pack,*,reader_ready):
    rows=[];new_bytes=0;new_themes=0;need_reader=False
    for item in pack.index["items"]:
        if item["type"]=="theme":
            package=pack.theme(item)
            row=con.execute("SELECT package FROM ui_themes WHERE id=?",(item["id"],)).fetchone()
            if row:
                if t.parse(row[0].encode("utf-8"))!=package:raise ValueError("A different local theme already uses this ID")
                state="present"
            else:new_themes+=1;state="new"
            name=package["theme"]["name"]
        else:
            need_reader=True
            state,_=local_content_state(manager,item)
            if state=="new":new_bytes+=item["size_bytes"]
            name=item["manifest"]["name"]
        rows.append({"type":item["type"],"id":item["id"],"version":item["version"],"name":name,"state":state})
    if con.execute("SELECT COUNT(*) FROM ui_themes").fetchone()[0]+new_themes>t.MAX_CUSTOM:raise ValueError("Local theme limit reached")
    free=shutil.disk_usage(manager.content).free if need_reader else None
    required=new_bytes+d.RESERVE if new_bytes else 0
    return {"fingerprint":pack.fingerprint,"items":rows,"new_bytes":new_bytes,"required_free_bytes":required,
            "free_bytes":free,"reader_required":need_reader,"reader_ready":reader_ready if need_reader else True,
            "fits":free is None or free>=required,"omissions":pack.index["omissions"]}

def review(con,manager,pack,*,reader_ready):
    with library_lock(manager):return inspect(con,manager,pack,reader_ready=reader_ready)

def import_local(con,manager,pack,*,reader_ready,fingerprint,confirmed):
    if confirmed is not True or fingerprint!=pack.fingerprint:raise ValueError("Confirm the exact reviewed package")
    with library_lock(manager):
        plan=inspect(con,manager,pack,reader_ready=reader_ready)
        if not plan["reader_ready"]:raise ValueError("Install and start the compatible native Kiwix reader first")
        if not plan["fits"]:raise ValueError("Insufficient Library storage")
        results=[]
        # Import archives before themes. Each successful native index stays
        # available if a later item fails; a subsequent review reports reuse.
        for item,row in zip(pack.index["items"],plan["items"]):
            if item["type"]!="content":continue
            state,target=local_content_state(manager,item)
            if state=="new":
                fd,tmp=tempfile.mkstemp(prefix=".portable-",suffix=".pending",dir=manager.content)
                temp=Path(tmp)
                linked=False
                try:
                    with os.fdopen(fd,"wb") as out:
                        pack.copy_content(item,out);out.flush();os.fsync(out.fileno())
                    temp.chmod(0o644)
                    os.link(temp,target);linked=True
                    d.index_archive(manager.content,target.name)
                except Exception:
                    if linked and not d.matching_books(manager.content,target.name):target.unlink(missing_ok=True)
                    raise
                finally:temp.unlink(missing_ok=True)
            elif state=="index existing":d.index_archive(manager.content,target.name)
            results.append({**row,"state":"present"})
        for item,row in zip(pack.index["items"],plan["items"]):
            if item["type"]!="theme":continue
            if row["state"]=="new":
                package=pack.theme(item)
                con.execute("INSERT INTO ui_themes VALUES (?,?)",(item["id"],json.dumps(package,ensure_ascii=False)))
            results.append({**row,"state":"present"})
        # No native download or Marketplace theme receipt is forged. The
        # imported objects are local data, not trusted online catalog entries.
        return {"items":results,"fingerprint":pack.fingerprint}

def check_zim_import(manager, name, expected):
    """Validate a trusted local archive destination without making a catalog receipt."""
    name=d.safe_name(name)
    if type(expected) is not int or not 0<expected<=d.LIMIT:
        raise ValueError("Invalid ZIM size")
    root=manager.content
    if root.is_symlink() or not root.is_dir() or (root/".removed").is_symlink():
        raise ValueError("Library storage unavailable")
    target=root/name
    for path in (target,root/(name+".part"),root/".removed"/name):
        if path.exists() or path.is_symlink():
            raise ValueError("An archive with this name already exists; inspect Library")
    with manager.db() as con:
        if con.execute("SELECT 1 FROM downloads WHERE name=?",(name,)).fetchone():
            raise ValueError("An existing download uses this filename; inspect Library")
    if d.matching_books(root,name):
        raise ValueError("An existing Library entry uses this filename")
    if shutil.disk_usage(root).free<expected+d.RESERVE:
        raise ValueError("Not enough Library storage")
    return target

def import_zim(manager, source, name, expected):
    """Publish a completed private upload using the same native index as downloads.

    Caller holds content backup admission. Only the final copy and index are
    serialized against Library operations; the private browser upload is not.
    """
    with library_lock(manager):
        target=check_zim_import(manager,name,expected)
        source.seek(0,os.SEEK_END)
        if source.tell()!=expected:
            raise ValueError("Transfer incomplete")
        source.seek(0)
        if source.read(4)!=b"ZIM\x04":
            raise ValueError("Not a ZIM archive")
        source.seek(0)
        fd,tmp=tempfile.mkstemp(prefix=".local-zim-",suffix=".pending",dir=manager.content)
        temp=Path(tmp)
        linked=False
        try:
            with os.fdopen(fd,"wb") as out:
                shutil.copyfileobj(source,out,1024*1024)
                out.flush();os.fsync(out.fileno())
            if temp.stat().st_size!=expected:
                raise ValueError("Transfer incomplete")
            temp.chmod(0o644)
            os.link(temp,target);linked=True
            d.index_archive(manager.content,target.name)
        except Exception:
            if linked and not d.matching_books(manager.content,target.name):
                target.unlink(missing_ok=True)
            raise
        finally:
            temp.unlink(missing_ok=True)
        return {"name":target.name,"size_bytes":expected}
