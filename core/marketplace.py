"""Read-only data marketplace catalog; fixed GitHub origin, no runtime installer."""
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException as TransportError
import json
import re
import time
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

REF_URL = "https://api.github.com/repos/ramseys1990/AfterGrid-Marketplace/git/ref/heads/main"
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
    request = Request(url, headers={"User-Agent": "AfterGrid-Marketplace",
                                   "Accept": "application/json", "Accept-Encoding": "identity"})
    deadline = time.monotonic() + 10
    with opener.open(request, timeout=5) as response:
        if response.status != 200 or response.geturl() != url:
            fail("Unexpected marketplace response")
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

def retrieve_index():
    ref = parse(fetch(REF_URL, 16384), 16384)
    if not isinstance(ref, dict) or ref.get("ref") != "refs/heads/main" or not isinstance(ref.get("object"), dict):
        fail("Invalid marketplace branch reference")
    obj = ref["object"]
    commit = obj.get("sha")
    if obj.get("type") != "commit":
        fail("Invalid marketplace source")
    match(commit, COMMIT)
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
