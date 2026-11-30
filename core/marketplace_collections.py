"""Read-only collection catalog cache using the existing fixed GitHub origin.

Fetch all referenced indexes from the same immutable source commit; keep the
prior cache if any retrieval or validation fails. No new network service.
"""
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
    with db() as con:
        prior=(cached(con),m.cached(con),mc.cached(con))
    commit=m.resolve_commit()
    _,collections=retrieve(prior[0],commit)
    themes=prior[1]["index"] if prior[1] and prior[1]["commit"]==commit else m.validate(m.parse(m.fetch(m.RAW_BASE+commit+"/catalog/index.json",m.MAX_BYTES)))
    _,content=mc.retrieve(prior[2],commit)
    # M1 theme source digests hash original formatted manifest bytes, unlike
    # canonical content manifests. Verify referenced themes against immutable
    # source commits before accepting a new coherent cached collection view.
    # Only fixed IDs/versions validated by the existing index can form paths.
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
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        store(con,commit,collections)
        m.store(con,commit,themes)
        mc.store(con,commit,content)
    return commit,collections,themes,content
