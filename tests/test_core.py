from fastapi.testclient import TestClient
from core.app import create_app

ORIGIN = {"Origin":"http://testserver"}

def test_setup_login_restart(tmp_path):
    (tmp_path/"setup-token").write_text("one-time-secret")
    creds={"username":"admin","password":"correct horse battery staple"}
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/health").status_code==200
        assert client.get("/api/status").json()["setup_required"]
        assert client.get("/api/admin/status").status_code==401
        assert client.post("/api/admin/modules/kiwix/install",json={},headers=ORIGIN).status_code==401
        setup={**creds,"token":"one-time-secret","server_name":"Family"}
        assert client.post("/api/setup",json=setup).status_code==403
        assert client.post("/api/setup",json={**setup,"token":"wrong"},headers=ORIGIN).status_code==403
        assert client.post("/api/setup",json=setup,headers=ORIGIN).status_code==201
        assert not (tmp_path/"setup-token").exists()
        assert client.post("/api/admin/modules/kiwix/install",json={}).status_code==403
        assert client.get("/api/admin/status").status_code==200
        assert client.post("/api/setup",json=setup,headers=ORIGIN).status_code==409
        assert client.post("/api/logout",json={},headers=ORIGIN).status_code==200
        assert client.get("/api/admin/status").status_code==401
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/api/status").json()["server_name"]=="Family"
        assert client.post("/api/login",json={**creds,"password":"wrong"},headers=ORIGIN).status_code==401
        assert client.post("/api/login",json=creds,headers=ORIGIN).status_code==200
        assert client.get("/api/admin/status").status_code==200
        assert all(m["status"]=="planned" for m in client.get("/api/modules").json())
        assert client.get("/").status_code==200

def test_throttle(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        for _ in range(8):
            assert client.post("/api/login",json={"username":"x","password":"x"},headers=ORIGIN).status_code==401
        assert client.post("/api/login",json={"username":"x","password":"x"},headers=ORIGIN).status_code==429


def test_manifest_catalog_is_generic(tmp_path, monkeypatch):
    from core import app as core_app
    def fake_call(path, payload=None):
        if path == "/modules":
            return 200, [{"id":"new-app","name":"New App","description":"Example","category":"Tools","port":8099,"status":"not installed"}]
        assert payload == {"module":"new-app","action":"install"}
        return 202, {"id":1}
    monkeypatch.setattr(core_app,"call",fake_call)
    (tmp_path/"setup-token").write_text("test-token")
    with TestClient(create_app(tmp_path)) as client:
        assert any(m["id"]=="new-app" and m["installable"] for m in client.get("/api/modules").json())
        setup={"username":"admin","password":"long test password","token":"test-token","server_name":"Test"}
        assert client.post("/api/setup",json=setup,headers=ORIGIN).status_code==201
        assert client.post("/api/admin/modules/new-app/install",json={},headers=ORIGIN).status_code==202


def test_kopia_credentials_are_admin_only(tmp_path, monkeypatch):
    from core import app as core_app
    monkeypatch.setenv("AFTERGRID_ORIGIN","http://127.0.0.1:8080")
    monkeypatch.setattr(core_app,"call",lambda path: (200,{"username":"aftergrid","ui_password":"secret","repository_password":"secret2"}))
    (tmp_path/"setup-token").write_text("test-token")
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/admin/kopia/credentials",json={},headers={"Origin":"http://127.0.0.1:8080"}).status_code==401
        setup={"username":"admin","password":"long test password","token":"test-token","server_name":"Test"}
        assert client.post("/api/setup",json=setup,headers={"Origin":"http://127.0.0.1:8080"}).status_code==201
        assert client.get("/api/admin/kopia/credentials").status_code==405
        assert client.post("/api/admin/kopia/credentials",json={},headers={"Origin":"http://127.0.0.1:8080"}).json()["username"]=="aftergrid"


def test_first_run_selection(tmp_path, monkeypatch):
    from core import app as core_app
    calls=[]
    def fake_call(path,payload=None):
        calls.append((path,payload))
        assert path=="/jobs/batch"
        return 202,{"ids":[1,2]}
    monkeypatch.setattr(core_app,"call",fake_call)
    (tmp_path/"setup-token").write_text("test-token")
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/admin/first-run",json={"modules":[]},headers=ORIGIN).status_code==401
        setup={"username":"admin","password":"long test password","token":"test-token"}
        assert client.post("/api/setup",json=setup,headers=ORIGIN).status_code==201
        assert client.get("/api/status").json()["selection_pending"]
        assert client.post("/api/admin/first-run",json={"modules":[]}).status_code==403
        assert client.post("/api/admin/first-run",json={"modules":["kiwix","kiwix"]},headers=ORIGIN).status_code==400
        assert client.post("/api/admin/first-run",json={"modules":["kiwix","grocy"]},headers=ORIGIN).json()=={"ids":[1,2]}
        assert not client.get("/api/status").json()["selection_pending"]
        assert client.post("/api/admin/first-run",json={"modules":["grocy","kiwix"]},headers=ORIGIN).json()=={"ids":[1,2]}
        assert client.post("/api/admin/first-run",json={"modules":[]},headers=ORIGIN).status_code==409
        assert len(calls)==1

def test_first_run_skip_without_worker(tmp_path):
    (tmp_path/"setup-token").write_text("test-token")
    with TestClient(create_app(tmp_path)) as client:
        setup={"username":"admin","password":"long test password","token":"test-token"}
        assert client.post("/api/setup",json=setup,headers=ORIGIN).status_code==201
        assert client.post("/api/admin/first-run",json={"modules":[]},headers=ORIGIN).json()=={"ids":[]}
        assert not client.get("/api/status").json()["selection_pending"]


def test_sharing_requires_admin(tmp_path, monkeypatch):
    from core import app as core_app
    monkeypatch.setattr(core_app,"call",lambda path,payload=None: (202,{"id":7}))
    (tmp_path/"setup-token").write_text("test-token")
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/admin/modules/homebox/share",json={},headers=ORIGIN).status_code==401
        setup={"username":"admin","password":"long test password","token":"test-token"}
        assert client.post("/api/setup",json=setup,headers=ORIGIN).status_code==201
        assert client.post("/api/admin/modules/homebox/share",json={}).status_code==403
        assert client.post("/api/admin/modules/homebox/share",json={},headers=ORIGIN).json()=={"id":7}


def test_lan_kopia_credentials_require_origin(tmp_path, monkeypatch):
    from core import app as core_app
    origin="http://192.168.10.4:8080"
    monkeypatch.setenv("AFTERGRID_ORIGIN",origin)
    monkeypatch.setattr(core_app,"call",lambda path: (200,{"username":"aftergrid","ui_password":"secret","repository_password":"secret2"}))
    (tmp_path/"setup-token").write_text("test-token")
    with TestClient(create_app(tmp_path)) as client:
        setup={"username":"admin","password":"long test password","token":"test-token"}
        assert client.post("/api/setup",json=setup,headers={"Origin":origin}).status_code==201
        assert client.post("/api/admin/kopia/credentials",json={}).status_code==403
        assert client.post("/api/admin/kopia/credentials",json={},headers={"Origin":origin}).status_code==200


def test_content_catalog_admin_only(tmp_path,monkeypatch):
    from core import app as core_app
    monkeypatch.setattr(core_app,"search_catalog",lambda q,lang,start: {"entries":[],"total":0})
    (tmp_path/"setup-token").write_text("test-token")
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/api/admin/content/catalog").status_code==401
        setup={"username":"admin","password":"long test password","token":"test-token"}
        assert client.post("/api/setup",json=setup,headers=ORIGIN).status_code==201
        assert client.get("/api/admin/content/catalog?q=medicine").json()=={"entries":[],"total":0}
        assert client.get("/api/admin/content/catalog?start=-1").status_code==400
        assert client.get("/api/admin/content/local").status_code==200


def test_local_content_mutation_requires_admin_and_origin(tmp_path,monkeypatch):
    monkeypatch.setenv("AFTERGRID_KIWIX_CONTENT",str(tmp_path))
    (tmp_path/"setup-token").write_text("test-token")
    with TestClient(create_app(tmp_path)) as client:
        body={"name":"../other.zim","action":"remove"}
        assert client.post("/api/admin/content/local",json=body,headers=ORIGIN).status_code==401
        setup={"username":"admin","password":"long test password","token":"test-token"}
        assert client.post("/api/setup",json=setup,headers=ORIGIN).status_code==201
        assert client.post("/api/admin/content/local",json=body).status_code==403
        assert client.post("/api/admin/content/local",json=body,headers=ORIGIN).status_code==409


def test_meshmonitor_credentials_admin_only(tmp_path,monkeypatch):
    from core import app as core_app
    monkeypatch.setenv("AFTERGRID_ORIGIN","http://127.0.0.1:8080")
    monkeypatch.setattr(core_app,"call",lambda path:(200,{"username":"admin","initial_password":"initial-secret"}))
    (tmp_path/"setup-token").write_text("token")
    origin={"Origin":"http://127.0.0.1:8080"}
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/admin/meshmonitor/credentials",json={},headers=origin).status_code==401
        assert client.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=origin).status_code==201
        assert client.post("/api/admin/meshmonitor/credentials",json={}).status_code==403
        assert client.post("/api/admin/meshmonitor/credentials",json={},headers=origin).json()["initial_password"]=="initial-secret"


def test_preparedness_shared_counts_no_private_fields(tmp_path,monkeypatch):
    from core import app as core_app
    root=tmp_path/"kiwix";root.mkdir()
    monkeypatch.setenv("AFTERGRID_KIWIX_CONTENT",str(root))
    monkeypatch.setattr(core_app,"local_inventory",lambda directory:{"files":[{"name":"private-name.zim","indexed":True},{"name":"not-indexed.zim","indexed":False}]})
    monkeypatch.setattr(core_app.MapDownloads,"status",lambda self:{"files":[],"archives":[{"name":"region-private-map.pmtiles"}],"output":"private-log"})
    monkeypatch.setattr(core_app.RoutingDownloads,"status",lambda self:{"graph_ready":True,"detail":"private-detail"})
    monkeypatch.setattr(core_app.Communications,"directory",lambda self:{"plans":[{"name":"private-plan"}],"devices":[{"checked":12},{"checked":None}]})
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/api/preparedness").status_code==403
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.post("/api/admin/households",json={"name":"private-household"},headers=ORIGIN).status_code==200
        c.cookies.clear()
        response=c.get("/api/preparedness")
        assert response.status_code==200 and "private-" not in response.text
        r=response.json()
        assert r["knowledge"]=={"indexed":1,"unindexed":1}
        assert r["navigation"]=={"map_archives":1,"routing_graph_prepared":True,"waypoints":0,"saved_routes":0}
        assert r["communications"]=={"pace_plans":1,"device_records":2,"devices_ever_checked":1}
        assert r["resources"]=={"households":1,"mapped_locations":0}
        def unavailable(directory):raise OSError("private-path")
        monkeypatch.setattr(core_app,"local_inventory",unavailable)
        r=c.get("/api/preparedness").json()
        assert r["knowledge"] is None and r["resources"]["households"]==1
        import xml.etree.ElementTree as ET
        def malformed(directory):raise ET.ParseError("private-library")
        monkeypatch.setattr(core_app,"local_inventory",malformed)
        response=c.get("/api/preparedness")
        assert response.status_code==200 and response.json()["knowledge"] is None
        assert "private-library" not in response.text


def test_version_access_and_manual_update_confirmation(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append((path,payload))
        if path=="/jobs" and payload is None:return 200,[]
        return (200,{"registry_checked":False}) if path.startswith("/versions/") else (202,{"id":1})
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/modules/kiwix/"
    with TestClient(create_app(tmp_path)) as c:
        assert c.get(path+"versions").status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.get(path+"versions").json()=={"registry_checked":False}
        assert c.post(path+"update",json={},headers=ORIGIN).status_code==409
        assert c.post(path+"update",json={"version":"3.8.3","backup":"true"},headers=ORIGIN).status_code==422
        assert c.post(path+"update",json={"version":"3.8.3","backup":False}).status_code==403
        assert c.post("/api/admin/modules/routing/update",json={"version":"3.6.0","backup":False},headers=ORIGIN).status_code==409
        assert c.post(path+"update",json={"version":"3.8.3","backup":False},headers=ORIGIN).status_code==202
        assert calls[-1]==("/jobs",{"module":"kiwix","action":"update","version":"3.8.3","backup":False})


def test_registry_check_requires_admin_and_same_origin(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None,timeout=20):
        calls.append((path,payload,timeout))
        return 200,{"comparison":"unavailable"}
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/modules/kiwix/registry-check"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(path,json={},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.post(path,json={}).status_code==403
        assert c.post(path,json={},headers=ORIGIN).json()=={"comparison":"unavailable"}
        assert calls==[("/registry-check",{"module":"kiwix"},45)]


def test_backup_plans_require_admin(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append(path)
        return 200,{"module":"homebox","snapshot_verified":False}
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as c:
        paths=["/api/admin/backups/core","/api/admin/modules/homebox/backup-plan"]
        assert all(c.get(path).status_code==401 for path in paths)
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        core=c.get(paths[0]).json()
        assert not core["snapshot_verified"] and any("Worker state" in x for x in core["missing"])
        assert c.get(paths[1]).json()["snapshot_verified"] is False
        assert calls==["/backup-plan/homebox"]
        c.cookies.clear()
        assert all(c.get(path).status_code==401 for path in paths)


def test_kopia_repository_admin_and_confirmation(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append((path,payload))
        return (200,{"connection":"not connected","snapshot_verified":False}) if path=="/kopia/status" else (202,{"id":7})
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/api/admin/kopia/status").status_code==401
        assert c.post("/api/admin/kopia/initialize",json={"confirmed":True},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.get("/api/admin/kopia/status").json()["connection"]=="not connected"
        assert c.post("/api/admin/kopia/initialize",json={"confirmed":False},headers=ORIGIN).status_code==409
        assert c.post("/api/admin/kopia/initialize",json={"confirmed":True}).status_code==403
        assert c.post("/api/admin/kopia/initialize",json={"confirmed":True},headers=ORIGIN).status_code==202
        assert calls==[("/kopia/status",None),("/jobs",{"module":"kopia","action":"initialize-repository"})]


def test_snapshot_requires_admin_and_confirmation(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append((path,payload))
        return 202,{"id":5}
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/modules/grocy/snapshot"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.post(path,json={"confirmed":True}).status_code==403
        assert c.post(path,json={"confirmed":False},headers=ORIGIN).status_code==409
        assert c.post("/api/admin/modules/routing/snapshot",json={"confirmed":True},headers=ORIGIN).status_code==400
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==202
        for ident in ("homebox","notes","meshmonitor","tak","kolibri","media"):
            assert c.post("/api/admin/modules/"+ident+"/snapshot",json={"confirmed":True},headers=ORIGIN).status_code==202
        assert calls==[("/jobs",{"module":ident,"action":"snapshot"}) for ident in ("grocy","homebox","notes","meshmonitor","tak","kolibri","media")]


def test_restore_verification_requires_admin_and_confirmation(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append((path,payload))
        return 202,{"id":6}
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/modules/grocy/verify-snapshot"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.post(path,json={"confirmed":True}).status_code==403
        assert c.post(path,json={"confirmed":False},headers=ORIGIN).status_code==409
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==202
        for ident in ("homebox","notes","meshmonitor","tak","kolibri","media"):
            assert c.post("/api/admin/modules/"+ident+"/verify-snapshot",json={"confirmed":True},headers=ORIGIN).status_code==202
        assert calls==[("/jobs",{"module":ident,"action":"verify-snapshot"}) for ident in ("grocy","homebox","notes","meshmonitor","tak","kolibri","media")]


def test_private_core_export_and_cleanup(tmp_path):
    import sqlite3
    from core.backup_export import export_database,clear_export
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as c:
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password","server_name":"Recovery fixture"},headers=ORIGIN).status_code==201
        target=export_database(tmp_path,7)
        assert target.stat().st_mode&0o777==0o700
        assert (target/"core.sqlite3").stat().st_mode&0o777==0o600
        assert (target/"content-metadata.json").stat().st_mode&0o777==0o600
        with sqlite3.connect(target/"core.sqlite3") as db:
            assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
            assert db.execute("SELECT server_name FROM admin").fetchone()==("Recovery fixture",)
            assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()==(0,)
        assert c.get("/api/admin/status").status_code==200
        import pytest
        with pytest.raises(FileExistsError):export_database(tmp_path,8)
        with pytest.raises(RuntimeError):clear_export(tmp_path,8)
        clear_export(tmp_path,7)
        assert not target.exists()

def test_core_snapshot_admin_confirmation(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append((path,payload))
        return 202,{"id":7}
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/backups/core/snapshot"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.post(path,json={"confirmed":True}).status_code==403
        assert c.post(path,json={"confirmed":False},headers=ORIGIN).status_code==409
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==202
        assert calls==[("/jobs",{"module":"kopia","action":"core-snapshot"})]


def test_core_restore_verification_admin_confirmation(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append((path,payload))
        return 202,{"id":8}
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/backups/core/verify-snapshot"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.post(path,json={"confirmed":True}).status_code==403
        assert c.post(path,json={"confirmed":False},headers=ORIGIN).status_code==409
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==202
        assert calls==[("/jobs",{"module":"kopia","action":"core-verify-snapshot"})]


def test_worker_snapshot_admin_confirmation(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append((path,payload))
        return 202,{"id":9}
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/backups/worker/snapshot"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.post(path,json={"confirmed":True}).status_code==403
        assert c.post(path,json={"confirmed":False},headers=ORIGIN).status_code==409
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==202
        assert calls==[("/jobs",{"module":"kopia","action":"worker-snapshot"})]


def test_worker_restore_verification_admin_confirmation(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append((path,payload))
        return 202,{"id":10}
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/backups/worker/verify-snapshot"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.post(path,json={"confirmed":True}).status_code==403
        assert c.post(path,json={"confirmed":False},headers=ORIGIN).status_code==409
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==202
        assert calls==[("/jobs",{"module":"kopia","action":"worker-verify-snapshot"})]


def test_content_backup_scope_and_confirmation(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append((path,payload))
        return 202,{"id":11}
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/backups/content/maps/snapshot"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.post(path,json={"confirmed":True}).status_code==403
        assert c.post(path,json={"confirmed":False},headers=ORIGIN).status_code==409
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==202
        assert c.post("/api/admin/backups/content/maps/verify",json={"confirmed":True},headers=ORIGIN).status_code==202
        assert c.post("/api/admin/backups/content/grocy/snapshot",json={"confirmed":True},headers=ORIGIN).status_code==400
        assert calls==[("/jobs",{"module":"maps","action":"content-snapshot"}),("/jobs",{"module":"maps","action":"content-verify"})]


def test_recovery_inventory_admin_only(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake(path,payload=None):
        calls.append((path,payload))
        return (202,{"id":12}) if payload else (200,{"format":1,"records":[]})
    monkeypatch.setattr(core_app,"call",fake)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/backups/recovery-manifest"
    with TestClient(create_app(tmp_path)) as c:
        assert c.get(path).status_code==401
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=ORIGIN).status_code==201
        assert c.post(path,json={"confirmed":True}).status_code==403
        assert c.post(path,json={"confirmed":False},headers=ORIGIN).status_code==409
        assert c.post(path,json={"confirmed":True},headers=ORIGIN).status_code==202
        assert c.get(path).json()=={"format":1,"records":[]}
        assert calls==[("/jobs",{"module":"kopia","action":"recovery-manifest"}),("/recovery-manifest",None)]


def test_core_only_recovery_login_and_write_guard(tmp_path,monkeypatch):
    (tmp_path/"setup-token").write_text("token")
    creds={"username":"admin","password":"long test password"}
    with TestClient(create_app(tmp_path)) as c:
        assert c.post("/api/setup",json={**creds,"token":"token"},headers=ORIGIN).status_code==201
        assert c.post("/api/admin/households",json={"name":"Recovered household"},headers=ORIGIN).status_code==200
    monkeypatch.setenv("AFTERGRID_RECOVERY_CORE_ONLY","1")
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/api/status").json()["recovery_core_only"] is True
        assert c.post("/api/login",json=creds,headers=ORIGIN).status_code==200
        assert c.get("/api/households").json()["households"][0]["name"]=="Recovered household"
        assert c.post("/api/admin/modules/kiwix/install",json={},headers=ORIGIN).status_code==409
        assert c.post("/api/admin/content/downloads",json={"key":"test"},headers=ORIGIN).status_code==409
        assert c.post("/api/admin/households",json={"name":"New"},headers=ORIGIN).status_code==409
        assert c.post("/api/logout",headers=ORIGIN).status_code==200


def test_offline_recovery_blocks_downloads_and_external_catalog(tmp_path,monkeypatch):
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","1")
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/api/status").json()["recovery_offline"] is True
        assert c.get("/api/admin/content/catalog").status_code==409
        assert c.post("/api/admin/content/downloads",json={},headers=ORIGIN).status_code==409
        assert c.post("/api/admin/modules/kiwix/update",json={},headers=ORIGIN).status_code==409
        assert c.post("/api/admin/modules/kiwix/start",json={},headers=ORIGIN).status_code==401

def test_backup_health_admin_only_and_due_status(tmp_path,monkeypatch):
    from core import app as core_app
    from core.backup_schedule import BackupSchedules
    monkeypatch.setattr(core_app,"call",lambda path:(200,{"sources":[{"key":"core"}],"repository":{"connection":"connected"}}))
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as c:
        path="/api/admin/backups/health"
        assert c.get(path).status_code==401
        assert c.post("/api/setup",json={"username":"admin","password":"long test password","token":"token"},headers=ORIGIN).status_code==201
        schedule=BackupSchedules(tmp_path,lambda:1)
        schedule.configure("core",True,"daily")
        report=c.get(path).json()
        assert report["sources"][0]["schedule"]["status"]=="due; awaiting admission"
        assert report["complete_recovery_certified"] is False

def test_first_run_lost_response_preserves_selection_across_restart(tmp_path,monkeypatch):
    from core import app as core_app
    calls=[]
    def fake_call(path,payload=None):
        assert path=="/jobs/batch"
        calls.append(payload)
        if len(calls)==1:raise core_app.WorkerUnavailable("lost response")
        return 202,{"ids":[11,12]}
    monkeypatch.setattr(core_app,"call",fake_call)
    (tmp_path/"setup-token").write_text("test-token")
    creds={"username":"admin","password":"long test password"}
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/setup",json={**creds,"token":"test-token"},headers=ORIGIN).status_code==201
        assert client.post("/api/admin/first-run",json={"modules":["kiwix","grocy"]},headers=ORIGIN).status_code==503
        assert client.get("/api/status").json()["submitted_selection"]==["grocy","kiwix"]
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/api/status").json()["submitted_selection"] is None
        assert client.post("/api/login",json=creds,headers=ORIGIN).status_code==200
        assert client.post("/api/admin/first-run",json={"modules":[]},headers=ORIGIN).status_code==409
        assert client.post("/api/admin/first-run",json={"modules":["grocy","kiwix"]},headers=ORIGIN).json()=={"ids":[11,12]}
        assert calls[0]["token"]==calls[1]["token"]
        assert not client.get("/api/status").json()["selection_pending"]


def test_installation_summary_is_admin_only(tmp_path,monkeypatch):
    from core import app as core_app
    monkeypatch.setattr(core_app,"call",lambda path: (200,{"applications":[]}))
    (tmp_path/"setup-token").write_text("test-token")
    with TestClient(create_app(tmp_path)) as client:
        path="/api/admin/installation-summary"
        assert client.get(path).status_code==401
        assert client.post("/api/setup",json={"username":"admin","password":"long test password","token":"test-token"},headers=ORIGIN).status_code==201
        assert client.get(path).json()=={"applications":[]}


def test_core_update_claim_blocks_mutations_and_survives_restart(tmp_path,monkeypatch):
    import hashlib,json
    from core import app as core_app
    rows=[{"id":5,"state":"succeeded"}]
    inventory={"manifest_job":5,"records":[{"key":key,"aftergrid_pinned":True,"verification":"isolated","repository_status":"present"} for key in ("core","worker")]}
    checksum=hashlib.sha256(json.dumps(inventory,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    def fake_call(path,payload=None):
        if path=="/jobs":return 200,rows
        if path=="/recovery-manifest":return 200,inventory
        raise AssertionError(path)
    monkeypatch.setattr(core_app,"call",fake_call)
    (tmp_path/"setup-token").write_text("test-token")
    creds={"username":"admin","password":"long test password"}
    claim={"confirmed":True,"candidate_sha256":"a"*64,"inventory_sha256":checksum}
    marker=tmp_path/"recovery-maintenance.json"
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/admin/core-update/claim",json=claim,headers=ORIGIN).status_code==401
        assert client.post("/api/setup",json={**creds,"token":"test-token"},headers=ORIGIN).status_code==201
        marker.write_text(json.dumps({"format":1,"phase":"sealed","modules":[],"manifest_job":5,"inventory_sha256":checksum}))
        assert client.post("/api/admin/core-update/claim",json=claim,headers=ORIGIN).json()["phase"]=="updating"
        cookies=dict(client.cookies)
        assert client.post("/api/admin/recovery-maintenance/release",json={"confirmed":True},headers=ORIGIN).status_code==409
        assert client.post("/api/logout",json={},headers=ORIGIN).status_code==409
    with TestClient(create_app(tmp_path)) as client:
        client.cookies.update(cookies)
        assert client.get("/api/admin/recovery-maintenance").json()["phase"]=="updating"
        assert client.post("/api/login",json=creds,headers=ORIGIN).status_code==409
        assert client.post("/api/admin/modules/kiwix/install",json={},headers=ORIGIN).status_code==409


def test_core_update_dashboard_status_is_read_only_and_admin_only(tmp_path):
    import json
    (tmp_path/"setup-token").write_text("test-token")
    with TestClient(create_app(tmp_path)) as client:
        path="/api/admin/core-update/status"
        assert client.get(path).status_code==401
        assert client.post("/api/setup",json={"username":"admin","password":"long test password","token":"test-token"},headers=ORIGIN).status_code==201
        result=client.get(path).json()
        assert result["phase"]=="idle" and not result["activation_enabled"]
        assert result["affected_services"]==["core","worker"]
        marker=tmp_path/"recovery-maintenance.json"
        marker.write_text(json.dumps({"format":1,"phase":"updating"}))
        result=client.get(path).json()
        assert result["host_reconciliation_required"] and not result["activation_enabled"]
        assert client.post(path,json={},headers=ORIGIN).status_code==409
        marker.write_text("broken")
        assert client.get(path).json()["host_reconciliation_required"]


def test_tailscale_status_admin_origin_and_redaction(tmp_path, monkeypatch):
    from core import app as core_app
    monkeypatch.setenv("AFTERGRID_ORIGIN", "http://127.0.0.1:8080")
    origin = {"Origin": "http://127.0.0.1:8080"}
    calls = []
    payload = {"state": "needs_login", "login_url": "https://login.tailscale.com/a/abc123",
               "Peer": {"private": {}}, "AuthURL": "private"}
    def fake_call(path):
        calls.append(path)
        return 200, payload
    monkeypatch.setattr(core_app, "call", fake_call)
    (tmp_path/"setup-token").write_text("token")
    path = "/api/admin/tailscale/status"
    with TestClient(create_app(tmp_path)) as client:
        assert client.post(path, headers=origin).status_code == 401
        assert client.post("/api/setup", json={"token":"token","username":"admin",
            "password":"long test password"}, headers=origin).status_code == 201
        assert client.post(path).status_code == 403
        assert client.post(path, headers={"Origin":"https://untrusted.example"}).status_code == 403
        assert not calls
        response = client.post(path, headers=origin)
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["Referrer-Policy"] == "no-referrer"
        assert response.json() == {"state":"needs_login","login_url":"https://login.tailscale.com/a/abc123"}
        payload["login_url"] = "https://login.tailscale.com.evil.example/a/abc"
        assert client.post(path, headers=origin).json() == {"state":"needs_login"}
        payload["state"] = "connected"
        assert client.post(path, headers=origin).json() == {"state":"connected"}
        assert calls == ["/tailscale/status"] * 3


def test_tailscale_route_requires_admin_origin_and_explicit_confirmation(tmp_path, monkeypatch):
    from core import app as core_app
    origin = {"Origin": "http://192.168.25.7:8080"}
    monkeypatch.setenv("AFTERGRID_ORIGIN", origin["Origin"])
    calls = []
    def fake_call(path, payload=None):
        calls.append((path, payload))
        if path == "/tailscale/status":
            return 200, {"state":"connected","route":"disabled",
                         "appliance_route":"192.168.25.7/32","private_key":"secret"}
        return 202, {"id":42}
    monkeypatch.setattr(core_app, "call", fake_call)
    (tmp_path/"setup-token").write_text("token")
    base = "/api/admin/tailscale/route/"
    with TestClient(create_app(tmp_path)) as client:
        assert client.post(base+"enable", json={"confirmed":True}, headers=origin).status_code == 401
        assert client.post("/api/setup", json={"token":"token","username":"admin",
            "password":"long test password"}, headers=origin).status_code == 201
        assert client.post(base+"enable", json={"confirmed":True}).status_code == 403
        assert client.post(base+"enable", json={"confirmed":False}, headers=origin).status_code == 400
        assert client.post(base+"arbitrary", json={"confirmed":True}, headers=origin).status_code == 400
        assert calls == []
        response = client.post("/api/admin/tailscale/status", headers=origin)
        assert response.json() == {"state":"connected","route":"disabled","appliance_route":"192.168.25.7/32"}
        for action in ("enable", "disable"):
            assert client.post(base+action, json={"confirmed":True}, headers=origin).status_code == 202
        assert calls == [("/tailscale/status", None),
                         ("/jobs", {"module":"tailscale","action":"enable-remote-access"}),
                         ("/jobs", {"module":"tailscale","action":"disable-remote-access"})]


def test_raw_zim_upload_requires_admin_origin_and_ready_reader(tmp_path,monkeypatch):
    from core import app as core_app, downloads
    from xml.etree import ElementTree as ET
    root=tmp_path/"kiwix";root.mkdir()
    monkeypatch.setenv("AFTERGRID_KIWIX_CONTENT",str(root))
    running=False
    def worker(path,payload=None):
        if path=="/modules":
            return 200,[{"id":"kiwix","status":"running" if running else "stopped","dependencies":[]}]
        raise core_app.WorkerUnavailable("fixture")
    def index(directory,name):
        tree=ET.ElementTree(ET.Element("library"))
        ET.SubElement(tree.getroot(),"book",id="fixture",path=name)
        tree.write(directory/"library.xml")
    monkeypatch.setattr(core_app,"call",worker)
    monkeypatch.setattr(downloads,"index_archive",index)
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/content/import?name=fixture.zim"
    body=b"ZIM\x04fixture"
    with TestClient(create_app(tmp_path)) as client:
        assert client.post(path,content=body,headers=ORIGIN).status_code==401
        setup={"username":"admin","password":"long test password","token":"token"}
        assert client.post("/api/setup",json=setup,headers=ORIGIN).status_code==201
        assert client.post(path,content=body).status_code==403
        assert client.post(path,content=body,headers=ORIGIN).status_code==409
        running=True
        assert client.post(path,content=body,headers={"Origin":"http://other.test"}).status_code==403
        assert client.post(path,content=body,headers={**ORIGIN,"Content-Length":str(len(body)+1)}).status_code==409
        assert not list(root.iterdir())
        assert client.post(path,content=b"nope",headers=ORIGIN).status_code==409
        (tmp_path/"content-backup-job").write_text("123")
        assert client.post(path,content=body,headers=ORIGIN).status_code==409
        (tmp_path/"content-backup-job").unlink()
        assert not list(root.iterdir())
        assert client.post(path,content=body,headers=ORIGIN).json()=={"name":"fixture.zim","size_bytes":len(body)}
        assert (root/"fixture.zim").read_bytes()==body
        assert client.get("/api/admin/content/local").json()["files"][0]["indexed"]
        assert client.post(path,content=body,headers=ORIGIN).status_code==409
        assert (root/"fixture.zim").read_bytes()==body

def test_guided_routing_retry_summary():
    from core.app import map_request_summary
    job = dict(stage="failed", worker_id="first", route_token="original", target="tiles")
    data = dict(estimate_token="original", verified_dataset={"region": "li"},
                graph_ready=True, selected_slot="tiles", slot="region.osm.pbf",
                selected_graph_source=dict(slot="tiles", source_slot="region.osm.pbf"))
    assert map_request_summary(job, lambda: data)["stage"] == "complete"
    assert job["stage"] == "failed"
    for change in (dict(graph_ready=False), dict(selected_slot="tiles-next"),
                   dict(selected_graph_source=None), dict(verified_dataset=None),
                   dict(slot="incoming.osm.pbf"),
                   dict(selected_graph_source=dict(slot="tiles", source_slot="incoming.osm.pbf"))):
        assert map_request_summary(job, lambda: {**data, **change}) == job
    newer = {**data, "estimate_token": "new"}
    assert map_request_summary(job, lambda: newer) == {"stage": "idle"}
    assert map_request_summary(job, lambda: {**newer, "verified_dataset": None}) == job
    for unchanged in (dict(stage="failed"), {**job, "stage": "prepare"}, {**job, "stage": "complete"}):
        assert map_request_summary(unchanged, None) == unchanged
