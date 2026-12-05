"""Read-only data marketplace catalog; fixed GitHub origin, no runtime installer."""
from datetime import datetime, timezone, timedelta
import hashlib
from http.client import HTTPException as TransportError
import json
import re
import time
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

# Read the fixed public Git remote directly, without the REST API quota.
REF_URL = "https://github.com/ramseys1990/AfterGrid-Marketplace.git/info/refs?service=git-upload-pack"
REF_MEDIA_TYPE = "application/x-git-upload-pack-advertisement"
RAW_BASE = "https://raw.githubusercontent.com/ramseys1990/AfterGrid-Marketplace/"
MAX_BYTES = 1024 * 1024
SHA = r"[a-f0-9]{64}"
COMMIT = r"[a-f0-9]{40}"
IDENT = r"community\.[a-z0-9]+(?:[.-][a-z0-9]+)*"
VERSION = r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}"

def fail(message="Invalid marketplace catalog"):
    raise ValueError(message)

def fields(value, names):
    if not isinstance(value, dict) or set(value) != set(names.split()):
        fail()

def match(value, pattern, limit=128):
    if not isinstance(value, str) or len(value) > limit or not re.fullmatch(pattern, value):
        fail()

def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        fail()

def text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or any(
        ord(c) < 32 or 127 <= ord(c) <= 159 or 0xD800 <= ord(c) <= 0xDFFF for c in value
    ):
        fail()

def stamp(value):
    match(value, r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)

def version(value):
    match(value, VERSION)
    return tuple(map(int, value.split(".")))

def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            fail("Duplicate catalog field")
        result[k] = v
    return result

def parse(raw, limit=MAX_BYTES):
    if not isinstance(raw, bytes) or len(raw) > limit:
        fail("Catalog exceeds size limit")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                          parse_constant=lambda _: fail())
    except (UnicodeError, RecursionError, ValueError) as exc:
        raise ValueError("Invalid marketplace JSON") from exc

def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("ascii")

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def key(row):
    match(row["id"], IDENT, 64)
    version(row["version"])
    return row["id"], row["version"]

def validate(index):
    fields(index, "catalog advisory")
    c, a = index["catalog"], index["advisory"]
    fields(c, "schema_version revision generated_at packages history")
    integer(c["schema_version"], 1, 1)
    integer(c["revision"], 1, 2147483647)
    stamp(c["generated_at"])
    for name, maximum in (("packages", 256), ("history", 4096)):
        if not isinstance(c[name], list) or len(c[name]) > maximum:
            fail()
    history, listed = {}, set()
    for row in c["history"]:
        fields(row, "id version manifest_sha256 artifact_sha256")
        k = key(row)
        match(row["manifest_sha256"], SHA)
        match(row["artifact_sha256"], SHA)
        if k in history:
            fail()
        history[k] = (row["manifest_sha256"], row["artifact_sha256"])
    for entry in c["packages"]:
        fields(entry, "manifest source_commit manifest_sha256 target")
        match(entry["source_commit"], COMMIT)
        match(entry["manifest_sha256"], SHA)
        m = entry["manifest"]
        fields(m, "schema_version id type version name description publisher license source_url compatibility artifact")
        integer(m["schema_version"], 1, 1)
        if m["type"] != "theme":
            fail("Unsupported marketplace package type")
        k = key(m)
        for name, limit in (("name", 48), ("description", 160), ("publisher", 100), ("license", 100)):
            text(m[name], limit)
        match(m["source_url"], r"https://[^\s]+", 512)
        compat = m["compatibility"]
        fields(compat, "theme_api core_min core_max_exclusive")
        integer(compat["theme_api"], 1, 1)
        if version(compat["core_min"]) >= version(compat["core_max_exclusive"]):
            fail()
        art = m["artifact"]
        fields(art, "file size_bytes sha256")
        if art["file"] != "theme.json":
            fail()
        integer(art["size_bytes"], 1, 16384)
        match(art["sha256"], SHA)
        if entry["target"] != "themes/" + art["sha256"] + ".json":
            fail()
        if k in listed or history.get(k) != (entry["manifest_sha256"], art["sha256"]):
            fail()
        listed.add(k)
    fields(a, "schema_version revision catalog_sha256 revoked")
    integer(a["schema_version"], 1, 1)
    integer(a["revision"], c["revision"], c["revision"])
    if a["catalog_sha256"] != digest(canonical(c)):
        fail("Catalog and advisories do not match")
    if not isinstance(a["revoked"], list) or len(a["revoked"]) > 4096:
        fail()
    revoked = set()
    for row in a["revoked"]:
        fields(row, "id version artifact_sha256 reason")
        k = key(row)
        text(row["reason"], 240)
        match(row["artifact_sha256"], SHA)
        if k in listed or k in revoked or k not in history or history[k][1] != row["artifact_sha256"]:
            fail()
        revoked.add(k)
    if len(canonical(index)) > MAX_BYTES:
        fail()
    return index

def transition(old, new):
    validate(new)
    if old is None:
        return
    validate(old)
    a, b = old["catalog"], new["catalog"]
    if a["revision"] == b["revision"]:
        if canonical(old) != canonical(new):
            fail("Marketplace revision changed without a new version")
        return
    if b["revision"] < a["revision"] or stamp(b["generated_at"]) <= stamp(a["generated_at"]):
        fail("Older marketplace catalog refused")
    prior = {key(x): (x["manifest_sha256"], x["artifact_sha256"]) for x in a["history"]}
    current = {key(x): (x["manifest_sha256"], x["artifact_sha256"]) for x in b["history"]}
    if any(current.get(k) != v for k, v in prior.items()):
        fail("Marketplace package history changed")
    if not {key(x) for x in old["advisory"]["revoked"]} <= {key(x) for x in new["advisory"]["revoked"]}:
        fail("Marketplace revocation history changed")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        fail("Marketplace redirect refused")

def fetch(url, limit):
    # No environment proxies, credentials or caller-defined destination.
    opener = build_opener(ProxyHandler({}), NoRedirect())
    headers = {"User-Agent": "AfterGrid-Marketplace",
               "Accept": REF_MEDIA_TYPE if url == REF_URL else "application/json",
               "Accept-Encoding": "identity"}
    if url == REF_URL:
        headers["Cache-Control"] = "no-cache"
    request = Request(url, headers=headers)
    deadline = time.monotonic() + 10
    with opener.open(request, timeout=5) as response:
        if response.status != 200 or response.geturl() != url:
            fail("Unexpected marketplace response")
        if url == REF_URL and response.headers.get_content_type() != REF_MEDIA_TYPE:
            fail("Unexpected marketplace reference format")
        if response.headers.get("Content-Encoding", "identity") != "identity":
            fail("Unexpected marketplace encoding")
        length = response.headers.get("Content-Length")
        if length is not None and (not length.isdecimal() or int(length) > limit):
            fail("Marketplace response too large")
        data = bytearray()
        while True:
            if time.monotonic() > deadline:
                fail("Marketplace request timed out")
            chunk = response.read1(min(65536, limit + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > limit:
                fail("Marketplace response too large")
        if time.monotonic() > deadline or (length is not None and len(data) != int(length)):
            fail("Incomplete or timed out marketplace response")
        return bytes(data)

def retrieve():
    try:
        return retrieve_index()
    except TransportError as exc:
        raise ValueError("Marketplace response incomplete") from exc

def parse_branch_ref(raw):
    """Read only the bounded smart-HTTP v0 reference advertisement, not a pack."""
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        fail("Invalid marketplace reference")
    offset = 0
    def packet():
        nonlocal offset
        header = raw[offset:offset+4]
        if not re.fullmatch(rb"[0-9a-f]{4}", header):
            fail("Invalid marketplace reference packet")
        size = int(header, 16)
        offset += 4
        if size == 0:
            return None
        if not 4 < size <= 65520 or offset + size - 4 > len(raw):
            fail("Invalid marketplace reference packet")
        payload = raw[offset:offset+size-4]
        offset += size-4
        return payload.removesuffix(b"\n")
    if packet() != b"# service=git-upload-pack" or packet() is not None:
        fail("Invalid marketplace reference service")
    commit = None
    first = True
    while (line := packet()) is not None:
        if first:
            line, sep, capabilities = line.partition(b"\0")
            if not sep or not capabilities:
                fail("Invalid marketplace reference capabilities")
            first = False
        if not re.fullmatch(rb"[a-f0-9]{40} (?:HEAD|refs/[^\x00-\x20\x7f]+|capabilities\^\{\})", line):
            fail("Invalid marketplace reference record")
        sha, name = line.split(b" ", 1)
        if name == b"refs/heads/main":
            if commit is not None or sha == b"0"*40:
                fail("Invalid marketplace main reference")
            commit = sha.decode("ascii")
    if offset != len(raw) or commit is None:
        fail("Missing or incomplete marketplace main reference")
    return commit

def resolve_commit():
    return parse_branch_ref(fetch(REF_URL, MAX_BYTES))

def retrieve_index(previous=None):
    commit = resolve_commit()
    if previous is not None and previous["commit"] == commit:
        return commit, validate(previous["index"])
    index = validate(parse(fetch(RAW_BASE + commit + "/catalog/index.json", MAX_BYTES)))
    return commit, index

def cached(con):
    row = con.execute("SELECT commit_sha, refreshed_at, index_json FROM marketplace_cache WHERE id=1").fetchone()
    if row is None:
        return None
    commit, refreshed, raw = row
    match(commit, COMMIT)
    stamp(refreshed)
    return {"commit": commit, "refreshed_at": refreshed, "index": validate(parse(raw.encode("utf-8")))}

def store(con, commit, index):
    match(commit, COMMIT)
    old = cached(con)
    transition(old["index"] if old else None, index)
    refreshed = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    con.execute("INSERT INTO marketplace_cache VALUES (1,?,?,?) ON CONFLICT(id) DO UPDATE SET commit_sha=excluded.commit_sha,refreshed_at=excluded.refreshed_at,index_json=excluded.index_json",
                (commit, refreshed, canonical(index).decode("ascii")))
    return cached(con)


class SelectionChanged(ValueError):
    """The administrator must review a current listing before proceeding."""

def select_theme(index, ident, release, sha256, core_version):
    validate(index)
    match(ident, IDENT, 64)
    version(release)
    match(sha256, SHA)
    # Development builds use the same numeric core API version as their base.
    current = version(core_version.removesuffix("-dev"))
    for entry in index["catalog"]["packages"]:
        manifest = entry["manifest"]
        if (manifest["id"], manifest["version"]) != (ident, release):
            continue
        if manifest["artifact"]["sha256"] != sha256:
            raise SelectionChanged("Package changed; refresh and review the listing")
        c = manifest["compatibility"]
        if not version(c["core_min"]) <= current < version(c["core_max_exclusive"]):
            raise SelectionChanged("Theme is incompatible with this core version")
        return entry
    raise SelectionChanged("Theme version is no longer listed; refresh the catalog")

def download_theme(commit, entry):
    try:
        from . import ui_themes
    except ImportError:
        import ui_themes
    match(commit, COMMIT)
    m = entry["manifest"]
    art = m["artifact"]
    match(art["sha256"], SHA)
    target = "themes/" + art["sha256"] + ".json"
    if entry["target"] != target:
        fail()
    try:
        raw = fetch(RAW_BASE + commit + "/catalog/" + target, art["size_bytes"])
    except TransportError as exc:
        raise ValueError("Incomplete theme download") from exc
    if len(raw) != art["size_bytes"] or digest(raw) != art["sha256"]:
        fail("Theme integrity check failed")
    package = ui_themes.parse(raw)
    if (package["theme"]["id"], package["theme"]["name"], package["version"], package["license"]) != (
        m["id"], m["name"], m["version"], m["license"]
    ):
        fail("Theme identity differs from listing")
    return package

def install_theme(con, commit, index, entry, package):
    """Use the existing theme table; receipts protect local imports from overwrite."""
    try:
        from . import ui_themes
    except ImportError:
        import ui_themes
    ui_themes.validate(package)
    m = entry["manifest"]
    ident = m["id"]
    current = con.execute("SELECT package FROM ui_themes WHERE id=?", (ident,)).fetchone()
    receipt = con.execute("SELECT package_sha256 FROM marketplace_theme_receipts WHERE id=?", (ident,)).fetchone()
    if current is not None:
        old = ui_themes.parse(current[0].encode("utf-8"))
        if receipt is None or receipt[0] != digest(canonical(old)):
            raise SelectionChanged("A local theme already uses this ID; remove it first")
        if version(package["version"]) <= version(old["version"]):
            raise SelectionChanged("Only a newer marketplace theme version can replace an installed one")
    elif con.execute("SELECT COUNT(*) FROM ui_themes").fetchone()[0] >= ui_themes.MAX_CUSTOM:
        raise SelectionChanged("Local theme limit reached")
    store(con, commit, index)
    con.execute("INSERT INTO ui_themes VALUES (?,?) ON CONFLICT(id) DO UPDATE SET package=excluded.package",
                (ident, json.dumps(package, ensure_ascii=False)))
    con.execute("INSERT INTO marketplace_theme_receipts VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version, artifact_sha256=excluded.artifact_sha256, package_sha256=excluded.package_sha256, commit_sha=excluded.commit_sha",
                (ident, m["version"], m["artifact"]["sha256"], digest(canonical(package)), commit))
    return {"id": ident, "version": m["version"], "updated": current is not None}


# A single optional catalog check per day; retry a failed check after one hour.
# The immutable commit is the conditional key: unchanged commits need no index transfer.
REFRESH_INTERVAL = timedelta(days=1)
RETRY_INTERVAL = timedelta(hours=1)

def utc_text(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def refresh_policy(con):
    row = con.execute("SELECT enabled,next_at FROM marketplace_refresh_policy WHERE id=1").fetchone()
    if row is None:
        return {"enabled": False, "next_at": None}
    enabled, next_at = row
    if enabled not in (0,1) or (enabled and next_at is None) or (not enabled and next_at is not None):
        fail("Invalid marketplace refresh policy")
    if next_at is not None:
        stamp(next_at)
    return {"enabled": bool(enabled), "next_at": next_at}

def configure_refresh(con, enabled, now=None):
    now = now or datetime.now(timezone.utc)
    existing = refresh_policy(con)
    if existing["enabled"] == enabled:
        return existing
    next_at = utc_text(now + REFRESH_INTERVAL) if enabled else None
    con.execute("INSERT INTO marketplace_refresh_policy VALUES (1,?,?) ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled,next_at=excluded.next_at",(int(enabled),next_at))
    return refresh_policy(con)

def schedule_result(con, success, now=None):
    if refresh_policy(con)["enabled"]:
        now = now or datetime.now(timezone.utc)
        con.execute("UPDATE marketplace_refresh_policy SET next_at=? WHERE id=1",
                    (utc_text(now + (REFRESH_INTERVAL if success else RETRY_INTERVAL)),))

def scheduled_refresh(db, now=None, also_refresh=None):
    """Called under the existing core mutation lock, outside recovery/maintenance."""
    now = now or datetime.now(timezone.utc)
    with db() as con:
        policy = refresh_policy(con)
        if not policy["enabled"] or stamp(policy["next_at"]) > now:
            return False
        # Persist the retry before networking; a crash cannot cause a tight retry loop.
        schedule_result(con, False, now)
        previous = cached(con)
    try:
        commit,index = retrieve_index(previous)
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            store(con,commit,index)
        if also_refresh is not None:
            also_refresh(db,commit)
        with db() as con:
            schedule_result(con,True,now)
    except (OSError,ValueError,TransportError):
        return False
    return True
