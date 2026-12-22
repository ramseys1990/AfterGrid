"""Verified Carolinas and Georgia graph transfer, staging and provenance."""
import fcntl
import tarfile
import subprocess
import re
from concurrent.futures import ThreadPoolExecutor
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


def download(cache, areas, progress=None):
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
        done = 0
        for part in reviewed_parts(manifest.read_bytes()):
            receive(opener, package / part["name"], part["size"], part["sha256"])
            done += part["size"]
            if progress:
                progress(done)
        if os.path.lexists(target):
            raise FileExistsError("Routing package already present")
        package.rename(target)
    return target

MIB = 1024**2
MARKER = ".aftergrid-hosted.json"
LABEL = "Carolinas and Georgia"
SLOTS = {"tiles": "region.osm.pbf", "tiles-next": "incoming.osm.pbf"}


def matches(rows):
    return len(rows) == 3 and {row["path"] for row in rows} == {
        f"/north-america/us/{area}/{area}-latest.osm.pbf" for area in AREAS}


def estimate(free):
    required = TRANSFER + TILES + RESERVE
    fits = free is not None and free >= required
    return {"prebuilt": True, "transfer_bytes": TRANSFER, "installed_bytes": TILES,
            "required_free_bytes": required, "graph_min_free_now_bytes": required,
            "fits": fits, "pilot_fits": fits, "graph_min_fits": fits}


def proof(folder):
    marker = folder / MARKER
    ready = folder / ".aftergrid-ready"
    try:
        if (folder.is_symlink() or marker.is_symlink() or not marker.is_file()
                or ready.is_symlink() or not ready.is_file() or marker.stat().st_size > 16384
                or os.path.lexists(folder / ".aftergrid-source")):
            return None
        reviewed_parts(marker.read_bytes())
        return {"slot": folder.name, "region": REGION, "name": LABEL,
                "prebuilt": True, "manifest": MANIFEST, "size_bytes": TILES}
    except (OSError, ValueError):
        return None


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def extract(stream, dest, data):
    # Only ordinary USTAR tile files. Reject extensions before parsing payloads.
    total = 0
    for _ in range(data["count"]):
        header = stream.read(512)
        require(len(header) == 512 and header[257:263] == b"ustar\0", "Invalid header")
        entry = tarfile.TarInfo.frombuf(header, "ascii", "strict")
        require(entry.type == tarfile.REGTYPE and not entry.linkname, "Non-regular entry")
        require(re.fullmatch(r"tiles/[0-9](?:/[0-9]{3}){1,4}\.gph", entry.name), "Tile path")
        total += entry.size
        require(0 < entry.size <= 512*MIB and total <= data["size"], "Tile size")
        target = dest / entry.name[6:]
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as out:
            left = entry.size
            while left:
                chunk = stream.read(min(65536, left))
                require(chunk, "Short tile")
                out.write(chunk)
                left -= len(chunk)
        padding = -entry.size % 512
        require(stream.read(padding) == bytes(padding), "Invalid padding")
    require(total == data["size"], "Wrong total size")
    trailer = stream.read(10753)
    require(1024 <= len(trailer) <= 10752 and not any(trailer) and len(trailer)%512 == 0,
            "Unexpected archive trailer")


def stage(root, package, expected_slot, stopped):
    require(not root.is_symlink() and root.is_dir() and not package.is_symlink(), "Invalid directory")
    raw = (package / "manifest.json").read_bytes()
    reviewed_parts(raw)
    data = json.loads(raw)
    fd = os.open(root / ".aftergrid-build.lock", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        selector = root / "active-slot"
        require(not selector.is_symlink(), "Selector link")
        active = selector.read_text().strip() if selector.exists() else "tiles"
        require(active in ("tiles", "tiles-next"), "Selector")
        current = root / active
        require(not current.is_symlink(), "Active slot link")
        if current.exists():
            ready = current / ".aftergrid-ready"
            require(not ready.is_symlink() and ready.is_file(), "Active slot incomplete")
            target = root / ("tiles-next" if active == "tiles" else "tiles")
        else:
            require(not selector.exists() and not os.path.lexists(root / "tiles-next"), "Missing selected graph")
            target = current
        require(target.name == expected_slot and not os.path.lexists(root / SLOTS[target.name]), "Slot changed")
        require(not os.path.lexists(target), "Retained slot occupied")
        require(shutil.disk_usage(root).free >= data["size"] + 512*MIB, "Disk reserve")
        paths = []
        for index, part in enumerate(data["parts"]):
            name = f"graph.zst.{index:02d}"
            require(part["name"] == name and 0 < part["size"] <= 64*MIB, "Part metadata")
            path = package / name
            require(not path.is_symlink() and path.is_file() and path.stat().st_size == part["size"], "Part size")
            paths.append((path, part))

        def feed(pipe):
            with pipe:
                for path, part in paths:
                    with path.open("rb") as stream:
                        block = stream.read(part["size"] + 1)
                    require(len(block) == part["size"] and hashlib.sha256(block).hexdigest() == part["sha256"],
                            "Part digest")
                    pipe.write(block)
                    del block
        with tempfile.TemporaryDirectory(dir=root, prefix=".graph-stage-") as tmp:
            dest = Path(tmp) / "graph"
            dest.mkdir()
            with ThreadPoolExecutor(max_workers=1) as pool:
                with subprocess.Popen(["zstd", "-dq", "--memory=32MB"], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE) as decoder:
                    checked = pool.submit(feed, decoder.stdin)
                    try:
                        extract(decoder.stdout, dest, data)
                    except Exception:
                        decoder.kill()
                        raise
                    finally:
                        decoder.stdout.close()
                        checked.result()
                    require(decoder.wait() == 0, "Decompression failed")
            require(not stopped(), "Interrupted")
            require(not selector.is_symlink() and (selector.read_text().strip() if selector.exists() else "tiles") == active, "Selection changed")
            require(not os.path.lexists(root / SLOTS[target.name]), "Source appeared")
            (dest / MARKER).write_bytes(raw)
            (dest / "NOTICE.txt").write_text(
                "© OpenStreetMap contributors, ODbL 1.0. Extracts by Geofabrik.\n"
                "https://www.openstreetmap.org/copyright\nhttps://opendatacommons.org/licenses/odbl/1-0/\n"
                "https://github.com/ramseys1990/AfterGrid-Marketplace/releases/tag/" + TAG + "\n")
            (dest / ".aftergrid-ready").touch()
            require(not os.path.lexists(target), "Retained slot occupied")
            dest.rename(target)
        return target.name


