"""Data-only contributor export; no fetch, install, write or publication."""
try:
    from . import marketplace as m, content_index as c, collection_index as col
except ImportError:
    import marketplace as m, content_index as c, collection_index as col

LIMIT=16384

def identity_available(index,manifest):
    key=m.key(manifest)
    if index and any(m.key(row)==key for row in index["catalog"]["history"]):
        raise ValueError("This ID and version already exist in catalog history; choose a new version or ID")

def content_draft(manifest,previous=None):
    c.validate_manifest(manifest)
    identity_available(previous,manifest)
    return export(manifest)

def collection_draft(metadata,choices,themes,content,previous=None):
    m.fields(metadata,"id version name description publisher license")
    m.key(metadata)
    if not isinstance(choices,list) or not 1<=len(choices)<=col.MAX_ITEMS:
        raise ValueError("Choose between one and sixteen resources")
    m.validate(themes)
    c.validate(content)
    lookup={kind:{m.key(e["manifest"]):e for e in index["catalog"]["packages"]}
            for kind,index in (("theme",themes),("content",content))}
    refs=[];lower=[];upper=[]
    for choice in choices:
        m.fields(choice,"type id version required")
        if choice["type"] not in lookup or type(choice["required"]) is not bool:
            raise ValueError("Invalid resource selection")
        entry=lookup[choice["type"]].get(m.key(choice))
        if not entry:raise ValueError("Resource is no longer in the saved catalog")
        refs.append({**choice,"manifest_sha256":entry["manifest_sha256"]})
        compat=entry["manifest"]["compatibility"]
        lower.append(compat["core_min"]);upper.append(compat["core_max_exclusive"])
    manifest={**metadata,"schema_version":1,"type":"collection","items":refs,
              "compatibility":{"core_min":max(lower,key=m.version),"core_max_exclusive":min(upper,key=m.version)}}
    col.validate_manifest(manifest)
    identity_available(previous,manifest)
    col.resolve(manifest,themes,content,manifest["compatibility"]["core_min"],[x["id"] for x in refs if not x["required"]])
    return export(manifest)

def export(manifest):
    raw=m.canonical(manifest)
    if len(raw)>LIMIT:raise ValueError("Manifest exceeds 16 KiB")
    return {"manifest":manifest,"canonical_json":raw.decode("ascii"),"sha256":m.digest(raw),
            "path":("collections" if manifest["type"]=="collection" else "content")+"/"+manifest["id"]+"/"+manifest["version"]+"/manifest.json"}
