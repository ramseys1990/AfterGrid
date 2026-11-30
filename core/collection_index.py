"""M4 data-only exact collection contract and deterministic resolution.

No I/O, downloads, execution or caller-supplied native definitions.
"""
try:
    from . import marketplace as m, content_index as c
except ImportError:
    import marketplace as m
    import content_index as c

MAX_BYTES=1024*1024
MAX_ITEMS=16

def validate_manifest(value):
    m.fields(value,"schema_version id type version name description publisher license compatibility items")
    m.integer(value["schema_version"],1,1)
    if value["type"]!="collection":m.fail("Expected collection")
    m.key(value)
    for name,limit in (("name",48),("description",160),("publisher",100),("license",100)):
        m.text(value[name],limit)
    compat=value["compatibility"]
    m.fields(compat,"core_min core_max_exclusive")
    if m.version(compat["core_min"])>=m.version(compat["core_max_exclusive"]):m.fail("Invalid collection compatibility")
    items=value["items"]
    if not isinstance(items,list) or not 1<=len(items)<=MAX_ITEMS:m.fail("Invalid collection size")
    seen=set()
    required=False
    for item in items:
        m.fields(item,"type id version manifest_sha256 required")
        if item["type"] not in ("theme","content") or type(item["required"]) is not bool:
            m.fail("Unsupported collection member")
        m.key(item)
        m.match(item["manifest_sha256"],m.SHA)
        if item["id"] in seen or item["id"]==value["id"]:
            m.fail("Duplicate or conflicting collection member")
        seen.add(item["id"])
        required=required or item["required"]
    if not required:m.fail("Collection requires at least one required item")
    if len(m.canonical(value))>16384:m.fail("Collection manifest too large")
    return value

def validate(index):
    m.fields(index,"catalog advisory")
    catalog,advisory=index["catalog"],index["advisory"]
    m.fields(catalog,"schema_version revision generated_at packages history")
    m.integer(catalog["schema_version"],1,1)
    m.integer(catalog["revision"],1,2147483647)
    m.stamp(catalog["generated_at"])
    for name,limit in (("packages",256),("history",4096)):
        if not isinstance(catalog[name],list) or len(catalog[name])>limit:m.fail()
    history={}
    for row in catalog["history"]:
        m.fields(row,"id version manifest_sha256")
        key=m.key(row)
        m.match(row["manifest_sha256"],m.SHA)
        if key in history:m.fail("Duplicate collection history")
        history[key]=row["manifest_sha256"]
    listed=set()
    for entry in catalog["packages"]:
        m.fields(entry,"manifest source_commit manifest_sha256")
        m.match(entry["source_commit"],m.COMMIT)
        manifest=validate_manifest(entry["manifest"])
        key=m.key(manifest)
        checksum=m.digest(m.canonical(manifest))
        if key in listed or history.get(key)!=checksum or entry["manifest_sha256"]!=checksum:
            m.fail("Collection manifest identity mismatch")
        listed.add(key)
    m.fields(advisory,"schema_version revision catalog_sha256 revoked")
    m.integer(advisory["schema_version"],1,1)
    m.integer(advisory["revision"],catalog["revision"],catalog["revision"])
    if advisory["catalog_sha256"]!=m.digest(m.canonical(catalog)):m.fail("Collection catalog digest mismatch")
    if not isinstance(advisory["revoked"],list) or len(advisory["revoked"])>4096:m.fail()
    revoked=set()
    for row in advisory["revoked"]:
        m.fields(row,"id version manifest_sha256 reason")
        key=m.key(row)
        m.match(row["manifest_sha256"],m.SHA)
        m.text(row["reason"],240)
        if key in listed or key in revoked or history.get(key)!=row["manifest_sha256"]:
            m.fail("Invalid collection revocation")
        revoked.add(key)
    if len(m.canonical(index))>MAX_BYTES:m.fail("Collection index too large")
    return index

def transition(old,new):
    validate(new)
    if old is None:return
    validate(old)
    a,b=old["catalog"],new["catalog"]
    if a["revision"]==b["revision"]:
        if m.canonical(old)!=m.canonical(new):m.fail("Collection revision changed")
        return
    if b["revision"]<a["revision"] or m.stamp(b["generated_at"])<=m.stamp(a["generated_at"]):
        m.fail("Older collection index refused")
    history={m.key(x):x["manifest_sha256"] for x in b["history"]}
    if any(history.get(m.key(x))!=x["manifest_sha256"] for x in a["history"]):
        m.fail("Collection history changed")
    if not {m.key(x) for x in old["advisory"]["revoked"]}<={m.key(x) for x in new["advisory"]["revoked"]}:
        m.fail("Collection revocation history changed")

def compatible(manifest,current):
    compat=manifest["compatibility"]
    return m.version(compat["core_min"])<=current<m.version(compat["core_max_exclusive"])

def resolve(collection,themes,content,core_version,optional=()):
    """Return deterministic selected references, never an executable plan.

    All catalog envelopes must be validated independently. Missing/unselected
    optional members are still checked, so a broken listing cannot be published.
    """
    validate_manifest(collection)
    m.validate(themes)
    c.validate(content)
    current=m.version(core_version.removesuffix("-dev"))
    if not compatible(collection,current):m.fail("Collection incompatible with this core")
    if not isinstance(optional,(list,tuple)) or len(optional)>MAX_ITEMS or any(not isinstance(x,str) for x in optional):
        m.fail("Invalid optional selection")
    selected=set(optional)
    permitted={x["id"] for x in collection["items"] if not x["required"]}
    if len(selected)!=len(optional) or not selected<=permitted:m.fail("Invalid optional selection")
    indexes={"theme":themes,"content":content}
    lookup={kind:{m.key(e["manifest"]):e for e in index["catalog"]["packages"]} for kind,index in indexes.items()}
    items=[]
    modules=set()
    total=0
    known=True
    acquisitions={}
    filenames={}
    for member in collection["items"]:
        kind=member["type"]
        entry=lookup[kind].get(m.key(member))
        if entry is None or entry["manifest_sha256"]!=member["manifest_sha256"] or m.digest(m.canonical(entry["manifest"]))!=member["manifest_sha256"]:
            m.fail("Collection member missing, withdrawn or changed")
        manifest=entry["manifest"]
        if not compatible(manifest,current):m.fail("Collection member incompatible with this core")
        if not member["required"] and member["id"] not in selected:continue
        if kind=="theme":
            size=manifest["artifact"]["size_bytes"]
        else:
            a=manifest["acquisition"]
            modules.add(a["module"])
            size=a.get("size_bytes") if a["mode"]=="exact" else None
            if a["mode"]=="exact":
                filename=a["key"].rsplit("/",1)[-1]
                if filename in filenames and filenames[filename]!=a["key"]:m.fail("Conflicting content destination")
                filenames[filename]=a["key"]
                prior=acquisitions.get(a["key"])
                identity=(a["sha256"],size)
                if prior is not None and prior!=identity:m.fail("Conflicting content archive identity")
                if prior is not None:size=0
                acquisitions[a["key"]]=identity
        if size is None:known=False
        else:total+=size
        items.append({**member,"name":manifest["name"],"transfer_bytes":size})
    return {"items":items,"modules":sorted(modules),"known_transfer_bytes":total,
            "transfer_bytes":total if known else None}
