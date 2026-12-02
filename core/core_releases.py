"""Advisory GitHub release discovery. Never grants executable approval."""
import re
from http.client import HTTPException as TransportError
from urllib.error import HTTPError

try:from . import marketplace
except ImportError:import marketplace

BASE="https://api.github.com/repos/ramseys1990/AfterGrid"
LATEST=BASE+"/releases/latest"
LIMIT=1024*1024
NOTES_LIMIT=16000
VERSION=re.compile(marketplace.VERSION)


def version_key(value):
    if not isinstance(value,str):raise ValueError("Invalid installed version")
    development=value.endswith("-dev")
    stable=value.removesuffix("-dev")
    if not VERSION.fullmatch(stable):raise ValueError("Invalid release version")
    return (*map(int,stable.split(".")),0 if development else 1)


def release_history(base,current,latest,parse_tag):
    """One bounded page; never claim completeness if the starting release is absent."""
    try:
        rows=marketplace.parse(marketplace.fetch(base+"/releases?per_page=20",LIMIT),LIMIT)
        if not isinstance(rows,list) or len(rows)>20:raise ValueError("Invalid release history")
    except (TransportError,OSError,ValueError):
        return {"changes":[],"history_status":"unavailable"}
    entries={};seen=set();boundary=False;partial=False
    for row in rows:
        if not isinstance(row,dict):
            partial=True;continue
        if row.get("draft") is True or row.get("prerelease") is True:continue
        try:
            if row.get("draft") is not False or row.get("prerelease") is not False:raise ValueError()
            tag=row.get("tag_name")
            label,key=parse_tag(tag)
            marketplace.stamp(row.get("published_at"))
            notes=row.get("body")
            if notes is None:notes=""
            if not isinstance(notes,str):raise ValueError()
        except ValueError:
            partial=True;continue
        if key==current:boundary=True
        if not current<key<=latest:continue
        if key in seen:
            partial=True;continue
        seen.add(key)
        entries[key]=(label,notes)
    changes=[];remaining=NOTES_LIMIT
    for key,(label,notes) in sorted(entries.items(),reverse=True):
        raw=notes[:remaining]
        clean="".join(c for c in raw if c in "\n\t" or
                      (ord(c)>=32 and not 127<=ord(c)<=159 and not 0xD800<=ord(c)<=0xDFFF))
        changes.append({"version":label,"notes":clean,"truncated":len(notes)>len(raw)})
        remaining-=len(raw)
        if len(raw)<len(notes):partial=True
    # GitHub lists by creation order, not strictly semantic order. Even a
    # visible boundary cannot prove that all intervening releases were listed.
    status="available" if boundary and latest in seen and len(rows)<20 and not partial else "partial"
    return {"changes":changes,"history_status":status}


def core_tag(tag):
    if not isinstance(tag,str) or not tag.startswith("v") or not VERSION.fullmatch(tag[1:]):
        raise ValueError("Invalid stable tag")
    return tag[1:],version_key(tag[1:])


def discover(installed):
    current=version_key(installed)
    try:
        row=marketplace.parse(marketplace.fetch(LATEST,LIMIT),LIMIT)
    except HTTPError as exc:
        # GitHub may also return 404 for inaccessible repositories. Do not
        # claim the appliance is up to date on a missing response.
        raise ValueError("GitHub release unavailable") from exc
    except (TransportError,OSError,ValueError) as exc:
        raise ValueError("GitHub release unavailable") from exc
    if (not isinstance(row,dict) or row.get("draft") is not False or
        row.get("prerelease") is not False or not isinstance(row.get("tag_name"),str) or
        not row["tag_name"].startswith("v")):
        raise ValueError("Expected published stable GitHub release")
    version=row["tag_name"][1:]
    if not VERSION.fullmatch(version):raise ValueError("Invalid stable release tag")
    published=row.get("published_at")
    marketplace.stamp(published)
    notes=row.get("body") or ""
    if not isinstance(notes,str):raise ValueError("Invalid release notes")
    # Notes are displayed as text, never HTML or executable Markdown.
    notes="".join(c for c in notes[:NOTES_LIMIT] if c in "\n\t" or
                  (ord(c)>=32 and not 127<=ord(c)<=159 and not 0xD800<=ord(c)<=0xDFFF))
    key=version_key(version)
    history=release_history(BASE,current,key,core_tag) if key>current else {"changes":[],"history_status":"not_needed"}
    return {**history,"installed_version":installed,"latest_version":version,"published_at":published,
            "comparison":"newer" if key>current else "current" if key==current else "ahead",
            "notes":notes,"notes_truncated":len(row.get("body") or "")>NOTES_LIMIT,
            "release_url":"https://github.com/ramseys1990/AfterGrid/releases/tag/v"+version}
