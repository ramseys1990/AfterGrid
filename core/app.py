"""Small local portal. No Docker access or external identity dependencies."""
import asyncio
import hashlib
import stat
import subprocess
import tempfile
import hmac
import json
import ipaddress
import os
import re
import secrets
import sqlite3
import shutil
import threading
import time
import xml.etree.ElementTree as ET
from collections import deque
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

# Explicit release-owned stateless recovery selection; empty until candidate approval.
REVIEWED_STATELESS_RECOVERY=frozenset()

try:
    from .worker_client import call, WorkerUnavailable, READER_LIMIT, upload_reader, download_reader
    from .content import search_catalog, local_inventory, CatalogUnavailable
    from .content_backup_guard import content_admission
    from .backup_schedule import BackupSchedules, SOURCES as SCHEDULE_SOURCES, INTERVALS as SCHEDULE_INTERVALS
    from .downloads import Downloads, metadata as zim_metadata
    from .households import Households
    from .inventory import Inventory, InventoryError
    from .native_setup import prepare as prepare_native, validate as validate_native, SetupError as NativeSetupError
    from .map_downloads import MapDownloads, local_archives, map_archive_path, pack_archive_name
    from .routing import route, RouteError
    from .waypoints import MapPlans
    from .routing_downloads import RoutingDownloads
    from .place_search import PlaceSearch
    from .communications import Communications
    from . import ui_themes, marketplace, marketplace_content, marketplace_collections, contributor, portable_packages, portable_local, portable_staging, geographic_index, region_presets, core_releases, module_releases, auto_updates
except ImportError:
    from worker_client import call, WorkerUnavailable, READER_LIMIT, upload_reader, download_reader
    from content import search_catalog, local_inventory, CatalogUnavailable
    from content_backup_guard import content_admission
    from backup_schedule import BackupSchedules, SOURCES as SCHEDULE_SOURCES, INTERVALS as SCHEDULE_INTERVALS
    from downloads import Downloads, metadata as zim_metadata
    from households import Households
    from inventory import Inventory, InventoryError
    from native_setup import prepare as prepare_native, validate as validate_native, SetupError as NativeSetupError
    from map_downloads import MapDownloads, local_archives, map_archive_path, pack_archive_name
    from routing import route, RouteError
    from waypoints import MapPlans
    from routing_downloads import RoutingDownloads
    from place_search import PlaceSearch
    from communications import Communications
    import ui_themes, marketplace, marketplace_content, marketplace_collections, contributor, portable_packages, portable_local, portable_staging, geographic_index, region_presets, core_releases, module_releases, auto_updates

ROOT = Path(__file__).parent
APP_VERSION = (ROOT / "VERSION").read_text(encoding="ascii").strip()
if not re.fullmatch(r"(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})(?:-dev)?", APP_VERSION):
    raise RuntimeError("Invalid AfterGrid source version")
COOKIE = "aftergrid_session"
TTL = 12 * 60 * 60
SCHEDULE_INTERVAL = 30
CATALOG = [
    ("kiwix", "Kiwix", "Offline knowledge", "Knowledge"),
    ("homebox", "Homebox", "Equipment, storage and QR labels", "Inventory"),
    ("grocy", "Grocy", "Consumables and recipes", "Inventory"),
    ("kopia", "Kopia", "Encrypted backups", "System"),
    ("maps", "Offline maps and routing", "Regional maps and navigation", "Navigation"),
    ("meshmonitor", "MeshMonitor (Meshtastic / MeshCore)", "Local mesh communications", "Communications"),
    ("tak", "MicroTAK server", "Local certificate-authenticated TAK", "Communications"),
    ("kolibri", "Kolibri", "Offline education", "Knowledge"),
    ("media", "Jellyfin media library", "Offline videos and audio", "Knowledge"),
    ("notes", "DokuWiki documents and notes", "Shared emergency documents and procedures", "Preparedness"),
]

class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)

class Setup(Credentials):
    token: str = Field(min_length=1, max_length=128)
    server_name: str = Field(default="AfterGrid", min_length=1, max_length=80)

class Selection(BaseModel):
    modules: list[str] = Field(default_factory=list, max_length=12)

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def notification_records(rows, source):
    """Add opaque read-marker identities to persisted terminal records only."""
    states = {"jobs": {"succeeded", "failed", "interrupted"},
              "downloads": {"complete", "failed"}}[source]
    if not isinstance(rows, list):
        return rows
    result = []
    for row in rows:
        if not isinstance(row, dict):
            result.append(row)
            continue
        item = dict(row)
        ident, stamp = ((row.get("id"), row.get("created")) if source == "jobs"
                        else (row.get("key"), row.get("updated")))
        if (row.get("state") in states and type(stamp) is int
                and ((source == "jobs" and type(ident) is int and ident > 0)
                     or (source == "downloads" and isinstance(ident, str) and ident))):
            item["notification_id"] = digest(json.dumps(
                [source, ident, stamp, row["state"]], separators=(",", ":")))
        result.append(item)
    return result

def safe_core_update_log(rows):
    steps={"checking_updater","downloading_updater","verifying_updater",
    "checking_release","downloading_release","checking_archive","building_images",
           "images_built","retaining_previous","prepared","checking_installation",
           "testing_candidate","candidate_tested","installing_candidate","checkpointing",
           "starting_candidate","verifying_candidate","restoring_previous","installed","rolled_back","failed"}
    reasons={"approval_changed","approval_unavailable","archive_invalid","download_failed","storage_full",
             "configuration_changed","scope_incompatible","staging_invalid","docker_failed","inspection_required","unknown","memory_exhausted"}
    result=[]
    if not isinstance(rows,list):return result
    for row in rows[:48]:
        if not isinstance(row,dict):continue
        stamp,step=row.get("time"),row.get("step")
        if type(stamp) is not int or not 0<stamp<4102444800 or not isinstance(step,str) or step not in steps:continue
        item={"time":stamp,"step":step}
        reason=row.get("reason")
        if step=="failed" and isinstance(reason,str) and reason in reasons:item["reason"]=reason
        result.append(item)
    return result


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=1, maxmem=64*1024*1024).hex()

def map_request_summary(job, routing_status):
    """Report recovery without rewriting job history or dispatching work."""
    if job.get("stage") != "failed" or not job.get("worker_id") or not job.get("route_token"):
        return job
    target = job.get("target")
    source = {"tiles": "region.osm.pbf", "tiles-next": "incoming.osm.pbf"}.get(target)
    if not source:
        return job
    try:
        routing = routing_status()
    except (OSError, ValueError):
        return job
    if not routing.get("verified_dataset"):
        return job
    if job["route_token"] not in (routing.get("estimate_token"), routing.get("pack_token")):
        # A newer verified download supersedes this attempt. Keep the failure in Activity.
        return {"stage": "idle"}
    proof = routing.get("selected_graph_source") or {}
    if (routing.get("graph_ready") and routing.get("selected_slot") == target
            and routing.get("slot") == source and proof.get("slot") == target
            and proof.get("source_slot") == source):
        return {**job, "stage": "complete", "detail": "Offline navigation prepared and started"}
    return job


def create_app(data_dir=None):
    data = Path(data_dir or os.environ.get("AFTERGRID_DATA", "./data/core"))
    secure_cookie = os.environ.get("AFTERGRID_SECURE_COOKIE", "false").lower() == "true"
    configured_origin = os.environ.get("AFTERGRID_ORIGIN", "").rstrip("/")
    recovery_core_only = os.environ.get("AFTERGRID_RECOVERY_CORE_ONLY") == "1"
    recovery_offline = os.environ.get("AFTERGRID_RECOVERY_OFFLINE") == "1"
    downloads = Downloads(data, os.environ.get("AFTERGRID_KIWIX_CONTENT","/content/kiwix"))
    households = Households(data)
    inventory = Inventory(data)
    plans = MapPlans(data)
    comms = Communications(data)
    routing_data = RoutingDownloads(data,os.environ.get('AFTERGRID_ROUTING_CONTENT','/content/routing'))
    maps = MapDownloads(data,os.environ.get('AFTERGRID_MAP_CONTENT','/content/maps'))
    places = PlaceSearch(data,routing_data.content)
    attempts = deque()
    lock = threading.Lock()
    mutation_lock = asyncio.Lock()
    maintenance_path = data / "recovery-maintenance.json"
    schedules = BackupSchedules(data)
    offline_request_path=data/"offline-map-request.json"

    def maintenance():
        try:
            info=maintenance_path.lstat()
        except FileNotFoundError:
            return None
        if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=8192:
            raise ValueError("Invalid maintenance marker")
        value=json.loads(maintenance_path.read_text())
        if value.get("format")!=1 or value.get("phase") not in {"capturing","sealed","updating"}:
            raise ValueError("Invalid maintenance marker")
        return value

    def save_maintenance(value):
        fd,tmp=tempfile.mkstemp(prefix=".recovery-maintenance-",dir=data)
        try:
            with os.fdopen(fd,"w") as out:
                json.dump(value,out,sort_keys=True)
                out.flush()
                os.fsync(out.fileno())
            os.replace(tmp,maintenance_path)
            directory_fd=os.open(data,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(directory_fd)
            finally:os.close(directory_fd)
        finally:Path(tmp).unlink(missing_ok=True)

    def maintenance_owner(request,value):
        return hmac.compare_digest(digest(request.cookies.get(COOKIE,"")),value.get("owner","")) and admin_session(request)

    @contextmanager
    def db():
        con = sqlite3.connect(data / "core.sqlite3", timeout=10)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    def offline_request():
        if not offline_request_path.exists():return {"stage":"idle"}
        return json.loads(offline_request_path.read_text())

    def save_offline_request(value):
        tmp=offline_request_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(value))
        os.replace(tmp,offline_request_path)

    def offline_active():
        return offline_request().get("stage") in {"maps","routes","prepare","activate"}

    def route_estimate_ready(r,token):
        e=r.get("pack_storage_estimate") or r.get("storage_estimate") or {}
        return (r.get("pack_token")==token or r.get("estimate_token")==token) and r["state"] in {"estimated","pack-estimated"} and e.get("graph_min_fits") and (e.get("pilot_fits") if r["state"]=="pack-estimated" else e.get("fits"))

    def launch_offline_routes(token):
        r=routing_data.status()
        if not route_estimate_ready(r,token):raise ValueError("Navigation estimate or available storage changed")
        if r["state"]=="pack-estimated":routing_data.download_pack(token)
        else:routing_data.download(token)

    def offline_worker(action):
        code,jobs=call("/jobs")
        if code!=200 or not isinstance(jobs,list) or any(j.get("module")=="routing" and j.get("state") in {"queued","running"} for j in jobs):
            raise ValueError("Navigation application has an active operation")
        code,result=call("/jobs",{"module":"routing","action":action})
        if code!=202 or type(result.get("id")) is not int:raise ValueError("Could not start navigation preparation")
        return result["id"]

    def advance_offline_request():
        job=offline_request()
        stage=job.get("stage")
        if stage not in {"maps","routes","prepare","activate"}:return
        try:
            if maintenance() is not None:raise ValueError("Maintenance started; review the remaining download again")
            with content_admission(data):
                if stage=="maps":
                    r=maps.status()
                    if r.get("pack_token")!=job["map_token"]:raise ValueError("Map operation changed")
                    if r["state"] in {"estimating","downloading","verifying"}:return
                    if r["state"]!="pack-complete":raise ValueError("Maps did not finish; retained maps are safe")
                    if not job.get("route_token"):
                        save_offline_request({**job,"stage":"complete","detail":"Maps downloaded and verified"});return
                    launch_offline_routes(job["route_token"])
                    save_offline_request({**job,"stage":"routes","detail":"Downloading navigation data"});return
                r=routing_data.status()
                if job["route_token"] not in (r.get("estimate_token"),r.get("pack_token")):raise ValueError("Navigation operation changed")
                if stage=="routes":
                    if r["state"] in {"estimating","downloading","verifying"}:return
                    if r.get("prebuilt"):
                        target=r.get("hosted_slot")
                        if (r["state"]!="complete" or target not in ("tiles","tiles-next") or
                            not any(p.get("prebuilt") and p["slot"]==target for p in r["verified_graph_sources"])):
                            raise ValueError("Prebuilt routes could not be verified")
                        if r["selected_slot"]==target:
                            action="install"
                        else:
                            action="activate-graph" if target=="tiles-next" else "rollback-graph"
                        worker_id=offline_worker(action)
                        save_offline_request({**job,"stage":"activate","worker_id":worker_id,"target":target,
                                              "prebuilt":True,"detail":"Starting prebuilt directions"})
                        return
                    if r["state"]!="complete" or not r.get("verified_dataset"):raise ValueError("Navigation download did not finish")
                    target={"region.osm.pbf":"tiles","incoming.osm.pbf":"tiles-next"}.get(r.get("slot"))
                    if target is None:raise ValueError("Navigation source unavailable")
                    if r.get("graph_ready"):
                        action="prepare-graph"
                        if target==r["selected_slot"]:raise ValueError("Navigation selection changed")
                    else:
                        if target!="tiles" or r["selected_slot"]!="tiles":raise ValueError("Existing navigation needs attention before preparation")
                        action="install"
                    worker_id=offline_worker(action)
                    save_offline_request({**job,"stage":"prepare","worker_id":worker_id,"target":target,"detail":"Preparing offline directions"});return
                code,jobs=call("/jobs")
                if code!=200 or not isinstance(jobs,list):raise ValueError("Navigation preparation status unavailable")
                worker=next((j for j in jobs if j.get("id")==job["worker_id"] and j.get("module")=="routing"),None)
                if not worker:raise ValueError("Navigation preparation status unavailable")
                if worker["state"] in {"queued","running"}:return
                if worker["state"]!="succeeded":
                    # Only fixed, reviewed routing admission reasons cross
                    # into the guided download summary; native logs stay in Jobs.
                    reasons={
                        "Routing memory limits could not be verified.",
                        "Not enough available memory. Close other workloads or choose a smaller area.",
                        "Routing source changed. Review the area and retry.",
                        "This area exceeds the tested routing memory range. Choose a smaller area.",
                        "Routing exceeded its memory budget. Choose a smaller area.",
                        "Routing source could not be inspected. Review the downloaded data.",
                    }
                    reason=worker.get("stage")
                    if stage=="prepare" and reason in reasons:
                        raise ValueError(reason+" Existing data retained.")
                    raise ValueError("Navigation preparation did not finish; existing data retained")
                # Read graph proof after the worker reports success, not before.
                r=routing_data.status()
                if job["route_token"] not in (r.get("estimate_token"),r.get("pack_token")):raise ValueError("Navigation operation changed")
                proof=next((p for p in r.get("verified_graph_sources",[]) if p.get("slot")==job["target"] and (p.get("prebuilt") if job.get("prebuilt") else p.get("source_slot")==r.get("slot"))),None)
                if not proof:raise ValueError("Prepared navigation could not be verified")
                if stage=="prepare" and r["selected_slot"]!=job["target"]:
                    worker_id=offline_worker("activate-graph" if job["target"]=="tiles-next" else "rollback-graph")
                    save_offline_request({**job,"stage":"activate","worker_id":worker_id,"detail":"Starting offline directions"});return
                if r["selected_slot"]!=job["target"] or not r.get("graph_ready"):raise ValueError("Navigation activation could not be verified")
                save_offline_request({**job,"stage":"complete","detail":"Offline navigation prepared and started"})
        except (OSError,ValueError,KeyError,TypeError,WorkerUnavailable) as exc:
            save_offline_request({**job,"stage":"failed","detail":str(exc)[:240]})

    async def schedule_loop(stop):
        # Only the existing single-process portal admits managed work.
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(),timeout=SCHEDULE_INTERVAL)
                break
            except asyncio.TimeoutError:
                pass
            async with mutation_lock:
                try:
                    await asyncio.to_thread(advance_offline_request)
                except (OSError,ValueError,TypeError,KeyError):
                    pass
                try:
                    if maintenance() is None and not offline_active():
                        await asyncio.to_thread(schedules.tick,call,maintenance_idle)
                except (HTTPException,WorkerUnavailable,OSError,ValueError,TypeError,KeyError,sqlite3.Error):
                    # Fail closed; never schedule on a corrupt file or busy host.
                    pass
                try:
                    if maintenance() is None and not offline_active():
                        await asyncio.to_thread(auto_updates.tick,db,call,maintenance_idle)
                except (HTTPException,WorkerUnavailable,OSError,ValueError,TypeError,KeyError,sqlite3.Error):
                    pass
                try:
                    if maintenance() is None:
                        await asyncio.to_thread(marketplace.scheduled_refresh,db,also_refresh=marketplace_content.refresh)
                except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):
                    pass
                try:
                    if maintenance() is None:
                        await asyncio.to_thread(geographic_index.scheduled_refresh,db)
                except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):
                    pass

    @asynccontextmanager
    async def lifespan(_):
        data.mkdir(parents=True, exist_ok=True)
        with db() as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS admin (
                    id INTEGER PRIMARY KEY CHECK(id=1), username TEXT NOT NULL,
                    salt TEXT NOT NULL, password_hash TEXT NOT NULL, server_name TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY, expires INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS first_run (
                    id INTEGER PRIMARY KEY CHECK(id=1), token TEXT NOT NULL,
                    selection TEXT, result TEXT);
                CREATE TABLE IF NOT EXISTS ui_themes (id TEXT PRIMARY KEY, package TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS ui_appearance (id INTEGER PRIMARY KEY CHECK(id=1), theme TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS marketplace_cache (id INTEGER PRIMARY KEY CHECK(id=1), commit_sha TEXT NOT NULL, refreshed_at TEXT NOT NULL, index_json TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS geographic_boundaries (id INTEGER PRIMARY KEY CHECK(id=1), geometry_json TEXT NOT NULL, etag TEXT, modified TEXT, checked_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS geographic_index (id INTEGER PRIMARY KEY CHECK(id=1), rows_json TEXT NOT NULL, etag TEXT, modified TEXT, checked_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS geographic_refresh (id INTEGER PRIMARY KEY CHECK(id=1), next_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS marketplace_content_cache (id INTEGER PRIMARY KEY CHECK(id=1), commit_sha TEXT NOT NULL, refreshed_at TEXT NOT NULL, index_json TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS marketplace_collection_cache (id INTEGER PRIMARY KEY CHECK(id=1), commit_sha TEXT NOT NULL, refreshed_at TEXT NOT NULL, index_json TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS marketplace_refresh_policy (id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL CHECK(enabled IN (0,1)), next_at TEXT);
                CREATE TABLE IF NOT EXISTS marketplace_theme_receipts (id TEXT PRIMARY KEY, version TEXT NOT NULL, artifact_sha256 TEXT NOT NULL, package_sha256 TEXT NOT NULL, commit_sha TEXT NOT NULL);
            """)
            auto_updates.init(con)
            con.execute("INSERT OR IGNORE INTO first_run(id,token) VALUES (1,?)", (secrets.token_hex(24),))
        if not (recovery_core_only or recovery_offline):
            # Local release seed only; no provider request in startup.
            geographic_index.seed_bundled(db)
        households.init()
        inventory.init()
        downloads.start()
        plans.init()
        comms.init()
        maps.start()
        routing_data.start()
        if offline_active():
            save_offline_request({**offline_request(),"stage":"failed","detail":"Interrupted by restart; completed content is retained"})
        stop_schedules=asyncio.Event()
        scheduler=None if recovery_core_only or recovery_offline else asyncio.create_task(schedule_loop(stop_schedules))
        try:
            yield
        finally:
            stop_schedules.set()
            if scheduler is not None:await scheduler
            places.close()
            routing_data.close()
            maps.close()
            downloads.close()

    api = FastAPI(title="AfterGrid", version=APP_VERSION, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)

    api.mount("/map-assets", StaticFiles(directory=ROOT / "map-assets", check_dir=False), name="map-assets")

    @api.middleware("http")
    async def security(request, call_next):
        path=request.url.path
        lifecycle=bool(re.fullmatch(r"/api/admin/modules/[a-z][a-z0-9-]{0,39}/(?:start|stop|restart|uninstall|share|unshare)",path))
        backup_post=bool(re.fullmatch(r"/api/admin/(?:backups/(?:core|worker)/(?:snapshot|verify-snapshot)|backups/content/[a-z][a-z0-9-]{0,39}/(?:snapshot|verify)|backups/recovery-manifest|modules/[a-z][a-z0-9-]{0,39}/(?:snapshot|verify-snapshot))",path))
        safe_posts={"/api/login","/api/logout","/api/maps/route","/api/admin/kopia/credentials","/api/admin/meshmonitor/credentials"}
        restricted=(recovery_core_only or recovery_offline)
        denied=(request.method not in {"GET","HEAD","OPTIONS"} and
                path not in ({"/api/login","/api/logout"} if recovery_core_only else safe_posts) and
                not (recovery_offline and not recovery_core_only and (lifecycle or backup_post)))
        if restricted and (denied or path=="/api/admin/content/catalog"):
            response=JSONResponse({"detail":"Recovery mode: this operation is disabled"},status_code=409)
        elif request.method not in {"GET","HEAD","OPTIONS"}:
            # The supported deployment runs one Uvicorn process. Serialize
            # mutation admission and completion with begin/seal/release.
            async with mutation_lock:
                try:active=maintenance()
                except (OSError,ValueError,TypeError):
                    active={"phase":"invalid"}
                controls={"/api/admin/recovery-maintenance/begin","/api/admin/recovery-maintenance/seal","/api/admin/recovery-maintenance/release","/api/admin/core-update/claim","/api/admin/core-update/apply"}
                auth=path in {"/api/login","/api/logout"}
                permitted=not active or auth or path in controls
                offline_conflict=permitted and offline_active() and (path.startswith("/api/admin/maps/") or path.startswith("/api/admin/routing-data/") or path in {"/api/admin/geography/routing-estimate","/api/admin/geography/routing-pack-estimate"} or path.startswith("/api/admin/modules/routing/"))
                if offline_conflict:permitted=False
                if active and active.get("phase")=="capturing" and (backup_post or (path=="/api/admin/backups/protected-snapshot" and not restricted)):
                    permitted=maintenance_owner(request,active)
                if active and active.get("phase") in {"updating","invalid"}:
                    # No login/logout or release during a host-owned update hold.
                    # Only the host updater may reconcile the persistent marker.
                    permitted=False
                if not permitted:
                    response=JSONResponse({"detail":"Offline download active; operation disabled" if offline_conflict else "Recovery maintenance active; operation disabled"},status_code=409)
                else:
                    response=await call_next(request)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = ("default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; worker-src blob:; child-src blob:; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; connect-src 'self'" if request.url.path == "/maps" else "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        return response

    def same_origin(request):
        expected = configured_origin or f"{request.url.scheme}://{request.headers.get('host', '')}"
        if request.headers.get("origin") != expected:
            raise HTTPException(403, "Same-origin request required")

    def rate_limit():
        # Bounded global throttle for a small trusted-LAN appliance.
        now = time.monotonic()
        with lock:
            while attempts and attempts[0] <= now - 60:
                attempts.popleft()
            if len(attempts) >= 8:
                raise HTTPException(429, "Too many attempts; try again in a minute")
            attempts.append(now)

    def admin_session(request):
        token = request.cookies.get(COOKIE, "")
        if not token or len(token) > 128:
            return False
        with db() as con:
            return con.execute("SELECT 1 FROM sessions WHERE token_hash=? AND expires>?",
                               (digest(token), int(time.time()))).fetchone() is not None

    def issue_session(response, con):
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        con.execute("DELETE FROM sessions WHERE expires<=?", (now,))
        con.execute("INSERT INTO sessions VALUES (?,?)", (digest(token), now+TTL))
        response.set_cookie(COOKIE, token, httponly=True, samesite="strict",
                            secure=secure_cookie, max_age=TTL, path="/")

    @api.get("/")
    def index():
        return FileResponse(ROOT / "index.html")

    @api.get("/help")
    def help_page():
        return FileResponse(ROOT / "help.html")

    @api.get("/help.js")
    def help_script():
        return FileResponse(ROOT / "help.js", media_type="text/javascript")

    @api.get("/style.css")
    def style():
        return FileResponse(ROOT / "style.css", media_type="text/css")

    @api.get("/theme.css")
    def theme_stylesheet():
        return FileResponse(ROOT / "theme.css", media_type="text/css")

    @api.get("/appearance.js")
    def appearance_script():
        return FileResponse(ROOT / "appearance.js", media_type="text/javascript")

    @api.get("/themes")
    def theme_page():
        return FileResponse(ROOT / "themes.html")

    @api.get("/theme-manager.js")
    def theme_manager_script():
        return FileResponse(ROOT / "theme-manager.js", media_type="text/javascript")

    @api.get("/portable")
    def portable_page():
        return FileResponse(ROOT / "portable.html")

    @api.get("/portable.js")
    def portable_script():
        return FileResponse(ROOT / "portable.js",media_type="text/javascript")

    def portable_ready():
        try:
            code,modules=call("/modules")
            return code==200 and any(x.get("id")=="kiwix" and x.get("status")=="running" and x.get("dependencies")==[] for x in modules)
        except (WorkerUnavailable,ValueError,TypeError,AttributeError):
            return False

    @api.get("/api/admin/portable")
    def portable_status(request: Request):
        require_admin(request)
        try:
            with db() as con:available=portable_local.available(con,downloads)
            return {"available":available,"staged":portable_staging.status(data)}
        except (OSError,ValueError,sqlite3.Error,ET.ParseError):
            raise HTTPException(409,"Portable resource storage unavailable") from None

    class PortableExport(BaseModel):
        choices: list[dict[str,str]] = Field(min_length=1,max_length=16)
        confirmed: bool = Field(strict=True)

    @api.post("/api/admin/portable/export")
    def portable_export(payload: PortableExport,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed:raise HTTPException(400,"Confirm redistribution rights")
        try:
            with content_admission(data),db() as con:
                with portable_local.library_lock(downloads):
                    sources=portable_local.sources(con,downloads,payload.choices)
                    expected=sum(x["size_bytes"] for x,_ in sources)+portable_packages.INDEX_LIMIT+65536
                    with portable_staging.stage(data,"export",expected) as out:
                        portable_packages.write_archive(out,sources,api.version,redistribution_confirmed=True)
            return {"size_bytes":portable_staging.size(portable_staging.slot(data,"export"))}
        except (OSError,ValueError,sqlite3.Error,ET.ParseError) as exc:
            raise HTTPException(409,"Export refused: "+str(exc)[:160]) from None

    @api.get("/api/admin/portable/download")
    def portable_download(request: Request):
        require_admin(request)
        try:stream,size=portable_staging.open_export(data)
        except (ValueError,OSError):raise HTTPException(404,"No prepared export") from None
        def blocks():
            try:
                while chunk:=stream.read(portable_packages.BLOCK):yield chunk
            finally:stream.close()
        return StreamingResponse(blocks(),media_type="application/zip",background=BackgroundTask(stream.close),
            headers={"Content-Disposition":'attachment; filename="aftergrid-resources.zip"',"Content-Length":str(size)})

    @api.post("/api/admin/portable/upload")
    async def portable_upload(request: Request):
        require_admin(request)
        same_origin(request)
        try:
            expected=int(request.headers.get("content-length","0"))
            received=0
            with portable_staging.stage(data,"import",expected) as out:
                async for chunk in request.stream():
                    received+=len(chunk)
                    if received>expected:raise ValueError("Transfer exceeds declared size")
                    out.write(chunk)
                if received!=expected:raise ValueError("Transfer incomplete")
            return {"size_bytes":received}
        except (ValueError,OSError) as exc:
            raise HTTPException(400,"Upload refused: "+str(exc)[:160]) from None

    @api.get("/api/admin/portable/review")
    def portable_review(request: Request):
        require_admin(request)
        try:
            with content_admission(data),db() as con,portable_packages.verified_archive(portable_staging.slot(data,"import"),api.version) as pack:
                return portable_local.review(con,downloads,pack,reader_ready=portable_ready())
        except (ValueError,OSError,sqlite3.Error,ET.ParseError):
            raise HTTPException(409,"Package or local storage could not be verified; inspect resources or clear upload") from None

    class PortableImport(BaseModel):
        fingerprint: str = Field(min_length=64,max_length=64)
        confirmed: bool = Field(strict=True)

    @api.post("/api/admin/portable/import")
    def portable_import(payload: PortableImport,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data),db() as con,portable_packages.verified_archive(portable_staging.slot(data,"import"),api.version) as pack:
                con.execute("BEGIN IMMEDIATE")
                return portable_local.import_local(con,downloads,pack,reader_ready=portable_ready(),
                    fingerprint=payload.fingerprint,confirmed=payload.confirmed)
        except (ValueError,OSError,sqlite3.Error,ET.ParseError,RuntimeError,subprocess.SubprocessError) as exc:
            raise HTTPException(409,"Import not completed; existing resources preserved. Review before retrying.") from None

    @api.post("/api/admin/portable/clear/{kind}")
    def portable_clear(kind: str,request: Request):
        require_admin(request)
        same_origin(request)
        try:portable_staging.clear(data,kind)
        except (ValueError,OSError):raise HTTPException(409,"Cannot clear staged transfer") from None
        return {"cleared":kind}

    def reader_transfer_call(path,payload=None):
        try:
            code,value=call(path,payload)
            if code not in (200,202):
                raise HTTPException(code if code in (400,404,409,503) else 503,"Reader transfer unavailable or refused")
            return value
        except WorkerUnavailable:raise HTTPException(503,"Reader transfer worker unavailable") from None

    @api.get("/api/admin/portable-reader")
    def reader_transfer_status(request: Request):
        require_admin(request)
        return reader_transfer_call("/portable-reader")

    class ReaderTransferAction(BaseModel):
        action: str
        confirmed: bool = Field(strict=True)

    @api.post("/api/admin/portable-reader/jobs",status_code=202)
    def reader_transfer_action(payload: ReaderTransferAction,request: Request):
        require_admin(request)
        same_origin(request)
        if payload.action not in ("export","import") or not payload.confirmed:
            raise HTTPException(400,"Confirm the selected Kiwix transfer")
        return reader_transfer_call("/portable-reader/jobs",{"action":payload.action,"confirmed":True})

    @api.post("/api/admin/portable-reader/upload")
    async def reader_transfer_upload(request: Request):
        require_admin(request)
        same_origin(request)
        try:
            expected=int(request.headers.get("content-length","0"))
            if not 0<expected<=READER_LIMIT:raise ValueError("Invalid reader package size")
            if shutil.disk_usage(data).free<expected+512*1024**2:
                raise ValueError("Insufficient temporary upload storage")
            received=0
            # Anonymous private temporary file on the persistent data disk, not
            # the core's small tmpfs. No browser filename is used.
            with tempfile.TemporaryFile(dir=data) as source:
                async for chunk in request.stream():
                    received+=len(chunk)
                    if received>expected:raise ValueError("Transfer exceeds declared size")
                    source.write(chunk)
                if received!=expected:raise ValueError("Incomplete reader transfer")
                source.seek(0)
                code,value=await asyncio.to_thread(upload_reader,source,expected)
                if code!=200:raise HTTPException(409,"Reader upload refused; check storage and active jobs")
                return value
        except (ValueError,OSError):raise HTTPException(400,"Reader upload invalid or insufficient storage") from None
        except WorkerUnavailable:raise HTTPException(503,"Reader transfer worker unavailable") from None

    @api.get("/api/admin/portable-reader/download")
    def reader_transfer_download(request: Request):
        require_admin(request)
        try:code,conn,response,length=download_reader()
        except WorkerUnavailable:raise HTTPException(503,"Reader transfer worker unavailable") from None
        if code!=200:raise HTTPException(404,"No prepared reader package")
        def close():
            try:response.close()
            finally:conn.close()
        def blocks():
            try:
                while chunk:=response.read(1024*1024):yield chunk
            finally:close()
        return StreamingResponse(blocks(),media_type="application/zip",background=BackgroundTask(close),
            headers={"Content-Disposition":'attachment; filename="aftergrid-kiwix-reader.zip"',"Content-Length":str(length)})

    @api.post("/api/admin/portable-reader/clear/{kind}")
    def reader_transfer_clear(kind: str,request: Request):
        require_admin(request)
        same_origin(request)
        if kind not in ("import","export"):raise HTTPException(400,"Unknown reader transfer")
        return reader_transfer_call("/portable-reader/clear/"+kind,{})

    @api.get("/contribute")
    def contributor_page():
        return FileResponse(ROOT / "contribute.html")

    @api.get("/contributor.js")
    def contributor_script():
        return FileResponse(ROOT / "contributor.js",media_type="text/javascript")

    @api.post("/api/admin/marketplace/contributor/validate")
    async def contributor_validate(request: Request):
        require_admin(request)
        same_origin(request)
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>contributor.LIMIT:
                raise HTTPException(413,"Draft exceeds 16 KiB")
            raw.extend(chunk)
        try:
            payload=marketplace.parse(bytes(raw),contributor.LIMIT)
            if not isinstance(payload,dict):raise ValueError("Invalid contributor draft")
            with db() as con:
                content=marketplace_content.cached(con)
                if payload.get("type")=="content":
                    return contributor.content_draft(payload,content["index"] if content else None)
                marketplace.fields(payload,"type metadata choices")
                if payload["type"]!="collection":raise ValueError("Unsupported contributor draft")
                themes=marketplace.cached(con)
                collections=marketplace_collections.cached(con)
                if not themes or not content:raise ValueError("Refresh Marketplace resource catalogs first")
                return contributor.collection_draft(payload["metadata"],payload["choices"],themes["index"],content["index"],collections["index"] if collections else None)
        except (ValueError,TypeError,KeyError,RecursionError,sqlite3.Error) as exc:
            raise HTTPException(400,"Invalid draft: "+str(exc)[:180]) from None

    @api.get("/marketplace-refresh.js")
    def marketplace_refresh_script():
        return FileResponse(ROOT / "marketplace-refresh.js", media_type="text/javascript")

    @api.get("/marketplace.js")
    def marketplace_script():
        return FileResponse(ROOT / "marketplace.js", media_type="text/javascript")

    class MarketplaceThemeSelection(BaseModel):
        id: str = Field(min_length=1,max_length=64)
        version: str = Field(min_length=1,max_length=20)
        sha256: str = Field(min_length=64,max_length=64)

    @api.post("/api/admin/marketplace/themes/preview")
    def marketplace_theme_preview(payload: MarketplaceThemeSelection, request: Request):
        require_admin(request)
        same_origin(request)
        try:
            commit,index = marketplace.retrieve()
            entry = marketplace.select_theme(index,payload.id,payload.version,payload.sha256,api.version)
            with db() as con:
                previous = marketplace.cached(con)
                marketplace.transition(previous["index"] if previous else None,index)
            package = marketplace.download_theme(commit,entry)
            # Read only: no receipt, installed theme, preference or catalog write.
            return {"theme":package["theme"],"version":package["version"]}
        except marketplace.SelectionChanged as exc:
            raise HTTPException(409,str(exc)) from None
        except (ValueError,OSError,sqlite3.Error):
            raise HTTPException(502,"Theme preview could not be verified") from None

    @api.post("/api/admin/marketplace/themes/install", status_code=201)
    def marketplace_theme_install(payload: MarketplaceThemeSelection, request: Request):
        require_admin(request)
        same_origin(request)
        try:
            commit,index = marketplace.retrieve()
            entry = marketplace.select_theme(index,payload.id,payload.version,payload.sha256,api.version)
            with db() as con:
                previous = marketplace.cached(con)
                marketplace.transition(previous["index"] if previous else None,index)
            package = marketplace.download_theme(commit,entry)
            with db() as con:
                con.execute("BEGIN IMMEDIATE")
                return marketplace.install_theme(con,commit,index,entry,package)
        except marketplace.SelectionChanged as exc:
            raise HTTPException(409,str(exc)) from None
        except (ValueError,OSError,sqlite3.Error):
            raise HTTPException(502,"Theme verification or download failed; existing themes were kept") from None

    class MarketplaceRefreshSelection(BaseModel):
        enabled: bool = Field(strict=True)

    @api.get("/api/admin/marketplace/refresh-policy")
    def marketplace_refresh_policy(request: Request):
        require_admin(request)
        with db() as con:
            return marketplace.refresh_policy(con)

    @api.post("/api/admin/marketplace/refresh-policy")
    def marketplace_set_refresh_policy(payload: MarketplaceRefreshSelection, request: Request):
        require_admin(request)
        same_origin(request)
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            return marketplace.configure_refresh(con,payload.enabled)

    @api.get("/api/admin/marketplace/content")
    def marketplace_content_status(request: Request):
        require_admin(request)
        try:
            with db() as con:
                value=marketplace_content.cached(con)
        except (ValueError,OSError,sqlite3.Error):
            return {"cached":None,"status":"invalid","refresh_allowed":False}
        return {"cached":value,"status":"cached" if value else "empty",
                "refresh_allowed":not (recovery_core_only or recovery_offline)}

    @api.post("/api/admin/marketplace/content/refresh")
    def marketplace_content_refresh(request: Request):
        require_admin(request)
        same_origin(request)
        try:
            value=marketplace_content.refresh(db)
        except (ValueError,OSError,sqlite3.Error):
            raise HTTPException(502,"Content catalog refresh failed; saved listings kept if available") from None
        return {"cached":value,"status":"refreshed","refresh_allowed":True}

    class MarketplaceContentSelection(BaseModel):
        id: str = Field(min_length=1,max_length=64)
        version: str = Field(min_length=1,max_length=20)
        sha256: str = Field(min_length=64,max_length=64)
        confirmed: bool = Field(strict=True)

    @api.post("/api/admin/marketplace/content/estimate",status_code=202)
    def marketplace_content_estimate(payload: MarketplaceContentSelection,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed:
            raise HTTPException(400,"Confirm the selected regional estimate")
        try:
            with db() as con:previous=marketplace_content.cached(con)
            commit,index=marketplace_content.retrieve(previous)
            marketplace_content.c.transition(previous["index"] if previous else None,index)
            entry=marketplace_content.select(index,payload.id,payload.version,payload.sha256,api.version)
            a=entry["manifest"]["acquisition"]
            if a["kind"] not in ("protomaps-extract","geofabrik-routing"):
                raise marketplace.SelectionChanged("Choose a regional preset")
        except marketplace.SelectionChanged as exc:
            raise HTTPException(409,str(exc)) from None
        except (ValueError,OSError,sqlite3.Error):
            raise HTTPException(502,"Could not verify the current regional listing") from None
        try:
            with db() as con:
                con.execute("BEGIN IMMEDIATE")
                marketplace_content.store(con,commit,index)
            with content_admission(data):
                if a["kind"]=="protomaps-extract":
                    maps.estimate(a["build"],a["bbox"],a["zoom"])
                    destination="maps"
                else:
                    routing_data.estimate(a["region"])
                    destination="routing"
        except (ValueError,OSError,sqlite3.Error) as exc:
            raise HTTPException(409,str(exc) if isinstance(exc,ValueError) else "Regional storage unavailable") from None
        return {"queued":True,"destination":destination}

    @api.post("/api/admin/marketplace/content/acquire",status_code=202)
    def marketplace_content_acquire(payload: MarketplaceContentSelection,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed:
            raise HTTPException(400,"Confirm the selected content download")
        try:
            with db() as con:previous=marketplace_content.cached(con)
            commit,index=marketplace_content.retrieve(previous)
            marketplace_content.c.transition(previous["index"] if previous else None,index)
            entry=marketplace_content.select(index,payload.id,payload.version,payload.sha256,api.version)
            a=entry["manifest"]["acquisition"]
            if a["kind"]!="kiwix-zim":
                raise marketplace.SelectionChanged("Use the native regional estimate and download workflow for map and routing presets")
        except marketplace.SelectionChanged as exc:
            raise HTTPException(409,str(exc)) from None
        except (ValueError,OSError,sqlite3.Error):
            raise HTTPException(502,"Could not verify the current content listing") from None
        try:
            code,rows=call("/modules")
            if code!=200 or not isinstance(rows,list) or not any(isinstance(row,dict) and row.get("id")=="kiwix" and row.get("status")=="running" for row in rows):
                raise HTTPException(409,"Install and start Kiwix first")
        except WorkerUnavailable:
            raise HTTPException(409,"Kiwix status unavailable; start Kiwix first") from None
        expected=(a["size_bytes"],a["sha256"])
        try:
            if zim_metadata(a["key"])!=expected:
                raise marketplace.SelectionChanged("Official archive size or checksum changed; select an updated listing")
        except marketplace.SelectionChanged as exc:
            raise HTTPException(409,str(exc)) from None
        except (ValueError,OSError,ET.ParseError):
            raise HTTPException(502,"Official Kiwix metadata could not be verified") from None
        try:
            with db() as con:
                con.execute("BEGIN IMMEDIATE")
                marketplace_content.store(con,commit,index)
            with content_admission(data):
                downloads.enqueue(a["key"],expected=expected)
        except (ValueError,OSError,sqlite3.Error) as exc:
            raise HTTPException(409,str(exc) if isinstance(exc,ValueError) else "Content storage or queue unavailable") from None
        return {"queued":True,"key":a["key"]}

    @api.get("/api/admin/marketplace/collections")
    def marketplace_collection_status(request: Request):
        require_admin(request)
        try:
            with db() as con:value=marketplace_collections.cached(con)
        except (ValueError,OSError,sqlite3.Error):
            return {"cached":None,"status":"invalid","refresh_allowed":False}
        return {"cached":value,"status":"cached" if value else "empty",
                "refresh_allowed":not (recovery_core_only or recovery_offline)}

    @api.post("/api/admin/marketplace/collections/refresh")
    def marketplace_collection_refresh(request: Request):
        require_admin(request)
        same_origin(request)
        try:
            marketplace_collections.fresh_indexes(db)
            with db() as con:value=marketplace_collections.cached(con)
        except (ValueError,OSError,sqlite3.Error,marketplace.TransportError):
            raise HTTPException(502,"Collection refresh failed; saved catalogs kept if available") from None
        return {"cached":value,"status":"refreshed","refresh_allowed":True}

    def collection_plan(con,ident,release,checksum,optional):
        plan=marketplace_collections.review(con,ident,release,checksum,api.version,optional)
        themes=marketplace.cached(con)["index"]
        content=marketplace_content.cached(con)["index"]
        entries=marketplace_collections.selected_entries(plan,themes,content)
        if recovery_core_only or recovery_offline:
            return {**plan,"action":None,"reason":"Recovery mode: installation disabled"},entries
        modules=[];jobs=[]
        if plan["modules"]:
            try:
                code,modules=call("/modules")
                job_code,jobs=call("/jobs")
                if code!=200 or job_code!=200 or not isinstance(modules,list) or not isinstance(jobs,list):
                    raise ValueError("Application status unavailable")
            except (WorkerUnavailable,ValueError):
                return {**plan,"action":None,"reason":"Application status unavailable"},entries
        return marketplace_collections.operational_review(con,plan,entries,downloads,modules,jobs),entries

    @api.get("/api/admin/marketplace/collections/review")
    def marketplace_collection_review(request: Request,id: str,version: str,sha256: str,optional: str=""):
        require_admin(request)
        if len(id)>64 or len(version)>20 or len(sha256)!=64 or len(optional)>1040:
            raise HTTPException(400,"Invalid collection selection")
        try:
            with db() as con:
                return collection_plan(con,id,version,sha256,optional.split(",") if optional else [])[0]
        except (ValueError,OSError,sqlite3.Error):
            raise HTTPException(409,"Collection or resource listing changed or unavailable; refresh and review it") from None

    class CollectionSelection(BaseModel):
        id: str = Field(min_length=1,max_length=64)
        version: str = Field(min_length=1,max_length=20)
        sha256: str = Field(min_length=64,max_length=64)
        optional: list[str] = Field(default_factory=list,max_length=16)
        fingerprint: str = Field(min_length=64,max_length=64)
        confirmed: bool = Field(strict=True)

    @api.post("/api/admin/marketplace/collections/install",status_code=202)
    def marketplace_collection_install(payload: CollectionSelection,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed:raise HTTPException(400,"Confirm the reviewed collection")
        try:
            marketplace.match(payload.fingerprint,marketplace.SHA)
            if any(len(x)>64 for x in payload.optional):raise ValueError("Invalid optional selection")
            with db() as con:
                plan,_=collection_plan(con,payload.id,payload.version,payload.sha256,payload.optional)
            if plan.get("action") is None or plan["fingerprint"]!=payload.fingerprint:
                raise marketplace.SelectionChanged("Collection or local state changed; review again")
            commit,_,themes,content=marketplace_collections.fresh_indexes(db)
            with db() as con:
                current,entries=collection_plan(con,payload.id,payload.version,payload.sha256,payload.optional)
            if current["fingerprint"]!=payload.fingerprint or current.get("action")!=plan["action"]:
                raise marketplace.SelectionChanged("Current catalog or local state changed; review again")
            action=current["action"]
            archives=[]
            packages=[]
            for item,entry in zip(current["items"],entries):
                manifest=entry["manifest"]
                if manifest["type"]=="theme":
                    if item["state"]=="not installed" and action=="install resources":
                        packages.append((entry,marketplace.download_theme(commit,entry)))
                else:
                    a=manifest["acquisition"]
                    if item["state"] not in ("recorded complete","in progress") and zim_metadata(a["key"])!=(a["size_bytes"],a["sha256"]):
                        raise marketplace.SelectionChanged("Official archive identity changed")
                    archives.append((a["key"],a["size_bytes"],a["sha256"]))
            if action in ("install prerequisite","start prerequisite"):
                # Existing lifecycle queue, no custom collection scheduler.
                # Explicitly review again after native readiness is confirmed.
                with content_admission(data):
                    code,result=call("/jobs",{"module":"kiwix","action":"install" if action=="install prerequisite" else "start"})
                if code!=202:raise marketplace.SelectionChanged("Kiwix operation unavailable; inspect Applications")
                return {"phase":"prerequisite","job":result,"message":"Kiwix job queued; review the collection after Kiwix is ready"}
            with content_admission(data):
                # Validate theme imports before committing; native queue admission
                # has its own transaction. If a later local write fails, retain
                # already queued resources and let the administrator review again.
                with db() as con:
                    con.execute("BEGIN IMMEDIATE")
                    for entry,package in packages:
                        if marketplace_collections.theme_state(con,entry)!="not installed":
                            raise marketplace.SelectionChanged("Local theme changed; review again")
                        marketplace.install_theme(con,commit,themes,entry,package)
                    batch=downloads.reviewed_batch(archives,enqueue=True) if archives else {"queued":[]}
            return {"phase":"resources","queued":batch["queued"],"themes":[e["manifest"]["id"] for e,_ in packages],
                    "message":"Selected resources queued or already present; follow Downloads"}
        except marketplace.SelectionChanged as exc:
            raise HTTPException(409,str(exc)) from None
        except WorkerUnavailable:
            raise HTTPException(503,"Kiwix job outcome unconfirmed; inspect Applications before retrying") from None
        except (ValueError,OSError,sqlite3.Error,ET.ParseError,marketplace.TransportError):
            raise HTTPException(409,"Collection could not be admitted; existing resources kept. Review again before retrying.") from None

    @api.get("/api/admin/marketplace")
    def marketplace_status(request: Request):
        require_admin(request)
        try:
            with db() as con:
                value = marketplace.cached(con)
        except (ValueError, OSError, sqlite3.Error):
            return {"cached": None, "status": "invalid", "refresh_allowed": False}
        return {"cached": value, "status": "cached" if value else "empty",
                "refresh_allowed": not (recovery_core_only or recovery_offline)}

    @api.post("/api/admin/marketplace/refresh")
    def marketplace_refresh(request: Request):
        require_admin(request)
        same_origin(request)
        try:
            commit, index = marketplace.retrieve()
            with db() as con:
                con.execute("BEGIN IMMEDIATE")
                value = marketplace.store(con, commit, index)
        except (ValueError, OSError, sqlite3.Error):
            raise HTTPException(502, "Marketplace refresh failed; previous catalog kept if available") from None
        return {"cached": value, "status": "refreshed", "refresh_allowed": True}

    @api.get("/api/themes")
    def theme_catalog():
        with db() as con:
            items = ui_themes.packages(con)
            return {"packages":items,"default":ui_themes.default_theme(con,items)}

    @api.get("/api/themes/template/{ident}")
    def theme_template(ident: str):
        if ident not in ui_themes.BUILTINS:
            raise HTTPException(404,"Unknown built-in theme")
        p=json.loads((ROOT / "theme-templates.json").read_text(encoding="utf-8"))[ident]
        return ui_themes.validate(p)

    @api.get("/custom-themes.css")
    def custom_theme_stylesheet():
        with db() as con:
            return Response(ui_themes.stylesheet(ui_themes.packages(con)),media_type="text/css")

    async def read_theme_package(request: Request):
        require_admin(request)
        same_origin(request)
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>ui_themes.MAX_BYTES:
                raise HTTPException(413,"Theme exceeds 16 KiB")
            raw.extend(chunk)
        try:
            p=ui_themes.parse(bytes(raw))
        except ValueError as exc:
            raise HTTPException(400,str(exc)) from None
        return p

    @api.post("/api/admin/themes/validate")
    async def validate_theme_draft(request: Request):
        p=await read_theme_package(request)
        return {"valid":True,"id":p["theme"]["id"]}

    @api.post("/api/admin/themes/import",status_code=201)
    async def import_theme(request: Request):
        p=await read_theme_package(request)
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            ident=p["theme"]["id"]
            if con.execute("SELECT 1 FROM ui_themes WHERE id=?",(ident,)).fetchone():
                raise HTTPException(409,"Theme ID already exists; remove it first")
            if con.execute("SELECT COUNT(*) FROM ui_themes").fetchone()[0]>=ui_themes.MAX_CUSTOM:
                raise HTTPException(409,"Local theme limit reached")
            con.execute("INSERT INTO ui_themes VALUES (?,?)",(ident,json.dumps(p,ensure_ascii=False)))
        return {"id":ident}

    class ThemeChoice(BaseModel):
        theme: str = Field(min_length=1,max_length=64)

    @api.post("/api/admin/themes/default")
    def set_theme_default(payload: ThemeChoice,request: Request):
        require_admin(request)
        same_origin(request)
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            ids=(*ui_themes.BUILTINS,*(p["theme"]["id"] for p in ui_themes.packages(con)))
            if payload.theme not in ids:
                raise HTTPException(400,"Unknown theme")
            con.execute("INSERT INTO ui_appearance VALUES (1,?) ON CONFLICT(id) DO UPDATE SET theme=excluded.theme",(payload.theme,))
        return {"default":payload.theme}

    @api.post("/api/admin/themes/remove")
    def remove_theme(payload: ThemeChoice,request: Request):
        require_admin(request)
        same_origin(request)
        if not ui_themes.IDENT.fullmatch(payload.theme):
            raise HTTPException(400,"Built-in themes cannot be removed")
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            if not con.execute("DELETE FROM ui_themes WHERE id=?",(payload.theme,)).rowcount:
                raise HTTPException(404,"Theme not found")
            con.execute("DELETE FROM marketplace_theme_receipts WHERE id=?",(payload.theme,))
            con.execute("UPDATE ui_appearance SET theme='overwatch' WHERE id=1 AND theme=?",(payload.theme,))
        return {"removed":payload.theme}

    @api.get("/app.js")
    def javascript():
        return FileResponse(ROOT / "app.js", media_type="text/javascript")

    class RouteRequest(BaseModel):
        start: list[float] = Field(min_length=2,max_length=2)
        end: list[float] = Field(min_length=2,max_length=2)
        mode: str = Field(max_length=16)
        alternatives: int = Field(default=0,ge=0,le=2)

    @api.post("/api/maps/route")
    def map_route(payload: RouteRequest,request: Request):
        same_origin(request)
        with db() as con:
            if not con.execute("SELECT 1 FROM admin WHERE id=1").fetchone():
                raise HTTPException(403,"Complete initial setup first")
        try:
            return route(payload.start,payload.end,payload.mode,payload.alternatives)
        except ValueError as exc:
            raise HTTPException(400,str(exc))
        except RouteError as exc:
            raise HTTPException(503,str(exc))

    def require_setup():
        with db() as con:
            if not con.execute("SELECT 1 FROM admin WHERE id=1").fetchone():
                raise HTTPException(403,"Complete initial setup first")

    class WaypointRequest(BaseModel):
        name: str = Field(min_length=1,max_length=100)
        kind: str = Field(max_length=16)
        coords: list[float] = Field(min_length=2,max_length=2)
        id: int | None = Field(default=None,gt=0)

    class SavedRouteRequest(BaseModel):
        name: str = Field(min_length=1,max_length=100)
        mode: str = Field(max_length=16)
        coordinates: list[list[float]] = Field(min_length=2,max_length=20000)

    class PlanDelete(BaseModel):
        id: int = Field(gt=0)
        kind: str = Field(max_length=16)

    def plan_operation(operation):
        try:
            return operation()
        except ValueError as exc:
            raise HTTPException(400,str(exc))

    @api.get("/api/maps/places")
    def search_places(q: str = ""):
        require_setup()
        try:
            return {"results":places.search(q)}
        except (ValueError,OSError,sqlite3.Error) as exc:
            raise HTTPException(400,str(exc))

    @api.get("/api/admin/maps/places")
    def place_index_status(request: Request):
        require_admin(request)
        return places.status()

    @api.post("/api/admin/maps/places/build",status_code=202)
    def build_place_index(request: Request):
        require_admin(request)
        same_origin(request)
        try:
            places.launch()
        except (ValueError,OSError) as exc:
            raise HTTPException(409,str(exc))
        return {"queued":True}

    class CommDevice(BaseModel):
        id: int | None = Field(default=None,gt=0)
        label: str = Field(max_length=100)
        method: str = Field(max_length=20)
        assigned: str = Field(default="",max_length=100)
        callsign: str = Field(default="",max_length=60)
        notes: str = Field(default="",max_length=500)

    class CommPlan(BaseModel):
        id: int | None = Field(default=None,gt=0)
        name: str = Field(max_length=100)
        scope: str = Field(default="",max_length=100)
        primary: str = Field(max_length=500)
        alternate: str = Field(max_length=500)
        contingency: str = Field(max_length=500)
        emergency: str = Field(max_length=500)

    class CommDelete(BaseModel):
        id: int = Field(gt=0)
        kind: str = Field(max_length=10)

    @api.get("/api/communications")
    def communications_directory():
        require_setup()
        return comms.directory()

    @api.post("/api/admin/communications/device")
    def save_comm_device(payload: CommDevice,request: Request):
        require_admin(request)
        same_origin(request)
        return {"id":plan_operation(lambda:comms.save("device",payload.model_dump(exclude={"id"}),payload.id))}

    @api.post("/api/admin/communications/plan")
    def save_comm_plan(payload: CommPlan,request: Request):
        require_admin(request)
        same_origin(request)
        values={"name":payload.name,"scope":payload.scope,"steps":{k:getattr(payload,k) for k in ("primary","alternate","contingency","emergency")}}
        return {"id":plan_operation(lambda:comms.save("plan",values,payload.id))}

    class CommCheck(BaseModel):
        id: int = Field(gt=0)

    @api.post("/api/admin/communications/checked")
    def check_comm_device(payload: CommCheck,request: Request):
        require_admin(request)
        same_origin(request)
        plan_operation(lambda:comms.checked(payload.id))
        return {"ok":True}

    @api.post("/api/admin/communications/delete")
    def delete_comm_record(payload: CommDelete,request: Request):
        require_admin(request)
        same_origin(request)
        plan_operation(lambda:comms.delete(payload.kind,payload.id))
        return {"ok":True}

    @api.get("/communications")
    def comms_view():
        return FileResponse(ROOT/"communications.html")

    @api.get("/communications.js")
    def comms_script():
        return FileResponse(ROOT/"communications.js",media_type="text/javascript")

    @api.get("/api/maps/plans")
    def map_plans():
        require_setup()
        return plans.directory()

    @api.get("/api/maps/plans/routes/{ident}")
    def saved_route(ident: int):
        require_setup()
        return plan_operation(lambda:plans.get_route(ident))

    @api.post("/api/admin/maps/waypoints")
    def save_waypoint(payload: WaypointRequest,request: Request):
        require_admin(request)
        same_origin(request)
        return {"id":plan_operation(lambda:plans.waypoint(payload.name,payload.kind,payload.coords,payload.id))}

    @api.post("/api/admin/maps/routes")
    def save_route(payload: SavedRouteRequest,request: Request):
        require_admin(request)
        same_origin(request)
        return {"id":plan_operation(lambda:plans.save_route(payload.name,payload.mode,payload.coordinates))}

    @api.post("/api/admin/maps/plans/delete")
    def delete_plan(payload: PlanDelete,request: Request):
        require_admin(request)
        same_origin(request)
        plan_operation(lambda:plans.delete(payload.kind,payload.id))
        return {"ok":True}

    @api.post("/api/admin/maps/import/{fmt}")
    async def import_map_plan(fmt: str,request: Request):
        require_admin(request)
        same_origin(request)
        chunks=bytearray()
        async for chunk in request.stream():
            if len(chunks)+len(chunk)>1_000_000:
                raise HTTPException(413,"Import exceeds 1 MB")
            chunks.extend(chunk)
        try:
            raw=chunks.decode("utf-8-sig")
        except UnicodeError:
            raise HTTPException(400,"Use UTF-8 GPX or KML")
        return plan_operation(lambda:plans.import_file(fmt,raw))

    @api.get("/api/maps/export/{fmt}")
    def export_map_plan(fmt: str,route_id: int | None = None):
        require_setup()
        raw=plan_operation(lambda:plans.export(fmt,route_id))
        media={"gpx":"application/gpx+xml","kml":"application/vnd.google-earth.kml+xml"}[fmt]
        return Response(content=raw,media_type=media,headers={"Content-Disposition":f'attachment; filename="aftergrid-map.{fmt}"'})

    @api.get("/maps")
    def map_view():
        return FileResponse(ROOT / "maps.html")

    @api.get("/maps.js")
    def map_script():
        return FileResponse(ROOT / "maps.js",media_type="text/javascript")

    @api.get("/region.js")
    def region_script():
        return FileResponse(ROOT / "region.js",media_type="text/javascript")

    @api.get("/maps.css")
    def map_style():
        return FileResponse(ROOT / "maps.css",media_type="text/css")

    @api.get("/api/maps/archives")
    def map_archive_list():
        require_setup()
        return {"archives":local_archives(maps.content,maps.read())}

    @api.get("/maps/archive.pmtiles")
    @api.head("/maps/archive.pmtiles")
    def map_archive(archive: str = "region.pmtiles"):
        with db() as con:
            if not con.execute("SELECT 1 FROM admin WHERE id=1").fetchone():
                raise HTTPException(403,"Complete initial setup first")
        try:path=map_archive_path(maps.content,archive)
        except ValueError:raise HTTPException(404,"No local PMTiles archive") from None
        return FileResponse(path,media_type="application/octet-stream")

    @api.get("/health")
    def health():
        with db() as con:
            con.execute("SELECT 1")
        return {"status": "ok"}

    @api.get("/api/status")
    def status(request: Request):
        with db() as con:
            row = con.execute("SELECT server_name FROM admin WHERE id=1").fetchone()
            first = con.execute("SELECT selection,result FROM first_run WHERE id=1").fetchone()
        is_admin = admin_session(request)
        return {"setup_required": row is None, "admin": is_admin,
                "selection_pending": bool(is_admin and first["result"] is None),
                "submitted_selection": json.loads(first["selection"]) if is_admin and first["result"] is None and first["selection"] is not None else None,
                "server_name": row["server_name"] if row else "AfterGrid",
                "version": api.version, "recovery_core_only": recovery_core_only, "recovery_offline": recovery_offline,
                "recovery_maintenance": maintenance_path.exists() or maintenance_path.is_symlink()}

    @api.get("/api/preparedness")
    def preparedness():
        require_setup()
        # Share only counts and presence indicators, not credentials, paths,
        # logs, private stock quantities, or assertions of emergency readiness.
        def read(operation):
            try:
                return operation()
            except (OSError, ValueError, sqlite3.Error, ET.ParseError):
                return None
        def knowledge():
            directory=Path(os.environ.get("AFTERGRID_KIWIX_CONTENT","/content/kiwix"))
            if not directory.is_dir():
                return None
            files=local_inventory(directory)["files"]
            return {"indexed":sum(1 for item in files if item["indexed"]),"unindexed":sum(1 for item in files if not item["indexed"])}
        def navigation():
            info=maps.status()
            saved=plans.directory()
            return {"map_archives":len(info["archives"]),"routing_graph_prepared":routing_data.status()["graph_ready"],
                    "waypoints":len(saved["waypoints"]),"saved_routes":len(saved["routes"])}
        def communications():
            info=comms.directory()
            return {"pace_plans":len(info["plans"]),"device_records":len(info["devices"]),
                    "devices_ever_checked":sum(1 for device in info["devices"] if device["checked"] is not None)}
        def resources():
            info=households.view()
            return {"households":len(info["households"]),"mapped_locations":len(info["locations"])}
        return {"knowledge":read(knowledge),"navigation":read(navigation),
                "communications":read(communications),"resources":read(resources)}

    @api.get("/api/modules")
    def modules():
        result = [{"id": i, "name": n, "description": d, "category": c,
                   "status": "planned", "installable": False} for i,n,d,c in CATALOG]
        try:
            code, installed = call("/modules")
            if code == 200:
                by_id = {item["id"]: item for item in result}
                for m in installed:
                    item = {key: m[key] for key in ("id", "name", "description", "category", "status", "port")}
                    item["installable"] = True
                    item.update(loopback_only=m.get("loopback_only", False), admin_only=m.get("admin_only", False), setup_note=m.get("setup_note", ""), share_available=m.get("share_available", False), shared=m.get("shared", False), lan_url=m.get("lan_url", ""), registration_closed=m.get("registration_closed", False), lan_dns=m.get("lan_dns", False))
                    review=m.get("community_review")
                    if m["id"].startswith("community-") and isinstance(review,dict) and all(isinstance(review.get(k),str) for k in ("version","license","source")):
                        item["community_review"]={k:review[k] for k in ("version","license","source")}
                    by_id[m["id"]] = item
                result = list(by_id.values())
        except WorkerUnavailable:
            pass
        return result

    def require_admin(request):
        if not admin_session(request):
            raise HTTPException(401, "Administrator login required")

    @api.get("/api/households")
    def household_directory():
        # Shared LAN resource directory; no member contact information or credentials.
        with db() as con:
            if not con.execute("SELECT 1 FROM admin WHERE id=1").fetchone():
                raise HTTPException(403,"Complete initial setup first")
        return households.view()

    class HouseholdRequest(BaseModel):
        id: int | None = Field(default=None,gt=0)
        name: str = Field(min_length=1,max_length=80)

    class LocationRequest(BaseModel):
        id: int | None = Field(default=None,gt=0)
        module: str = Field(max_length=16)
        native_id: str = Field(min_length=1,max_length=64)
        label: str = Field(min_length=1,max_length=120)
        owner_id: int | None = Field(default=None,gt=0)
        storage_id: int | None = Field(default=None,gt=0)

    class DeleteRequest(BaseModel):
        id: int = Field(gt=0)

    def household_change(request,operation):
        require_admin(request)
        same_origin(request)
        try:
            return {"id":operation()}
        except ValueError as exc:
            raise HTTPException(400,str(exc))
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Duplicate record, unknown household, or household still referenced by a location")

    @api.post("/api/admin/households")
    def household_save(payload: HouseholdRequest,request: Request):
        return household_change(request,lambda:households.save_household(payload.name,payload.id))

    @api.post("/api/admin/households/delete")
    def household_delete(payload: DeleteRequest,request: Request):
        return household_change(request,lambda:households.delete_household(payload.id))

    @api.post("/api/admin/households/locations")
    def location_save(payload: LocationRequest,request: Request):
        return household_change(request,lambda:households.save_location(payload.module,payload.native_id,payload.label,payload.owner_id,payload.storage_id,payload.id))

    @api.post("/api/admin/households/locations/delete")
    def location_delete(payload: DeleteRequest,request: Request):
        return household_change(request,lambda:households.delete_location(payload.id))

    class InventoryConnection(BaseModel):
        module: str = Field(max_length=16)
        key: str = Field(default="",max_length=1024)

    def inventory_result(operation):
        try:
            return operation()
        except ValueError as exc:
            raise HTTPException(400,str(exc))
        except InventoryError as exc:
            raise HTTPException(503,str(exc))

    @api.get("/api/admin/inventory/connections")
    def inventory_status(request: Request):
        require_admin(request)
        return inventory.status()

    @api.post("/api/admin/inventory/connect")
    def inventory_connect(payload: InventoryConnection,request: Request):
        require_admin(request)
        same_origin(request)
        return inventory_result(lambda: {"locations":inventory.save(payload.module,payload.key)})

    @api.post("/api/admin/inventory/disconnect")
    def inventory_disconnect(payload: InventoryConnection,request: Request):
        require_admin(request)
        same_origin(request)
        return inventory_result(lambda: {"ok":inventory.disconnect(payload.module) is None})

    @api.get("/api/admin/inventory/locations/{module}")
    def inventory_discover(module: str,request: Request):
        require_admin(request)
        return inventory_result(lambda: {"locations":inventory.discover(module)})

    @api.get("/api/admin/inventory/overview")
    def inventory_overview(request: Request, household: int | None = None, basis: str = "owner", offset: int = 0):
        require_admin(request)
        if basis not in ("owner","storage") or offset<0 or offset>2000 or (household is not None and household<0):
            raise HTTPException(400,"Invalid inventory filter or offset")
        directory=households.view()
        if household and not any(h["id"]==household for h in directory["households"]):
            raise HTTPException(404,"Household not found")
        locations=directory["locations"]
        if household is not None:
            selected=household or None
            locations=[loc for loc in locations if loc[basis+"_id"]==selected]
        return inventory.overview(locations,offset)

    @api.get("/api/admin/inventory/report/{ident}")
    def inventory_report(ident: int,request: Request):
        require_admin(request)
        location=next((r for r in households.view()["locations"] if r["id"]==ident),None)
        if location is None: raise HTTPException(404,"Location mapping not found")
        return inventory_result(lambda: inventory.report(location))

    @api.get("/api/admin/geography")
    def geography_search(request: Request,q: str="",offset: int=0,limit: int=30,viewport: str=""):
        require_admin(request)
        if len(q)>120 or not 0<=offset<=2048 or not 1<=limit<=100 or viewport not in ("",*geographic_index.VIEWPORTS):
            raise HTTPException(400,"Invalid region search")
        with db() as con:
            saved=geographic_index.cached(con)
            bounds=geographic_index.cached_boundaries(con) if viewport else None
        rows=saved["rows"] if saved else geographic_index.fallback()
        unknown=0
        filtered=rows
        if viewport:
            filtered,unknown=geographic_index.viewport_rows(rows,bounds["geometry"] if bounds else {},viewport)
        found=geographic_index.search(filtered,q,offset,limit)
        presets=[region_presets.resolve_preset(rows,key) for key in region_presets.PRESETS]
        installed_maps={item["name"]:item["coverage"]["state"] for item in local_archives(maps.content,maps.read())}
        for preset in presets:
            for row in preset["members"]:row["local_map_state"]=installed_maps.get(pack_archive_name(row["id"]),"missing")
        for row in found["regions"]:
            row["local_map_state"]=installed_maps.get(pack_archive_name(row["id"]),"missing")
            options=region_presets.pack_options(rows,row["id"],presets)
            row["pack_names"]=[p["name"] for p in options["presets"]]
            row["broader_region_names"]=[p["name"] for p in options["broader_regions"]]
        return {**found,
                "matching_presets":region_presets.search_presets(presets,q) if offset==0 and not viewport else [],
                "viewport":viewport,"unknown_bounds":unknown,
                "source":"cached" if saved else "built-in",
                "checked_at":saved["checked_at"] if saved else None,
                "catalog_origin":geographic_index.cache_origin(saved),
                "refresh_allowed":not (recovery_core_only or recovery_offline)}

    def geography_rows():
        with db() as con:
            saved=geographic_index.cached(con)
        return saved["rows"] if saved else geographic_index.fallback()

    @api.get("/api/admin/geography/packs")
    def geography_packs(request: Request,id: str):
        require_admin(request)
        try:
            geographic_index.identifier(id)
            options=region_presets.pack_options(geography_rows(),id)
            installed={item["name"]:item["coverage"]["state"] for item in local_archives(maps.content,maps.read())}
            candidates=[options["region"],*options["broader_regions"],*(m for p in options["presets"] for m in p["members"])]
            if options["individual"]:candidates.append(options["individual"])
            for row in candidates:row["local_map_state"]=installed.get(pack_archive_name(row["id"]),"missing")
            return options
        except ValueError as exc:
            raise HTTPException(400,str(exc)) from None

    @api.get("/api/admin/geography/presets")
    def geography_presets(request: Request):
        require_admin(request)
        rows=geography_rows()
        presets=[region_presets.resolve_preset(rows,key) for key in region_presets.PRESETS]
        installed={item["name"]:item["coverage"]["state"] for item in local_archives(maps.content,maps.read())}
        for preset in presets:
            for row in preset["members"]:row["local_map_state"]=installed.get(pack_archive_name(row["id"]),"missing")
        return {"presets":presets}

    class GeographicSelection(BaseModel):
        regions: list[str] = Field(min_length=1,max_length=32)

    @api.post("/api/admin/geography/selection")
    def geography_selection(payload: GeographicSelection,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            return region_presets.resolve_selection(geography_rows(),payload.regions)
        except ValueError as exc:
            raise HTTPException(400,str(exc)) from None

    @api.post("/api/admin/geography/refresh")
    def geography_refresh(request: Request):
        require_admin(request)
        same_origin(request)
        try:
            count=geographic_index.refresh(db)
        except (ValueError,OSError,sqlite3.Error):
            raise HTTPException(502,"Geographic index unavailable; saved regions retained") from None
        return {"regions":count}

    @api.get("/api/admin/geography/boundary")
    def geography_boundary(request: Request,id: str):
        require_admin(request)
        try:geographic_index.identifier(id)
        except ValueError:raise HTTPException(400,"Invalid region identifier") from None
        with db() as con:
            saved=geographic_index.cached(con)
            geometry=geographic_index.cached_boundaries(con)
        if not saved or not geometry or not any(row["id"]==id for row in saved["rows"]):
            raise HTTPException(404,"No saved region boundary")
        value=geometry["geometry"].get(id)
        if value is None:raise HTTPException(404,"No saved region boundary")
        return {**value,"checked_at":geometry["checked_at"]}

    @api.post("/api/admin/geography/boundaries/refresh")
    def geography_boundaries_refresh(request: Request):
        require_admin(request)
        same_origin(request)
        try:count=geographic_index.refresh_boundaries(db)
        except (ValueError,OSError,sqlite3.Error):
            raise HTTPException(502,"Boundaries unavailable; saved regions retained") from None
        return {"regions":count}

    class CatalogRoutingEstimate(BaseModel):
        id: str = Field(min_length=1,max_length=160)

    @api.post("/api/admin/geography/routing-estimate",status_code=202)
    def geographic_routing_estimate(payload: CatalogRoutingEstimate,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            geographic_index.identifier(payload.id)
            with db() as con:
                saved=geographic_index.cached(con)
            rows=saved["rows"] if saved else geographic_index.fallback()
            row=next((r for r in rows if r["id"]==payload.id and r["path"]),None)
            if row is None:
                raise ValueError("Choose an available catalog region")
            with content_admission(data):
                token=routing_data.estimate_catalog(row)
        except (ValueError,OSError) as exc:
            raise HTTPException(400,str(exc)) from None
        return {"queued":True,"estimate_token":token}

    class CatalogRoutingPackEstimate(BaseModel):
        regions: list[str] = Field(min_length=2,max_length=4)

    @api.post("/api/admin/geography/routing-pack-estimate",status_code=202)
    def geographic_routing_pack_estimate(payload: CatalogRoutingPackEstimate,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            ids=[geographic_index.identifier(i) for i in payload.regions]
            rows={r["id"]:r for r in geography_rows()}
            if any(i not in rows or not rows[i]["path"] for i in ids):
                raise ValueError("Choose available catalog regions")
            regions=region_presets.admit_pack(list(rows.values()),ids)
            if len(regions)!=len(ids):
                raise ValueError("Remove duplicate routing regions")
            with content_admission(data):
                token=routing_data.estimate_pack(regions)
        except (ValueError,OSError) as exc:
            raise HTTPException(400,str(exc)) from None
        return {"queued":True,"estimate_token":token}

    class RoutingPackConfirmation(BaseModel):
        token: str = Field(min_length=32,max_length=32)

    @api.post("/api/admin/routing-data/pack-download",status_code=202)
    def routing_pack_download(payload: RoutingPackConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                routing_data.download_pack(payload.token)
        except (ValueError,OSError) as exc:
            raise HTTPException(409,str(exc)) from None
        return {"queued":True}

    @api.post("/api/admin/routing-data/confirm",status_code=202)
    def routing_confirm(payload: RoutingPackConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                routing_data.download(payload.token)
        except (ValueError,OSError) as exc:
            raise HTTPException(409,str(exc)) from None
        return {"queued":True}

    class RoutingEstimate(BaseModel):
        region: str = Field(max_length=40)

    @api.get("/api/admin/routing-data")
    def routing_data_status(request: Request):
        require_admin(request)
        return {**routing_data.status(), "needs_region": routing_data.needs_region()}

    @api.post("/api/admin/routing-data/estimate",status_code=202)
    def routing_data_estimate(payload: RoutingEstimate,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                routing_data.estimate(payload.region)
        except (ValueError,OSError) as exc:
            raise HTTPException(400,str(exc))
        return {"queued":True}

    @api.post("/api/admin/routing-data/download",status_code=202)
    def routing_data_download(request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                routing_data.download()
        except (ValueError,OSError) as exc:
            raise HTTPException(409,str(exc))
        return {"queued":True}

    class MapEstimate(BaseModel):
        build: str | None = Field(default=None,min_length=8,max_length=8)
        bbox: list[float] = Field(min_length=4,max_length=4)
        zoom: int = Field(ge=0,le=15)
        archive: str = Field(default="region.pmtiles",max_length=80)

    class MapPackEstimate(BaseModel):
        build: str | None = Field(default=None,min_length=8,max_length=8)
        zoom: int = Field(ge=0,le=15)
        regions: list[str] = Field(min_length=1,max_length=12)

    @api.post("/api/admin/maps/pack-estimate",status_code=202)
    def map_pack_estimate(payload: MapPackEstimate,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            ids=list(dict.fromkeys(geographic_index.identifier(i) for i in payload.regions))
            with db() as con:
                catalog=geographic_index.cached(con)
                saved=geographic_index.cached_boundaries(con)
            if not catalog:
                raise ValueError("Region catalog unavailable. Search for the area again while online.")
            # Validate the selected catalog IDs before accessing the provider.
            region_presets.admit_pack(catalog["rows"],ids)
            if not saved or any(ident not in saved["geometry"] for ident in ids):
                try:geographic_index.refresh_boundaries(db)
                except (ValueError,OSError,sqlite3.Error):
                    raise ValueError("Map boundaries temporarily unavailable. Try again when online.") from None
                with db() as con:
                    catalog=geographic_index.cached(con)
                    saved=geographic_index.cached_boundaries(con)
            if not catalog or not saved:raise ValueError("Map boundaries unavailable. Try again when online.")
            chosen=region_presets.admit_pack(catalog["rows"],ids,saved["geometry"])
            regions=[{"id":row["id"],"name":row["name"],
                      "bbox":saved["geometry"][row["id"]]["bbox"]} for row in chosen]
            with content_admission(data):
                token=maps.estimate_pack(payload.build,payload.zoom,regions)
        except (ValueError,OSError) as exc:
            raise HTTPException(400,str(exc)) from None
        return {"queued":True,"pack_token":token}

    class MapPackConfirmation(BaseModel):
        token: str = Field(min_length=32,max_length=32)

    @api.post("/api/admin/maps/pack-download",status_code=202)
    def map_pack_download(payload: MapPackConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                maps.download_pack(payload.token)
        except (ValueError,OSError) as exc:
            raise HTTPException(409,str(exc)) from None
        return {"queued":True}

    class OfflineDownloadConfirmation(BaseModel):
        map_token: str | None = Field(default=None,min_length=32,max_length=32)
        route_token: str | None = Field(default=None,min_length=32,max_length=32)

    @api.post("/api/admin/maps/offline-download",status_code=202)
    def offline_download(payload: OfflineDownloadConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                if offline_active():raise ValueError("An offline download is already running")
                mt,rt=payload.map_token,payload.route_token
                if not mt and not rt:raise ValueError("Choose maps or navigation")
                m,r=maps.status(),routing_data.status()
                me=m.get("pack_storage_estimate") or {}
                re_=r.get("pack_storage_estimate") or r.get("storage_estimate") or {}
                if mt and (m.get("pack_token")!=mt or m["state"]!="pack-estimated" or not me.get("fits")):
                    raise ValueError("Map estimate or available storage changed")
                if rt and not route_estimate_ready(r,rt):raise ValueError("Navigation estimate or available storage changed")
                if mt and rt:
                    route_ids=[row["id"] for row in r.get("pack_items",[])] or [r.get("catalog_id") or r.get("region")]
                    if set(route_ids)!={row["id"] for row in m["pack_items"]}:raise ValueError("Maps and navigation must cover the same selected areas")
                    if os.stat(maps.content).st_dev==os.stat(routing_data.content).st_dev:
                        required=max(me["required_free_bytes"],me["archive_bytes"]+re_["graph_min_free_now_bytes"])
                        if min(m["free_bytes"],r["free_bytes"])<required:raise ValueError("Not enough storage for both maps and navigation")
                if rt:
                    code,jobs=call("/jobs")
                    if code!=200 or not isinstance(jobs,list) or any(j.get("module")=="routing" and j.get("state") in {"queued","running"} for j in jobs):
                        raise ValueError("Navigation application has an active operation or is unavailable")
                job={"stage":"maps" if mt else "routes","map_token":mt,"route_token":rt,"detail":"Downloading maps" if mt else "Downloading navigation data"}
                save_offline_request(job)
                try:
                    if mt:maps.download_pack(mt)
                    else:launch_offline_routes(rt)
                except (OSError,ValueError,KeyError,TypeError):
                    save_offline_request({**job,"stage":"failed","detail":"Download could not start"})
                    raise
        except (ValueError,OSError,KeyError,TypeError,WorkerUnavailable) as exc:
            raise HTTPException(409,str(exc)) from None
        return {"queued":True}

    @api.get("/api/admin/maps")
    def map_status(request: Request):
        require_admin(request)
        return {**maps.status(),"offline_request":map_request_summary(offline_request(), routing_data.status)}

    @api.post("/api/admin/maps/estimate",status_code=202)
    def map_estimate(payload: MapEstimate,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                if payload.archive=="region.pmtiles":
                    maps.estimate(payload.build,payload.bbox,payload.zoom)
                else:
                    maps.estimate(payload.build,payload.bbox,payload.zoom,payload.archive)
        except (ValueError,OSError) as exc:
            raise HTTPException(400,str(exc))
        return {"queued":True}

    @api.post("/api/admin/maps/verify-local",status_code=202)
    def map_verify_local(request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                maps.verify_local()
        except (ValueError,OSError) as exc:
            raise HTTPException(409,str(exc))
        return {"queued":True}

    class MapArchiveVerification(BaseModel):
        archive: str = Field(max_length=80)

    @api.post("/api/admin/maps/verify-archive",status_code=202)
    def map_verify_archive(payload: MapArchiveVerification,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                maps.verify_local(payload.archive)
        except (ValueError,OSError) as exc:
            raise HTTPException(409,str(exc)) from None
        return {"queued":True}

    @api.post("/api/admin/maps/download",status_code=202)
    def map_download(request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                maps.download()
        except (ValueError,OSError) as exc:
            raise HTTPException(409,str(exc))
        return {"queued":True}

    @api.get("/api/admin/content/downloads")
    def content_downloads(request: Request):
        require_admin(request)
        return notification_records(downloads.list(), "downloads")

    class DownloadRequest(BaseModel):
        key: str = Field(min_length=1,max_length=400)

    @api.post("/api/admin/content/downloads",status_code=202)
    def content_download(payload: DownloadRequest,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                downloads.enqueue(payload.key)
        except (ValueError,sqlite3.IntegrityError) as exc:
            raise HTTPException(400,str(exc))
        return {"queued":True}

    class LocalContentRequest(BaseModel):
        name: str = Field(min_length=1,max_length=244)
        action: str = Field(min_length=1,max_length=16)

    @api.post("/api/admin/content/local")
    def content_local_action(payload: LocalContentRequest,request: Request):
        require_admin(request)
        same_origin(request)
        try:
            with content_admission(data):
                return downloads.local_action(payload.name,payload.action)
        except ValueError as exc:
            raise HTTPException(409,str(exc))
        except (OSError,sqlite3.Error):
            raise HTTPException(503,"Local library operation failed; inspect content storage")
        except Exception:
            raise HTTPException(422,"Native library operation failed; archive retained")

    # Only one private raw-file upload at a time. No Library/backup lock is
    # held while waiting for a browser to send bytes.
    zim_upload_lock=threading.Lock()

    @api.post("/api/admin/content/import")
    async def content_import(request: Request, name: str):
        require_admin(request)
        same_origin(request)
        if not zim_upload_lock.acquire(blocking=False):
            raise HTTPException(409,"Another Library upload is active")
        try:
            expected=int(request.headers.get("content-length","0"))
            def check():
                portable_local.check_zim_import(downloads,name,expected)
                if not portable_ready():
                    raise ValueError("Install and start Kiwix first")
                reserve=portable_staging.RESERVE
                same_disk=Path(data).stat().st_dev==downloads.content.stat().st_dev
                required=expected*(2 if same_disk else 1)+reserve
                if shutil.disk_usage(data).free<required:
                    raise ValueError("Not enough temporary upload storage")
            await run_in_threadpool(check)
            received=0
            with tempfile.TemporaryFile(dir=data) as source:
                async for chunk in request.stream():
                    received+=len(chunk)
                    if received>expected:
                        raise ValueError("Transfer exceeds declared size")
                    await run_in_threadpool(source.write,chunk)
                if received!=expected:
                    raise ValueError("Transfer incomplete")
                def publish():
                    with content_admission(data):
                        if not portable_ready():
                            raise ValueError("Install and start Kiwix first")
                        return portable_local.import_zim(downloads,source,name,expected)
                return await run_in_threadpool(publish)
        except ValueError as exc:
            raise HTTPException(409,str(exc)[:160]) from None
        except (OSError,sqlite3.Error,ET.ParseError,subprocess.SubprocessError):
            raise HTTPException(422,"Import failed; existing archives preserved") from None
        finally:
            zim_upload_lock.release()

    @api.get("/api/admin/content/local")
    def content_local(request: Request):
        require_admin(request)
        try:
            return local_inventory(os.environ.get("AFTERGRID_KIWIX_CONTENT","/content/kiwix"))
        except (OSError,ValueError):
            raise HTTPException(503,"Local content storage unavailable")

    @api.get("/api/admin/content/catalog")
    def content_catalog(request: Request, q: str = "", lang: str = "eng", start: int = 0):
        require_admin(request)
        if len(q)>100 or not 0<=start<=10000:
            raise HTTPException(400,"Invalid catalog query")
        try:
            return search_catalog(q,lang,start)
        except ValueError as exc:
            raise HTTPException(400,str(exc))
        except CatalogUnavailable as exc:
            raise HTTPException(503,str(exc))

    @api.post("/api/admin/first-run", status_code=202)
    def first_run(payload: Selection, request: Request):
        require_admin(request)
        same_origin(request)
        selected = payload.modules
        if len(set(selected)) != len(selected) or any(not re.fullmatch(r"[a-z][a-z0-9-]{0,39}",i) for i in selected):
            raise HTTPException(400, "Invalid module selection")
        canonical = json.dumps(sorted(selected))
        # Commit the selection BEFORE the socket request. An accepted batch
        # with a lost response must never be replaced by a different selection.
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            saved = con.execute("SELECT * FROM first_run WHERE id=1").fetchone()
            if saved["selection"] is not None and saved["selection"] != canonical:
                raise HTTPException(409, "Initial selection already submitted; retry that selection or use the catalog after it completes")
            if saved["result"] is not None:
                return json.loads(saved["result"])
            # Keep exact retries of previously saved batches valid after an upgrade.
            if saved["selection"] is None and "routing" in selected and routing_data.needs_region():
                raise HTTPException(409, "Choose a region in Offline Maps and download Routes first.")
            con.execute("UPDATE first_run SET selection=? WHERE id=1", (canonical,))
        if selected:
            try:
                code, result = call("/jobs/batch", {"token":saved["token"],"modules":selected})
            except WorkerUnavailable:
                raise HTTPException(503, "Submission unconfirmed; retry the saved selection")
            if code != 202:
                # The worker checks token replay before catalog admission. An
                # explicit 400 therefore confirms this batch was not accepted.
                if code==400:
                    with db() as con:
                        con.execute("UPDATE first_run SET selection=NULL WHERE id=1 AND result IS NULL AND selection=?",(canonical,))
                raise HTTPException(code if code in {400,409} else 502, result.get("detail","Module manager request failed"))
            if (not isinstance(result,dict) or not isinstance(result.get("ids"),list)
                or len(result["ids"])!=len(selected) or any(type(i) is not int or i<=0 for i in result["ids"])
                or len(set(result["ids"]))!=len(selected)):
                raise HTTPException(502,"Submission unconfirmed; retry the saved selection")
        else:
            result = {"ids":[]}
        with db() as con:
            con.execute("UPDATE first_run SET result=? WHERE id=1 AND selection=?",(json.dumps(result),canonical))
        return result

    @api.get("/api/admin/installation-summary")
    def installation_summary(request: Request):
        require_admin(request)
        try:code,result=call("/installation-summary")
        except WorkerUnavailable:raise HTTPException(503,"Module manager unavailable") from None
        if code!=200 or not isinstance(result,dict) or not isinstance(result.get("applications"),list):
            raise HTTPException(503,"Installation history unavailable")
        return result

    @api.get("/api/admin/jobs")
    def list_jobs(request: Request):
        require_admin(request)
        try:
            code, result = call("/jobs")
        except WorkerUnavailable:
            raise HTTPException(503, "Module manager unavailable")
        if code != 200:
            raise HTTPException(502, "Module manager request failed")
        return notification_records(result, "jobs")

    def local_credential_origin():
        origin = urlsplit(configured_origin)
        host = origin.hostname or ""
        if secure_cookie and origin.scheme == "https":
            return True
        if origin.scheme != "http":
            return False
        if host == "localhost" or host == "127.0.0.1" or host.endswith(".home.arpa"):
            return True
        try:
            addr = ipaddress.IPv4Address(host)
            return any(addr in ipaddress.IPv4Network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
        except ValueError:
            return False

    @api.post("/api/admin/meshmonitor/credentials")
    def meshmonitor_credentials(request: Request):
        require_admin(request)
        same_origin(request)
        if not local_credential_origin():
            raise HTTPException(403,"Use the configured private LAN or trusted HTTPS portal to reveal credentials")
        try:
            code,result=call("/credentials/meshmonitor")
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=200:
            raise HTTPException(code if code==404 else 502,result.get("detail","Module manager request failed"))
        return result

    @api.post("/api/admin/tailscale/status")
    def tailscale_connection_status(request: Request):
        require_admin(request)
        same_origin(request)
        if recovery_core_only or recovery_offline:
            raise HTTPException(409, "Tailscale unavailable during recovery")
        if not local_credential_origin():
            raise HTTPException(403, "Use the configured private LAN or trusted HTTPS portal")
        try:
            code, result = call("/tailscale/status")
        except WorkerUnavailable:
            raise HTTPException(503, "Module manager unavailable") from None
        if code != 200:
            raise HTTPException(code if code in (404, 503) else 502, "Tailscale status unavailable")
        if not isinstance(result, dict) or not isinstance(result.get("state"), str) or result["state"] not in {
                "unavailable", "starting", "needs_login", "needs_approval", "connected", "stopped"}:
            raise HTTPException(502, "Invalid Tailscale status")
        response = {"state": result["state"]}
        route_state = result.get("route")
        if isinstance(route_state, str) and route_state in {"unavailable", "unexpected", "disabled", "advertised"}:
            response["route"] = route_state
        route = result.get("appliance_route")
        try:
            network = ipaddress.IPv4Network(route) if isinstance(route, str) else None
            # The first pilot uses the original LAN IPv4 portal URL, not
            # a second origin, DNS integration or an arbitrary destination.
            if network and network.prefixlen == 32 and str(network.network_address) == urlsplit(configured_origin).hostname:
                response["appliance_route"] = str(network)
        except ValueError:
            pass
        url = result.get("login_url")
        if result["state"] == "needs_login" and isinstance(url, str) and re.fullmatch(
                r"https://login[.]tailscale[.]com/a/[a-zA-Z0-9]{1,128}", url):
            response["login_url"] = url
        return response

    @api.post("/api/admin/kopia/credentials")
    def kopia_credentials(request: Request):
        require_admin(request)
        same_origin(request)
        if not local_credential_origin():
            raise HTTPException(403, "Use the configured private LAN or trusted HTTPS portal to reveal credentials")
        try:
            code, result = call("/credentials/kopia")
        except WorkerUnavailable:
            raise HTTPException(503, "Module manager unavailable")
        if code != 200:
            raise HTTPException(code if code == 404 else 502, result.get("detail", "Module manager request failed"))
        return result

    @api.get("/api/admin/kopia/status")
    def kopia_repository_status(request: Request):
        require_admin(request)
        try:
            code,result=call("/kopia/status")
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=200:
            raise HTTPException(502,"Native Kopia status unavailable")
        return result

    @api.get("/api/admin/backups/policy-sources")
    def backup_policy_sources(request: Request):
        require_admin(request)
        try:code,result=call("/backup-policy/sources")
        except WorkerUnavailable:raise HTTPException(503,"Module manager unavailable") from None
        if code!=200:raise HTTPException(502,"Reviewed policy sources unavailable")
        return result

    @api.get("/api/admin/backups/effective-policy/{key:path}")
    def effective_backup_policy(key: str,request: Request):
        require_admin(request)
        if not re.fullmatch(r"(?:global|core|worker|(?:application|content)/[a-z][a-z0-9-]{0,39})",key):
            raise HTTPException(404,"Unknown reviewed policy source")
        try:code,result=call("/backup-policy/effective/"+key)
        except WorkerUnavailable:raise HTTPException(503,"Module manager unavailable") from None
        if code!=200:raise HTTPException(code if code in {404,503} else 502,"Native effective policy unavailable")
        return result

    @api.get("/api/admin/backups/health")
    def backup_health(request: Request):
        require_admin(request)
        try:
            code,report=call("/backup-health")
        except WorkerUnavailable:raise HTTPException(503,"Module manager unavailable") from None
        if code!=200 or not isinstance(report,dict) or not isinstance(report.get("sources"),list):
            raise HTTPException(503,"Recorded backup health unavailable")
        try:
            rows=schedules.load()
            maintenance_active=maintenance() is not None
        except (OSError,ValueError,TypeError):
            raise HTTPException(409,"Schedule or maintenance state invalid; inspect host") from None
        now=int(time.time())
        execution_enabled=not (recovery_core_only or recovery_offline)
        for source in report["sources"]:
            row=rows.get(source["key"])
            if row is None:
                source["schedule"]={"status":"not configured"}
                continue
            active=row["result"] in {"dispatching","queued","running"}
            if row["result"] in {"failed","interrupted","unknown","dispatching"} and not active:
                label="paused; inspect result"
            elif row["result"]=="dispatching":label="dispatch unconfirmed"
            elif active:label="job recorded active"
            elif not row["enabled"]:label="disabled"
            elif not execution_enabled or maintenance_active:label="deferred by recovery or maintenance"
            elif row["next_due"]<=now:label="due; awaiting admission"
            else:label="scheduled"
            source["schedule"]={**row,"status":label}
        return {**report,"observed_at":now,"managed_execution_enabled":execution_enabled,
                "maintenance_active":maintenance_active,"complete_recovery_certified":False}

    class ScheduleSelection(BaseModel):
        key: str = Field(min_length=1,max_length=80)
        interval: str = Field(min_length=1,max_length=10)
        enabled: bool = Field(strict=True)
        confirmed: bool = Field(strict=True)

    @api.get("/api/admin/backups/schedules")
    def managed_schedules(request: Request):
        require_admin(request)
        try:rows=schedules.load()
        except (OSError,ValueError,TypeError):raise HTTPException(409,"Invalid schedule file; inspect host") from None
        return {"sources":rows,"available":sorted(SCHEDULE_SOURCES),
                "intervals":sorted(SCHEDULE_INTERVALS),"execution_enabled":not (recovery_core_only or recovery_offline),
                "verification_automatic":True}

    @api.post("/api/admin/backups/schedules")
    def configure_schedule(payload: ScheduleSelection,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed or payload.key not in SCHEDULE_SOURCES or payload.interval not in SCHEDULE_INTERVALS:
            raise HTTPException(409,"Confirm reviewed schedule and application downtime")
        if payload.enabled:
            try:code,policy=call("/backup-policy/effective/"+payload.key)
            except WorkerUnavailable:raise HTTPException(503,"Module manager unavailable") from None
            if code!=200 or policy.get("policy",{}).get("schedule",{}).get("automatic_policy") is not False:
                raise HTTPException(409,"Review native Kopia policy; automatic native source scheduling must be absent")
        try:return schedules.configure(payload.key,payload.enabled,payload.interval)
        except (OSError,ValueError,TypeError):raise HTTPException(409,"Schedule configuration unavailable; inspect host") from None

    class ProtectedSnapshotSelection(BaseModel):
        key: str = Field(min_length=1,max_length=80)
        confirmed: bool = Field(strict=True)

    @api.post("/api/admin/backups/protected-snapshot",status_code=202)
    def protected_snapshot(payload: ProtectedSnapshotSelection,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed or payload.key not in SCHEDULE_SOURCES:
            raise HTTPException(409,"Confirm supported source and persistent native pin")
        active=maintenance()
        if active and payload.key not in {"core","worker"}:
            raise HTTPException(409,"During maintenance only core and worker protected captures are admitted")
        maintenance_idle()
        module,action=SCHEDULE_SOURCES[payload.key]
        try:code,result=call("/jobs",{"module":module,"action":action,"protect":True})
        except WorkerUnavailable:raise HTTPException(503,"Module manager unavailable") from None
        if code!=202:raise HTTPException(code if code in {400,409} else 502,"Protected snapshot unavailable")
        return result

    class RetentionSelection(BaseModel):
        key: str = Field(min_length=1,max_length=80)
        expected: dict[str,int] = Field(max_length=6)
        counts: dict[str,int] = Field(max_length=6)
        confirmed: bool = Field(strict=True)

    @api.post("/api/admin/backups/retention",status_code=202)
    def configure_retention(payload: RetentionSelection,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed or payload.key not in SCHEDULE_SOURCES:
            raise HTTPException(409,"Confirm source-specific retention and protected recovery point")
        maintenance_idle()
        try:code,result=call("/backup-policy/retention",{"key":payload.key,"expected":payload.expected,"counts":payload.counts})
        except WorkerUnavailable:raise HTTPException(503,"Module manager unavailable") from None
        if code!=202:raise HTTPException(code if code in {400,409} else 502,"Retention change unavailable")
        return result

    class RepositoryConfirmation(BaseModel):
        confirmed: bool = Field(strict=True)

    @api.post("/api/admin/tailscale/route/{action}", status_code=202)
    def tailscale_route(action: str, payload: RepositoryConfirmation, request: Request):
        require_admin(request)
        same_origin(request)
        if recovery_core_only or recovery_offline:
            raise HTTPException(409, "Tailscale unavailable during recovery")
        if action not in {"enable", "disable"} or not payload.confirmed:
            raise HTTPException(400, "Confirm the specific remote access change")
        if not local_credential_origin():
            raise HTTPException(403, "Use the configured private LAN or trusted HTTPS portal")
        if action == "enable":
            try:
                host = ipaddress.IPv4Address(urlsplit(configured_origin).hostname)
                if not any(host in ipaddress.IPv4Network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):
                    raise ValueError("Private LAN address required")
            except ValueError:
                raise HTTPException(409, "Configure the portal on its private IPv4 LAN address first") from None
        try:
            code, result = call("/jobs", {"module": "tailscale",
                "action": "enable-remote-access" if action == "enable" else "disable-remote-access"})
        except WorkerUnavailable:
            raise HTTPException(503, "Module manager unavailable") from None
        if code != 202:
            raise HTTPException(code if code in (400,409) else 502, "Tailscale route change unavailable")
        return result

    class MaintenanceSelection(RepositoryConfirmation):
        modules: list[str] = Field(default_factory=list,max_length=10)

    def maintenance_idle():
        try:
            code,rows=call("/jobs")
            if code!=200 or not isinstance(rows,list) or any(r["state"] in {"queued","running"} for r in rows):
                raise ValueError("Worker jobs active or unavailable")
            if offline_active():raise ValueError("Offline download active")
            with content_admission(data):
                with sqlite3.connect(data/"downloads.sqlite3",timeout=3) as con:
                    if con.execute("SELECT 1 FROM downloads WHERE state IN ('queued','downloading','verifying','indexing') LIMIT 1").fetchone():
                        raise ValueError("Knowledge download active")
                for name in ("map-job.json","routing-download.json"):
                    path=data/name
                    if path.exists() and json.loads(path.read_text())["state"] in {"estimating","downloading","verifying"}:
                        raise ValueError("Regional operation active")
            if places.status()["state"]=="building":raise ValueError("Place index build active")
            return rows
        except (WorkerUnavailable,OSError,sqlite3.Error,ValueError,KeyError,TypeError):
            raise HTTPException(409,"Finish active jobs and content operations; inspect interrupted maintenance") from None

    @api.get("/api/admin/recovery-maintenance")
    def recovery_maintenance_status(request: Request):
        require_admin(request)
        try:active=maintenance()
        except (OSError,ValueError,TypeError):raise HTTPException(409,"Invalid maintenance marker; inspect host") from None
        return {"active":bool(active),"phase":active["phase"] if active else None,
                "modules":active.get("modules",[]) if active else []}

    @api.post("/api/admin/recovery-maintenance/begin")
    def begin_recovery_maintenance(payload: MaintenanceSelection,request: Request):
        require_admin(request)
        same_origin(request)
        modules=sorted(payload.modules)
        allowed={"grocy","homebox","notes","meshmonitor","kolibri","media","kiwix","maps","routing"} | REVIEWED_STATELESS_RECOVERY
        if not payload.confirmed or len(modules)!=len(set(modules)) or not set(modules)<=allowed:
            raise HTTPException(409,"Confirm maintenance and supported recovery selection")
        if maintenance() is not None:raise HTTPException(409,"Existing maintenance; inspect before releasing")
        rows=maintenance_idle()
        save_maintenance({"format":1,"phase":"capturing","owner":digest(request.cookies[COOKIE]),
                          "modules":modules,"baseline_job":max((r["id"] for r in rows),default=0)})
        return {"active":True,"phase":"capturing"}

    @api.post("/api/admin/recovery-maintenance/seal")
    def seal_recovery_maintenance(payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        active=maintenance()
        if not payload.confirmed or not active or active["phase"]!="capturing" or not maintenance_owner(request,active):
            raise HTTPException(409,"Active capture owner required")
        rows=maintenance_idle()
        try:code,value=call("/recovery-manifest")
        except WorkerUnavailable:raise HTTPException(409,"Recovery inventory unavailable") from None
        if code!=200 or value.get("manifest_job")!=max((r["id"] for r in rows),default=0):
            raise HTTPException(409,"Fresh final recovery inventory required")
        expected={"core","worker"}
        for module in active["modules"]:
            if module not in {"kiwix","maps","routing"} | REVIEWED_STATELESS_RECOVERY:expected.add("application/"+module)
            if module in {"kiwix","maps","routing","media"}:expected.add("content/"+module)
        records={r["key"]:r for r in value["records"]}
        baseline=active["baseline_job"]
        for key in expected:
            r=records.get(key,{})
            if (type(r.get("snapshot_job")) is not int or type(r.get("verification_job")) is not int
                or not baseline<r["snapshot_job"]<r["verification_job"]<value["manifest_job"]
                or r.get("repository_status")!="present"
                or r.get("verification")!=("read-only" if key.startswith("content/") else "isolated")):
                raise HTTPException(409,"Fresh verified recovery sources required")
        # Canonical JSON is independent of key order in the HTTP response.
        checksum=hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        sealed={"format":1,"phase":"sealed","modules":active["modules"],"inventory_sha256":checksum,
                "manifest_job":value["manifest_job"]}
        save_maintenance(sealed)
        return {"active":True,"phase":"sealed","inventory_sha256":checksum}

    class CoreUpdateClaim(RepositoryConfirmation):
        candidate_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
        inventory_sha256: str | None = Field(default=None,pattern=r"^[a-f0-9]{64}$")
        skip_backup: bool = Field(default=False,strict=True)

    @api.get("/api/admin/core-update/status")
    def core_update_status(request: Request):
        require_admin(request)
        try:active=maintenance()
        except (OSError,ValueError,TypeError):active={"phase":"invalid"}
        phase=active.get("phase") if active else "idle"
        info={"activation_enabled":False,"releases":[],"release_versions":{},"candidate":None,"outcome":None,
              "status_available":bool(recovery_core_only or recovery_offline)}
        if not (recovery_core_only or recovery_offline):
            try:
                code,value=call("/core-update/status")
                if code==200 and isinstance(value,dict):
                    for key in ("activation_enabled","releases","release_versions","candidate","outcome","prepare_state","apply_state"):
                        if key in value:info[key]=value[key]
                    info["status_available"]=True
                    log=value.get("update_log")
                    if isinstance(log,dict):info["update_log"]=safe_core_update_log(log.get("steps"))
                    info["notifications"]=[]
                    rows=value.get("notifications")
                    if isinstance(rows,list):
                        for row in rows[:12]:
                            if not isinstance(row,dict):continue
                            ident,stamp,outcome=row.get("notification_id"),row.get("notification_time"),row.get("outcome")
                            if (not isinstance(ident,str) or not re.fullmatch(r"[a-f0-9]{64}",ident)
                                or type(stamp) is not int or not 0<stamp<4102444800
                                or not isinstance(outcome,str) or outcome not in {"promoted","rolled_back","prepare_failed","apply_failed"}):continue
                            item={"notification_id":ident,"notification_time":stamp,"outcome":outcome}
                            reason=row.get("reason")
                            if outcome.endswith("_failed") and isinstance(reason,str) and reason in {
                                "approval_changed","approval_unavailable","archive_invalid","download_failed","storage_full",
                                "configuration_changed","scope_incompatible","staging_invalid","docker_failed","inspection_required","unknown","memory_exhausted"}:
                                item["reason"]=reason
                            if isinstance(row.get("log"),list):item["log"]=safe_core_update_log(row["log"])
                            info["notifications"].append(item)
                    for operation in ("prepare","apply"):
                        reason=value.get(operation+"_failure_reason")
                        if info.get(operation+"_state")=="failed" and isinstance(reason,str) and reason in {
                            "approval_changed","approval_unavailable","archive_invalid","download_failed","storage_full",
                            "configuration_changed","scope_incompatible","staging_invalid","docker_failed","inspection_required","unknown","memory_exhausted"}:
                            info[operation+"_failure_reason"]=reason
            except WorkerUnavailable:pass
        if phase=="sealed" and active.get("core_update_outcome") in {"promoted","rolled_back"}:
            info["outcome"]=active["core_update_outcome"]
        return {**info,"installed_version":api.version,"phase":phase,
                "maintenance_active":bool(active),"host_reconciliation_required":phase=="invalid" or (phase=="updating" and info.get("apply_state")!="running"),
                "inventory_sha256":active.get("inventory_sha256") if active and phase=="sealed" else None,
                "affected_services":["core","worker"],"optional_applications_stopped":False,
                "message":"Reviewed core update status" if info["activation_enabled"] else "Core update activation is not released; no changes can be initiated from this dashboard."}

    @api.post("/api/admin/core-update/discover")
    def discover_core_update(request: Request):
        require_admin(request)
        same_origin(request)
        if recovery_core_only or recovery_offline:
            raise HTTPException(409,"Release discovery unavailable during recovery")
        try:result=core_releases.discover(api.version)
        except ValueError:raise HTTPException(503,"Cannot check GitHub releases right now") from None
        try:
            code,approval=call("/core-update/discover",{},timeout=75)
            if code!=200 or not isinstance(approval,dict):raise WorkerUnavailable("Approval unavailable")
            result["approval_status"]="checked" if approval.get("activation_enabled") is True else "disabled"
            result["approved_version"]=approval.get("approved_version")
        except WorkerUnavailable:
            result["approval_status"]="unavailable"
            result["approved_version"]=None
        return result

    class CoreUpdatePreparation(RepositoryConfirmation):
        commit: str = Field(pattern=r"^[a-f0-9]{40}$")

    @api.post("/api/admin/core-update/prepare",status_code=202)
    def prepare_core_update(payload: CoreUpdatePreparation,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed or maintenance() is not None:
            raise HTTPException(409,"Confirm the approved release before maintenance")
        maintenance_idle()
        try:code,result=call("/core-update/prepare",{"commit":payload.commit})
        except WorkerUnavailable:raise HTTPException(503,"Update preparation start not confirmed; inspect status") from None
        if code!=202:raise HTTPException(409,"Reviewed release preparation unavailable; inspect status")
        return result

    @api.post("/api/admin/core-update/apply",status_code=202)
    def apply_core_update(payload: CoreUpdateClaim,request: Request):
        require_admin(request)
        same_origin(request)
        try:code,value=call("/core-update/status")
        except WorkerUnavailable:raise HTTPException(503,"Reviewed update status unavailable") from None
        if (code!=200 or not isinstance(value,dict) or value.get("activation_enabled") is not True
            or not isinstance(value.get("candidate"),dict)
            or value["candidate"].get("candidate_sha256")!=payload.candidate_sha256
            or value.get("prepare_state")!="finished" or value.get("apply_state") or value.get("outcome")):
            raise HTTPException(409,"Prepared approved candidate required")
        if payload.skip_backup:
            if not payload.confirmed or payload.inventory_sha256 is not None or maintenance() is not None:
                raise HTTPException(409,"Explicit skip confirmation and idle maintenance required")
            rows=maintenance_idle()
            save_maintenance({"format":1,"phase":"updating","modules":[],"backup_mode":"skip",
                              "baseline_job":max((row["id"] for row in rows),default=0),
                              "candidate_sha256":payload.candidate_sha256,"claimed_at":int(time.time())})
        else:
            claim_core_update(payload,request)
        try:code,result=call("/core-update/apply",{"candidate_sha256":payload.candidate_sha256})
        except WorkerUnavailable:raise HTTPException(503,"Update start not confirmed; keep maintenance held and inspect status") from None
        if code!=202:raise HTTPException(409,"Update start not confirmed; keep maintenance held and inspect status")
        return result

    @api.post("/api/admin/core-update/claim")
    def claim_core_update(payload: CoreUpdateClaim,request: Request):
        require_admin(request)
        same_origin(request)
        active=maintenance()
        if (payload.skip_backup or payload.inventory_sha256 is None or not payload.confirmed or not active or active["phase"]!="sealed"
            or active.get("modules")!=[] or active.get("inventory_sha256")!=payload.inventory_sha256):
            raise HTTPException(409,"Matching sealed core-only recovery capture required")
        rows=maintenance_idle()
        if active.get("manifest_job")!=max((r["id"] for r in rows),default=0):
            raise HTTPException(409,"Recovery inventory changed")
        try:code,value=call("/recovery-manifest")
        except WorkerUnavailable:raise HTTPException(409,"Recovery inventory unavailable") from None
        if code!=200 or not isinstance(value,dict) or value.get("manifest_job")!=active["manifest_job"]:
            raise HTTPException(409,"Recovery inventory unavailable")
        checksum=hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        if checksum!=payload.inventory_sha256:
            raise HTTPException(409,"Sealed inventory changed")
        for key in ("core","worker"):
            matches=[row for row in value.get("records",[]) if row.get("key")==key]
            if len(matches)!=1 or matches[0].get("aftergrid_pinned") is not True or matches[0].get("verification")!="isolated" or matches[0].get("repository_status")!="present":
                raise HTTPException(409,"Protected verified core and worker captures required")
        save_maintenance({**active,"phase":"updating","candidate_sha256":payload.candidate_sha256,
                          "claimed_at":int(time.time())})
        return {"active":True,"phase":"updating","activation_enabled":False}

    @api.post("/api/admin/recovery-maintenance/release")
    def release_recovery_maintenance(payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        active=maintenance()
        if not payload.confirmed or not active or active["phase"]=="updating":raise HTTPException(409,"Confirm existing maintenance release; update holds require host reconciliation")
        maintenance_idle()
        if active.get("core_update_outcome") in {"promoted","rolled_back"}:
            candidate=active.get("core_update_candidate_sha256")
            if not isinstance(candidate,str) or not re.fullmatch(r"[a-f0-9]{64}",candidate):
                raise HTTPException(409,"Terminal candidate identity unavailable")
            try:code,result=call("/core-update/cleanup",{"candidate_sha256":candidate},timeout=75)
            except WorkerUnavailable:raise HTTPException(503,"Update cleanup not confirmed; maintenance remains held") from None
            if (code!=200 or not isinstance(result,dict) or result.get("retired") is not True
                or result.get("candidate_sha256")!=candidate or result.get("outcome")!=active["core_update_outcome"]
                or maintenance()!=active):
                raise HTTPException(409,"Update cleanup not confirmed; maintenance remains held")
        maintenance_path.unlink()
        return {"active":False}

    @api.post("/api/admin/kopia/initialize",status_code=202)
    def kopia_initialize(payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed:
            raise HTTPException(409,"Confirm destination and secure recovery credentials")
        try:
            code,result=call("/jobs",{"module":"kopia","action":"initialize-repository"})
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=202:
            raise HTTPException(code if code in (400,409) else 502,result.get("detail","Repository initialization unavailable"))
        return result

    @api.post("/api/admin/backups/core/snapshot",status_code=202)
    def core_snapshot(payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed:
            raise HTTPException(409,"Confirm connected repository and private core export")
        try:
            code,result=call("/jobs",{"module":"kopia","action":"core-snapshot"})
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=202:
            raise HTTPException(code if code in (400,409) else 502,result.get("detail","Core snapshot unavailable"))
        return result

    @api.post("/api/admin/backups/core/verify-snapshot",status_code=202)
    def core_verify_snapshot(payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed:
            raise HTTPException(409,"Confirm isolated private restoration")
        try:
            code,result=call("/jobs",{"module":"kopia","action":"core-verify-snapshot"})
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=202:
            raise HTTPException(code if code in (400,409) else 502,result.get("detail","Core restore verification unavailable"))
        return result

    @api.post("/api/admin/backups/worker/snapshot",status_code=202)
    def worker_snapshot(payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed:
            raise HTTPException(409,"Confirm encrypted repository and off-server recovery password")
        try:
            code,result=call("/jobs",{"module":"kopia","action":"worker-snapshot"})
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=202:
            raise HTTPException(code if code in (400,409) else 502,result.get("detail","Worker snapshot unavailable"))
        return result

    @api.post("/api/admin/backups/worker/verify-snapshot",status_code=202)
    def worker_verify_snapshot(payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed:
            raise HTTPException(409,"Confirm isolated private worker restoration")
        try:
            code,result=call("/jobs",{"module":"kopia","action":"worker-verify-snapshot"})
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=202:
            raise HTTPException(code if code in (400,409) else 502,result.get("detail","Worker restore verification unavailable"))
        return result

    @api.post("/api/admin/backups/recovery-manifest",status_code=202)
    def generate_recovery_manifest(payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed:
            raise HTTPException(409,"Confirm native repository inventory check")
        try:
            code,result=call("/jobs",{"module":"kopia","action":"recovery-manifest"})
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=202:
            raise HTTPException(code if code in (400,409) else 502,result.get("detail","Recovery inventory unavailable"))
        return result

    @api.get("/api/admin/backups/recovery-manifest")
    def get_recovery_manifest(request: Request):
        require_admin(request)
        try:
            code,result=call("/recovery-manifest")
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=200:
            raise HTTPException(code if code==404 else 502,"No confirmed recovery inventory; generate one first")
        return result

    @api.get("/api/admin/backups/core")
    def core_backup_plan(request: Request):
        require_admin(request)
        return {"coverage":"planned only","snapshot_verified":False,
                "sources":[{"path":"/source/data/core/recovery-export","guidance":"Managed online SQLite export of core.sqlite3 and stable download metadata; sessions removed from copy. Rebuildable indexes are excluded."},
                           {"path":"/tmp/aftergrid-worker-export","guidance":"Managed private worker database and reviewed generated-secret export; restore not yet verified."},
                           {"path":"/source/modules","guidance":"Reviewed module definitions, not the complete core release."}],
                "missing":["Rebuildable place indexes and interrupted downloads","Worker state restoration and exact secret recovery","Core release and host .env configuration","Exact Docker images and recovery metadata"],
                "repository_guidance":"Configure Kopia natively. Keep the repository password and an independent repository copy off the server."}

    @api.post("/api/admin/modules/{ident}/snapshot",status_code=202)
    def module_snapshot(ident: str,payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        if ident not in {"grocy","homebox","notes","meshmonitor","tak","kolibri","media"}:
            raise HTTPException(400,"Application snapshot not yet supported")
        if not payload.confirmed:
            raise HTTPException(409,"Confirm temporary service interruption and exclusive administration")
        try:
            code,result=call("/jobs",{"module":ident,"action":"snapshot"})
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=202:
            raise HTTPException(code if code in (400,409) else 502,result.get("detail","Snapshot request unavailable"))
        return result

    @api.post("/api/admin/modules/{ident}/verify-snapshot",status_code=202)
    def module_verify_snapshot(ident: str,payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        if ident not in {"grocy","homebox","notes","meshmonitor","tak","kolibri","media"}:
            raise HTTPException(400,"Application restore verification not yet supported")
        if not payload.confirmed:
            raise HTTPException(409,"Confirm isolated restore and storage requirements")
        try:
            code,result=call("/jobs",{"module":ident,"action":"verify-snapshot"})
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=202:
            raise HTTPException(code if code in (400,409) else 502,result.get("detail","Restore verification unavailable"))
        return result

    @api.post("/api/admin/backups/content/{ident}/{action}",status_code=202)
    def content_backup(ident: str,action: str,payload: RepositoryConfirmation,request: Request):
        require_admin(request)
        same_origin(request)
        if ident not in {"kiwix","maps","routing","media"} or action not in {"snapshot","verify"}:
            raise HTTPException(400,"Unsupported content backup action")
        if not payload.confirmed:
            raise HTTPException(409,"Confirm content maintenance and native repository access")
        try:
            code,result=call("/jobs",{"module":ident,"action":"content-"+action})
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=202:
            raise HTTPException(code if code in (400,409) else 502,result.get("detail","Content backup unavailable"))
        return result

    @api.get("/api/admin/modules/{ident}/backup-plan")
    def module_backup_plan(ident: str,request: Request):
        require_admin(request)
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}",ident):
            raise HTTPException(400,"Unsupported module")
        try:
            code,result=call("/backup-plan/"+ident)
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=200:
            raise HTTPException(code if code in (404,503) else 502,"Reviewed backup sources unavailable")
        return result

    @api.get("/api/admin/modules/{ident}/versions")
    def module_versions(ident: str,request: Request):
        require_admin(request)
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}",ident):
            raise HTTPException(400,"Unsupported module")
        try:
            code,result=call("/versions/"+ident)
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=200:
            raise HTTPException(code if code in (404,503) else 502,"Local module version information unavailable")
        return result

    @api.post("/api/admin/modules/{ident}/release-check")
    def module_release_check(ident: str,request: Request):
        require_admin(request)
        same_origin(request)
        if recovery_core_only or recovery_offline:
            raise HTTPException(409,"Upstream release discovery unavailable during recovery")
        if ident not in module_releases.SOURCES:
            raise HTTPException(404,"No reviewed upstream release source")
        try:code,local=call("/versions/"+ident)
        except WorkerUnavailable:raise HTTPException(503,"Module manager unavailable") from None
        if code!=200 or not isinstance(local,dict):
            raise HTTPException(503,"Local module version information unavailable")
        try:result=module_releases.discover(ident,local)
        except ValueError:raise HTTPException(503,"Cannot check upstream releases right now") from None
        result["runtime_version"]=module_releases.runtime_version(ident,local)
        # A newer published release is advisory. Check the fixed image
        # naming convention through the worker; failure preserves notes.
        if result["comparison"]=="newer":
            result["image_review"]={"status":"unavailable","update_available":False,"backup_supported":False}
            try:
                code,image=call("/native-release-image-check",{"module":ident,"version":result["latest_version"]},timeout=45)
                if code==200 and isinstance(image,dict) and type(image.get("update_available")) is bool:
                    result["image_review"]=image
            except WorkerUnavailable:pass
        return result

    @api.post("/api/admin/modules/{ident}/registry-check")
    def module_registry_check(ident: str,request: Request):
        require_admin(request)
        same_origin(request)
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}",ident):
            raise HTTPException(400,"Unsupported module")
        try:
            code,result=call("/registry-check",{"module":ident},timeout=45)
        except WorkerUnavailable:
            raise HTTPException(503,"Module manager unavailable")
        if code!=200:
            raise HTTPException(code if code in (400,503) else 502,result.get("detail","Registry check unavailable"))
        return result

    @api.get("/native-setup/{ident}")
    def native_setup_page(ident: str, request: Request):
        require_admin(request)
        if ident not in {"homebox", "grocy", "media", "kolibri", "notes"}:
            raise HTTPException(404, "Unsupported native setup")
        if recovery_core_only or recovery_offline:
            raise HTTPException(409, "Native setup is unavailable in restricted recovery mode")
        return FileResponse(ROOT / "native-setup.html")

    @api.get("/native-setup.js")
    def native_setup_script():
        return FileResponse(ROOT / "native-setup.js", media_type="text/javascript")

    @api.post("/api/admin/modules/{ident}/native-setup")
    async def native_setup_account(ident: str, request: Request):
        require_admin(request)
        same_origin(request)
        rate_limit()
        if ident not in {"homebox", "grocy", "media", "kolibri", "notes"}:
            raise HTTPException(400, "Unsupported native setup")
        # Stream a small body and never return validation input or native errors.
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 4096:
                raise HTTPException(413, "Native setup request too large")
        try:
            payload = json.loads(body)
            validate_native(ident, payload)
        except (ValueError, TypeError, UnicodeError):
            raise HTTPException(400, "Check native setup fields, password length and trusted-LAN confirmation") from None
        maintenance_idle()
        try:
            code, modules = call("/modules")
            module = next((m for m in modules if m.get("id") == ident), None) if code == 200 and isinstance(modules, list) else None
        except (WorkerUnavailable, TypeError, AttributeError):
            raise HTTPException(503, "Module manager unavailable") from None
        if not module or module.get("status") != "running" or module.get("shared"):
            raise HTTPException(409, "Start the application in local-only mode before native setup")
        try:
            return await asyncio.to_thread(prepare_native, ident, payload)
        except NativeSetupError as exc:
            raise HTTPException(409, str(exc)) from None

    class AutoUpdateSelection(BaseModel):
        module: str = Field(min_length=1,max_length=40)
        enabled: bool = Field(strict=True)
        backup: bool = Field(strict=True)
        confirmed: bool = Field(strict=True)

    @api.get("/api/admin/application-update-policy")
    def application_update_policy(request: Request):
        require_admin(request)
        try:
            with db() as con:rows=auto_updates.policies(con)
        except (ValueError,TypeError,sqlite3.Error):
            raise HTTPException(409,"Automatic update settings unavailable") from None
        return {"applications":rows,"available":sorted(auto_updates.MODULES),
                "interval":"weekly","execution_enabled":not (recovery_core_only or recovery_offline)}

    @api.post("/api/admin/application-update-policy")
    def configure_application_update(payload: AutoUpdateSelection,request: Request):
        require_admin(request)
        same_origin(request)
        if not payload.confirmed or recovery_core_only or recovery_offline or payload.module not in auto_updates.MODULES:
            raise HTTPException(409,"Confirm supported application, backup choice and possible downtime")
        if payload.enabled:
            try:code,modules=call("/modules")
            except WorkerUnavailable:raise HTTPException(503,"Module manager unavailable") from None
            if code!=200 or not isinstance(modules,list) or not any(m.get("id")==payload.module and m.get("status")=="running" for m in modules):
                raise HTTPException(409,"Start the application before enabling automatic updates")
        try:
            with db() as con:return auto_updates.configure(con,payload.module,payload.enabled,payload.backup)
        except (ValueError,TypeError,sqlite3.Error):
            raise HTTPException(409,"Automatic update settings unavailable or current update pending") from None

    class ModuleActionOptions(BaseModel):
        version: str | None = Field(default=None,max_length=64)
        backup: bool | None = Field(default=None,strict=True)

    @api.post("/api/admin/modules/{ident}/{action}", status_code=202)
    def module_action(ident: str, action: str, request: Request, options: ModuleActionOptions | None = None):
        require_admin(request)
        same_origin(request)
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", ident) or action not in {"install","start","stop","restart","update","uninstall","share","unshare","prepare-graph","activate-graph","rollback-graph","archive-original","archive-replacement"} or (action in {"prepare-graph","activate-graph","rollback-graph","archive-original","archive-replacement"} and ident!="routing"):
            raise HTTPException(400, "Unsupported module or action")
        if ident=="routing" and action=="install" and routing_data.needs_region():
            raise HTTPException(409, "Choose a region in Offline Maps and download Routes first.")
        payload={"module":ident,"action":action}
        if action=="update":
            if recovery_core_only or recovery_offline or ident=="routing" or ident not in module_releases.SOURCES:
                raise HTTPException(409,"Native update unavailable")
            if not options or options.version is None or options.backup is None:
                raise HTTPException(409,"Select an upstream version and backup choice")
            try:module_releases.version(options.version,module_releases.SOURCES[ident][2])
            except ValueError:raise HTTPException(400,"Invalid upstream version") from None
            if maintenance() is not None:raise HTTPException(409,"Finish recovery maintenance first")
            maintenance_idle()
            payload.update(version=options.version,backup=options.backup)
        try:
            code, result = call("/jobs",payload)
        except WorkerUnavailable:
            raise HTTPException(503, "Module manager unavailable")
        if code != 202:
            raise HTTPException(code if code in {400,409} else 502, result.get("detail", "Module manager request failed"))
        return result

    @api.post("/api/setup", status_code=201)
    def setup(payload: Setup, request: Request, response: Response):
        same_origin(request)
        rate_limit()
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", payload.username):
            raise HTTPException(400, "Use letters, numbers, dots, hyphens or underscores")
        if len(payload.password) < 12 or not payload.server_name.strip():
            raise HTTPException(400, "Use a nonempty server name and a password of at least 12 characters")
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            if con.execute("SELECT 1 FROM admin").fetchone():
                raise HTTPException(409, "Already configured")
            try:
                token = (data / "setup-token").read_text().strip()
            except OSError:
                raise HTTPException(503, "Setup token unavailable; see installation instructions")
            if not token or not hmac.compare_digest(token.encode(), payload.token.encode()):
                raise HTTPException(403, "Invalid setup token")
            salt = secrets.token_bytes(16)
            con.execute("INSERT INTO admin VALUES (1,?,?,?,?)",
                        (payload.username, salt.hex(), password_hash(payload.password,salt),
                         payload.server_name.strip()))
            issue_session(response, con)
        # The token is invalid once the admin exists, even if unlink fails.
        try:
            (data / "setup-token").unlink()
        except OSError:
            pass
        return {"ok": True}

    @api.post("/api/login")
    def login(payload: Credentials, request: Request, response: Response):
        same_origin(request)
        rate_limit()
        with db() as con:
            row = con.execute("SELECT * FROM admin WHERE id=1").fetchone()
            salt = bytes.fromhex(row["salt"]) if row else b"\x00"*16
            calculated = password_hash(payload.password,salt)
            if not row or not hmac.compare_digest(calculated,row["password_hash"]) or payload.username != row["username"]:
                raise HTTPException(401, "Invalid username or password")
            issue_session(response,con)
        return {"ok": True}

    @api.post("/api/logout")
    def logout(request: Request, response: Response):
        same_origin(request)
        with db() as con:
            token = request.cookies.get(COOKIE,"")
            if token and len(token)<=128:
                con.execute("DELETE FROM sessions WHERE token_hash=?", (digest(token),))
        response.delete_cookie(COOKIE,path="/",secure=secure_cookie,httponly=True,samesite="strict")
        return {"ok": True}

    @api.get("/api/admin/status")
    def admin_status(request: Request):
        if not admin_session(request):
            raise HTTPException(401,"Administrator login required")
        return {"core":"running","module_manager":"compose-worker"}

    return api

app = create_app()

