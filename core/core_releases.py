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
    return {"installed_version":installed,"latest_version":version,"published_at":published,
            "comparison":"newer" if key>current else "current" if key==current else "ahead",
            "notes":notes,"notes_truncated":len(row.get("body") or "")>NOTES_LIMIT,
            "release_url":"https://github.com/ramseys1990/AfterGrid/releases/tag/v"+version}
