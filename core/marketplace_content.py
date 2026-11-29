"""Fixed-origin content metadata cache; no package transfers or execution."""
try:
    from . import marketplace as m, content_index as c
except ImportError:
    import marketplace as m, content_index as c

def cached(con):
    row=con.execute("SELECT commit_sha,refreshed_at,index_json FROM marketplace_content_cache WHERE id=1").fetchone()
    if row is None:return None
    commit,refreshed,raw=row
    m.match(commit,m.COMMIT)
    m.stamp(refreshed)
    return {"commit":commit,"refreshed_at":refreshed,"index":c.validate(m.parse(raw.encode("utf-8")))}

def retrieve(previous=None,commit=None):
    try:
        commit=commit or m.resolve_commit()
        m.match(commit,m.COMMIT)
        if previous and previous["commit"]==commit:
            return commit,c.validate(previous["index"])
        return commit,c.validate(m.parse(m.fetch(m.RAW_BASE+commit+"/content-catalog/index.json",c.MAX_BYTES)))
    except m.TransportError as exc:
        raise ValueError("Content index response incomplete") from exc

def store(con,commit,index):
    m.match(commit,m.COMMIT)
    previous=cached(con)
    c.transition(previous["index"] if previous else None,index)
    refreshed=m.utc_text(m.datetime.now(m.timezone.utc))
    con.execute("INSERT INTO marketplace_content_cache VALUES(1,?,?,?) ON CONFLICT(id) DO UPDATE SET commit_sha=excluded.commit_sha,refreshed_at=excluded.refreshed_at,index_json=excluded.index_json",
                (commit,refreshed,c.canonical(index).decode("ascii")))
    return cached(con)

def refresh(db,commit=None):
    with db() as con:previous=cached(con)
    commit,index=retrieve(previous,commit)
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        return store(con,commit,index)

def select(index,ident,release,sha256,core_version):
    c.validate(index)
    c.match(ident,c.IDENT,64)
    c.version(release)
    c.match(sha256,c.SHA)
    for entry in index["catalog"]["packages"]:
        manifest=entry["manifest"]
        if c.key(manifest)!=(ident,release):continue
        if entry["manifest_sha256"]!=sha256:
            raise m.SelectionChanged("Content listing changed; refresh and review it")
        compat=manifest["compatibility"]
        if not c.version(compat["core_min"])<=c.version(core_version.removesuffix("-dev"))<c.version(compat["core_max_exclusive"]):
            raise m.SelectionChanged("Content package is incompatible with this core")
        return entry
    raise m.SelectionChanged("Content version is no longer listed; refresh the catalog")
