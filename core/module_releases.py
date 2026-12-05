"""Read-only official upstream release metadata for reviewed native modules."""
import re
from datetime import date
from http.client import HTTPException as TransportError

try:from . import marketplace, core_releases, native_setup
except ImportError:import marketplace, core_releases, native_setup

# Image publisher and release publisher are fixed per shipped definition.
# Never derive an outbound request from a caller's URL, tag, image or label.
SOURCES={
    "kiwix":("ghcr.io/kiwix/kiwix-serve","kiwix/kiwix-tools","semver"),
    "homebox":("ghcr.io/sysadminsmedia/homebox","sysadminsmedia/homebox","semver"),
    "grocy":("lscr.io/linuxserver/grocy","linuxserver/docker-grocy","linuxserver"),
    "media":("jellyfin/jellyfin","jellyfin/jellyfin","jellyfin"),
    "kolibri":("ghcr.io/learningequality/kolibri","learningequality/kolibri","semver"),
    "meshmonitor":("ghcr.io/yeraze/meshmonitor","Yeraze/meshmonitor","semver"),
    "tailscale":("ghcr.io/tailscale/tailscale","tailscale/tailscale","semver"),
    "kopia":("kopia/kopia","kopia/kopia","semver"),
    "maps":("maptiler/tileserver-gl-light","maptiler/tileserver-gl","semver"),
    "routing":("ghcr.io/valhalla/valhalla","valhalla/valhalla","semver"),
    "notes":("dokuwiki/dokuwiki","dokuwiki/dokuwiki","date"),
    "tak":("ghcr.io/microtak/microtak-server","microtak/microtak-server","semver"),
}
NUM=r"(?:0|[1-9][0-9]{0,5})"


def version(value,scheme):
    if not isinstance(value,str) or len(value)>64:raise ValueError("Unknown version format")
    raw=value.removeprefix("v")
    if scheme=="date":
        raw=raw.removeprefix("release-")
        match=re.fullmatch(r"([0-9]{4}-[0-9]{2}-[0-9]{2})([a-z]?)",raw)
        if not match:raise ValueError("Unknown date release format")
        key=(date.fromisoformat(match[1]).toordinal(),ord(match[2]) if match[2] else 0)
    elif scheme=="linuxserver":
        match=re.fullmatch(r"("+NUM+r")\.("+NUM+r")\.("+NUM+r")-ls("+NUM+r")",raw)
        if not match:raise ValueError("Unknown LinuxServer release format")
        key=tuple(map(int,match.groups()))
    else:
        pattern=NUM+r"\."+NUM+r"\."+NUM if scheme=="semver" else NUM+r"\."+NUM+r"(?:\."+NUM+r")?"
        if not re.fullmatch(pattern,raw):raise ValueError("Unknown stable release format")
        parts=tuple(map(int,raw.split(".")))
        key=parts+(0,)*(3-len(parts))
    return raw,key


def discover(ident,local):
    if ident not in SOURCES:raise ValueError("No reviewed upstream source")
    image,repo,scheme=SOURCES[ident]
    rows=local.get("services")
    if not isinstance(rows,list) or len(rows)!=1 or not isinstance(rows[0],dict):
        raise ValueError("Expected one reviewed native service")
    row=rows[0];reference=row.get("configured_image")
    if not isinstance(reference,str):raise ValueError("Missing image reference")
    match=re.fullmatch(re.escape(image)+r":([^@\s]+)(?:@sha256:[a-f0-9]{64})?",reference)
    if not match:raise ValueError("Configured image does not match reviewed publisher")
    configured,configured_key=version(match[1],scheme)
    # A tag is not immutable version proof. Only describe matching installed
    # image identity as evidence, not as authoritative upstream version.
    state=row.get("comparison")
    installed_match=state=="matches local target"
    try:
        url="https://api.github.com/repos/"+repo+"/releases/latest"
        upstream=marketplace.parse(marketplace.fetch(url,core_releases.LIMIT),core_releases.LIMIT)
        if (not isinstance(upstream,dict) or upstream.get("draft") is not False or upstream.get("prerelease") is not False):
            raise ValueError("No stable release")
        tag=upstream.get("tag_name")
        latest,latest_key=version(tag,scheme)
        published=upstream.get("published_at");marketplace.stamp(published)
        notes=upstream.get("body")
        if notes is None:notes=""
        if not isinstance(notes,str):raise ValueError("Invalid release notes")
    except (TransportError,OSError,ValueError) as exc:
        raise ValueError("Upstream release unavailable") from exc
    text="".join(c for c in notes[:core_releases.NOTES_LIMIT] if c in "\n\t" or
                 (ord(c)>=32 and not 127<=ord(c)<=159 and not 0xD800<=ord(c)<=0xDFFF))
    history=core_releases.release_history("https://api.github.com/repos/"+repo,configured_key,latest_key,
        lambda tag:version(tag,scheme)) if latest_key>configured_key else {"changes":[],"history_status":"not_needed"}
    return {**history,"module":ident,"configured_version":configured,"installed_matches_reference":installed_match,
            "latest_version":latest,"comparison":"newer" if latest_key>configured_key else "current" if latest_key==configured_key else "ahead",
            "published_at":published,"notes":text,"notes_truncated":len(notes)>core_releases.NOTES_LIMIT,
            "release_url":"https://github.com/"+repo+"/releases/tag/"+tag}


def runtime_version(ident,local):
    """Observed native application version, distinct from image tag or ID.

    Start with Jellyfin's existing fixed public information endpoint; no
    native credentials, generic URLs, or additional service. Unsupported
    applications remain unconfirmed rather than guessing from an image tag.
    """
    result={"status":"not_supported","version":None,"matches_configured":None}
    if ident!="media":return result
    result["status"]="unavailable"
    try:
        rows=local["services"]
        if len(rows)!=1 or rows[0].get("service")!="media":
            return result
        row=rows[0]
        images=row.get("installed_image_ids")
        if not isinstance(images,list) or len(images)!=1 or not isinstance(images[0],str) or not re.fullmatch(r"sha256:[a-f0-9]{64}",images[0]):
            return result
        reference=row.get("configured_image")
        match=re.fullmatch(r"jellyfin/jellyfin:([^@\s]+)(?:@sha256:[a-f0-9]{64})?",reference or "")
        if not match:return result
        _,configured=version(match[1],"jellyfin")
        client=native_setup.NativeClient("media")
        try:value=client.request("/System/Info/Public")
        finally:client.close()
        if not isinstance(value,dict):return result
        observed,key=version(value.get("Version"),"jellyfin")
        return {"status":"observed","version":observed,"matches_configured":key==configured}
    except (native_setup.SetupError,TransportError,OSError,ValueError,TypeError,KeyError):
        return result
