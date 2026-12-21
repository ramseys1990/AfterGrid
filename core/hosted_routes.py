"""Download a reviewed graph to a private cache. No active routing writes."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import urllib.parse
import urllib.request


REGION = "carolinas-ga"
AREAS = frozenset({"georgia", "north-carolina", "south-carolina"})
TAG = "routes-carolinas-ga-20261220-r1"
BASE = "https://github.com/ramseys1990/AfterGrid-Marketplace/releases/download/" + TAG + "/"
MANIFEST = "198bfa195caa3e35556c74a69dc9a78c75bb2b279e4da4b90f69bcb3a39c3a5b"
IMAGE = "ghcr.io/valhalla/valhalla:3.9.3@sha256:cf618ccafdead96829282acc81a70aa00947c2f28ddcf118f0194acf2fbc7e9d"
TRANSFER = 654553155
TILES = 1721783656
RESERVE = 512 * 1024**2


class AssetRedirect(urllib.request.HTTPRedirectHandler):
    max_redirections = 1

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urllib.parse.urlsplit(newurl)
        if (not req.full_url.startswith(BASE) or target.scheme != "https" or
                target.netloc != "release-assets.githubusercontent.com" or
                not target.path.startswith("/github-production-release-asset/") or target.fragment):
            raise ValueError("Unexpected routing asset location")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def receive(opener, path, limit, checksum, *, exact=True):
    digest = hashlib.sha256()
    count = 0
    with opener.open(BASE + path.name, timeout=45) as response, path.open("xb") as out:
        if response.status != 200 or response.headers.get("Content-Encoding", "identity") != "identity":
            raise ValueError("Unexpected routing response")
        while True:
            chunk = response.read(min(256 * 1024, limit + 1 - count))
            if not chunk:
                break
            count += len(chunk)
            if count > limit:
                raise ValueError("Oversized routing asset")
            digest.update(chunk)
            out.write(chunk)
    if (exact and count != limit) or digest.hexdigest() != checksum:
        raise ValueError("Routing asset verification failed")


def reviewed_parts(raw):
    if hashlib.sha256(raw).hexdigest() != MANIFEST:
        raise ValueError("Unknown routing manifest")
    data = json.loads(raw)
    if (data["format"] != "aftergrid-graph-test-1" or data["region"] != REGION or
            data["areas"] != sorted(AREAS) or data["image"] != IMAGE or
            data["size"] != TILES or data["count"] != 726 or
            data["license"] != "ODbL-1.0" or data["attribution"] != "OpenStreetMap contributors" or
            len(data["parts"]) != 10 or sum(p["size"] for p in data["parts"]) != TRANSFER):
        raise ValueError("Unexpected routing package")
    for index, part in enumerate(data["parts"]):
        if part["name"] != f"graph.zst.{index:02d}" or not 0 < part["size"] <= 64 * 1024**2:
            raise ValueError("Unexpected routing part")
    return data["parts"]


def download(cache, areas):
    """Only accept the exact reviewed region. Caller owns a private same-disk cache."""
    if len(areas) != len(AREAS) or frozenset(areas) != AREAS:
        raise ValueError("No exact prebuilt region")
    cache = Path(cache)
    if cache.is_symlink() or not cache.is_dir():
        raise ValueError("Invalid routing cache")
    target = cache / TAG
    if os.path.lexists(target):
        raise FileExistsError("Routing package already present")
    if shutil.disk_usage(cache).free < TRANSFER + TILES + RESERVE:
        raise ValueError("Insufficient space for download and graph")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), AssetRedirect())
    with tempfile.TemporaryDirectory(dir=cache, prefix=".routes-") as tmp:
        package = Path(tmp) / REGION
        package.mkdir(mode=0o700)
        manifest = package / "manifest.json"
        receive(opener, manifest, 16384, MANIFEST, exact=False)
        for part in reviewed_parts(manifest.read_bytes()):
            receive(opener, package / part["name"], part["size"], part["sha256"])
        if os.path.lexists(target):
            raise FileExistsError("Routing package already present")
        package.rename(target)
    return target
