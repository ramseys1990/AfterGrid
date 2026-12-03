"""Read-only collection catalog cache using the existing fixed GitHub origin.

Fetch all referenced indexes from the same immutable source commit; keep the
prior cache if any retrieval or validation fails. No new network service.
"""
import logging
import sqlite3
from urllib.error import HTTPError, URLError

try:
    from . import marketplace as m, marketplace_content as mc, collection_index as col
except ImportError:
    import marketplace as m, marketplace_content as mc, collection_index as col

def cached(con):
    row=con.execute("SELECT commit_sha,refreshed_at,index_json FROM marketplace_collection_cache WHERE id=1").fetchone()
    if row is None:return None
    commit,refreshed,raw=row
    m.match(commit,m.COMMIT)
    m.stamp(refreshed)
    return {"commit":commit,"refreshed_at":refreshed,"index":col.validate(m.parse(raw.encode("utf-8"),col.MAX_BYTES))}

def retrieve(previous=None,commit=None):
    commit=commit or m.resolve_commit()
    m.match(commit,m.COMMIT)
    if previous and previous["commit"]==commit:return commit,col.validate(previous["index"])
    try:return commit,col.validate(m.parse(m.fetch(m.RAW_BASE+commit+"/collection-catalog/index.json",col.MAX_BYTES)))
    except m.TransportError as exc:raise ValueError("Collection index response incomplete") from exc

def store(con,commit,index):
    m.match(commit,m.COMMIT)
    previous=cached(con)
    col.transition(previous["index"] if previous else None,index)
    refreshed=m.utc_text(m.datetime.now(m.timezone.utc))
    con.execute("INSERT INTO marketplace_collection_cache VALUES(1,?,?,?) ON CONFLICT(id) DO UPDATE SET commit_sha=excluded.commit_sha,refreshed_at=excluded.refreshed_at,index_json=excluded.index_json",
                (commit,refreshed,m.canonical(index).decode("ascii")))
    return cached(con)

def refresh(db,commit=None):
    with db() as con:previous=cached(con)
    commit,index=retrieve(previous,commit)
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        return store(con,commit,index)

def select(index,ident,release,checksum):
    col.validate(index)
    m.match(ident,m.IDENT,64)
    m.version(release)
    m.match(checksum,m.SHA)
    for entry in index["catalog"]["packages"]:
        if m.key(entry["manifest"])==(ident,release):
            if entry["manifest_sha256"]!=checksum:break
            return entry["manifest"]
    raise m.SelectionChanged("Collection changed or withdrawn; refresh and review it")

def review(con,ident,release,checksum,core_version,optional):
    collections,themes,content=cached(con),m.cached(con),mc.cached(con)
    if not collections or not themes or not content:
        raise m.SelectionChanged("Refresh the collection and resource catalogs first")
    manifest=select(collections["index"],ident,release,checksum)
    plan=col.resolve(manifest,themes["index"],content["index"],core_version,optional)
    # Bind plan to the exact selected refs and each independently validated
    # cached source identity. Different commits may share exact immutable
    # references; online confirmation will verify all at one current commit.
    plan["fingerprint"]=m.digest(m.canonical({"collection":checksum,"items":plan["items"],
        "commits":[collections["commit"],themes["commit"],content["commit"]]}))
    return plan

def fresh_indexes(db):
    stage="cached indexes"
    try:
        with db() as con:
            prior=(cached(con),m.cached(con),mc.cached(con))
        stage="branch reference"
        commit=m.resolve_commit()
        stage="collection index"
        _,collections=retrieve(prior[0],commit)
        stage="theme index"
        themes=prior[1]["index"] if prior[1] and prior[1]["commit"]==commit else m.validate(m.parse(m.fetch(m.RAW_BASE+commit+"/catalog/index.json",m.MAX_BYTES)))
        stage="content index"
        _,content=mc.retrieve(prior[2],commit)
        # M1 theme source digests hash original formatted manifest bytes, unlike
        # canonical content manifests. Verify referenced themes against immutable
        # source commits before accepting a new coherent cached collection view.
        # Only fixed IDs/versions validated by the existing index can form paths.
        stage="theme manifest"
        theme_refs={(x["id"],x["version"],x["manifest_sha256"])
            for e in collections["catalog"]["packages"] for x in e["manifest"]["items"] if x["type"]=="theme"}
        unchanged=all(p and p["commit"]==commit for p in prior)
        for entry in ([] if unchanged else themes["catalog"]["packages"]):
            manifest=entry["manifest"]
            identity=(*m.key(manifest),entry["manifest_sha256"])
            if identity not in theme_refs:continue
            source=m.fetch(m.RAW_BASE+entry["source_commit"]+"/themes/"+manifest["id"]+"/"+manifest["version"]+"/manifest.json",16384)
            if m.digest(source)!=entry["manifest_sha256"] or m.parse(source,16384)!=manifest:
                m.fail("Theme source manifest differs from reviewed listing")
        # All cache transitions are checked in one existing SQLite transaction.
        stage="cache transaction"
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            store(con,commit,collections)
            m.store(con,commit,themes)
            mc.store(con,commit,content)
        return commit,collections,themes,content
    except (ValueError,OSError,sqlite3.Error,m.TransportError) as exc:
        # Log only fixed stages and bounded failure categories. Never log
        # exception messages, request URLs, response bodies or local paths.
        cause=exc
        if isinstance(exc.__cause__, (OSError,m.TransportError)):
            cause=exc.__cause__
        if isinstance(cause,HTTPError):
            kind="http"
            status=cause.code if type(cause.code) is int and 100<=cause.code<=599 else 0
        else:
            status=0
            if isinstance(cause,TimeoutError):kind="timeout"
            elif isinstance(cause,URLError) and isinstance(cause.reason,TimeoutError):kind="timeout"
            elif isinstance(cause,sqlite3.Error):kind="sqlite"
            elif isinstance(cause,m.TransportError):kind="transport"
            elif isinstance(cause,OSError):kind="io"
            else:kind="validation"
        logging.getLogger("aftergrid.marketplace").warning(
            "Collection refresh failure: stage=%s kind=%s http_status=%d",stage,kind,status)
        raise


def selected_entries(plan,themes,content):
    indexes={"theme":themes,"content":content}
    entries=[]
    for item in plan["items"]:
        entry=next((e for e in indexes[item["type"]]["catalog"]["packages"]
                    if m.key(e["manifest"])==m.key(item) and e["manifest_sha256"]==item["manifest_sha256"]),None)
        if entry is None:raise m.SelectionChanged("Selected resource no longer listed")
        entries.append(entry)
    return entries

def theme_state(con,entry):
    try:from . import ui_themes
    except ImportError:import ui_themes
    manifest=entry["manifest"]
    ident=manifest["id"]
    row=con.execute("SELECT package FROM ui_themes WHERE id=?",(ident,)).fetchone()
    receipt=con.execute("SELECT version,artifact_sha256,package_sha256 FROM marketplace_theme_receipts WHERE id=?",(ident,)).fetchone()
    if row is None:
        return "not installed"
    package=ui_themes.parse(row[0].encode("utf-8"))
    if (receipt and tuple(receipt)==(manifest["version"],manifest["artifact"]["sha256"],m.digest(m.canonical(package)))
        and package["version"]==manifest["version"] and package["theme"]["id"]==ident):
        return "installed"
    return "local or different version"

def operational_review(con,plan,entries,downloads,modules,jobs):
    """Read native state without changing anything; unsupported work stays blocked."""
    plan={**plan,"items":[dict(x) for x in plan["items"]]}
    if any(e["manifest"]["type"]=="content" and e["manifest"]["acquisition"]["kind"]!="kiwix-zim" for e in entries):
        return {**plan,"action":None,"reason":"Use native regional estimates for this collection"}
    archives=[];themes=[]
    for item,entry in zip(plan["items"],entries):
        manifest=entry["manifest"]
        if manifest["type"]=="theme":
            state=theme_state(con,entry)
            item["state"]=state
            themes.append(state)
        else:
            a=manifest["acquisition"]
            archives.append((a["key"],a["size_bytes"],a["sha256"]))
    if "local or different version" in themes:
        return {**plan,"action":None,"reason":"A local or different theme version exists; manage it separately"}
    if any(x not in ("kiwix",) for x in plan["modules"]):
        return {**plan,"action":None,"reason":"Unsupported collection prerequisite"}
    status="running"
    if archives:
        rows=[r for r in modules if isinstance(r,dict) and r.get("id")=="kiwix"]
        if len(rows)!=1 or rows[0].get("dependencies")!=[]:
            return {**plan,"action":None,"reason":"Kiwix prerequisite unavailable or unsupported"}
        status=rows[0].get("status")
        if any(isinstance(j,dict) and j.get("module")=="kiwix" and j.get("state") in ("queued","running") for j in jobs):
            status="job in progress"
        try:batch=downloads.reviewed_batch(archives)
        except (ValueError,OSError):
            # Do not queue a prerequisite if archive admission is blocked.
            return {**plan,"action":None,"reason":"Inspect local Library storage and archive identities","prerequisite":status}
        bykey={x["key"]:x for x in batch["items"]}
        for item,entry in zip(plan["items"],entries):
            if entry["manifest"]["type"]=="content":
                item["state"]=bykey[entry["manifest"]["acquisition"]["key"]]["state"]
        plan["storage"]={k:batch[k] for k in ("new_transfer_bytes","active_reserved_bytes","free_bytes","required_free_bytes","fits")}
        if not batch["fits"]:
            return {**plan,"action":None,"reason":"Insufficient or unknown combined storage or queue capacity","prerequisite":status}
    new_themes=sum(x=="not installed" for x in themes)
    if new_themes:
        try:from . import ui_themes
        except ImportError:import ui_themes
        if con.execute("SELECT COUNT(*) FROM ui_themes").fetchone()[0]+new_themes>ui_themes.MAX_CUSTOM:
            return {**plan,"action":None,"reason":"Local theme limit reached"}
    if status=="not installed":action="install prerequisite"
    elif status=="stopped":action="start prerequisite"
    elif status=="running":action="install resources"
    else:action=None
    plan.update(action=action,prerequisite=status,
                reason="" if action else "Wait for Kiwix or inspect Applications")
    # Review token binds the authorized action and selected local state, but not
    # fluctuating free bytes. Space and native state are checked again on submit.
    plan["fingerprint"]=m.digest(m.canonical({"catalog":plan["fingerprint"],"action":action,
        "prerequisite":status,"items":plan["items"]}))
    return plan
