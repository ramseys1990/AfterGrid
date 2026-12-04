from contextlib import contextmanager
import sqlite3

import pytest

from core import auto_updates as a
from core.worker_client import WorkerUnavailable


@pytest.fixture
def db(tmp_path):
    @contextmanager
    def connect():
        con=sqlite3.connect(tmp_path/"core.sqlite3")
        try:
            with con:yield con
        finally:con.close()
    with connect() as con:a.init(con)
    return connect


def policy(db,module="grocy"):
    with db() as con:return a.policies(con)[module]


def enable(db,module="grocy",backup=True,now=100):
    with db() as con:a.configure(con,module,True,backup,now=now)


@pytest.fixture
def upstream(monkeypatch):
    result={"comparison":"newer","installed_matches_reference":True,"latest_version":"4.7.1-ls353"}
    monkeypatch.setattr(a.module_releases,"discover",lambda ident,local:result)
    return result


class Worker:
    def __init__(self):
        self.jobs=[]
        self.calls=[]
        self.status="running"
        self.image={"status":"available","update_available":True,"backup_supported":True}
        self.lose=False
    def __call__(self,path,payload=None,timeout=20):
        self.calls.append((path,payload))
        if path=="/jobs" and payload is None:return 200,self.jobs
        if path=="/modules":return 200,[{"id":"grocy","status":self.status}]
        if path=="/versions/grocy":return 200,{"manual_update_supported":True}
        if path=="/native-release-image-check":return 200,self.image
        if path=="/jobs":
            self.jobs.append({"id":9,"module":"grocy","action":"update","state":"queued"})
            if self.lose:raise WorkerUnavailable("lost response")
            return 202,{"id":9}
        pytest.fail(path)
    def dispatches(self):
        return [p for path,p in self.calls if path=="/jobs" and p is not None]


def test_off_by_default_and_first_due_after_week(db):
    worker=Worker()
    a.tick(db,worker,lambda:None,now=100+a.WEEK)
    assert not worker.calls
    enable(db)
    a.tick(db,worker,lambda:None,now=99+a.WEEK)
    assert not worker.dispatches()
    with db() as con:
        for ident in ("routing","tak","community-test"):
            with pytest.raises(ValueError):a.configure(con,ident,True,True)


@pytest.mark.parametrize("backup",[True,False])
def test_dispatch_existing_shared_job_and_record_completion(db,upstream,backup):
    enable(db,backup=backup)
    worker=Worker()
    now=100+3*a.WEEK
    a.tick(db,worker,lambda:None,now=now)
    assert worker.dispatches()==[{"module":"grocy","action":"update","version":"4.7.1-ls353","backup":backup}]
    assert policy(db)=={"enabled":True,"backup":backup,"next_due":now+a.WEEK,"job":9,"result":"queued"}
    a.tick(db,worker,lambda:None,now=now+a.WEEK)
    assert len(worker.dispatches())==1
    worker.jobs[0]["state"]="succeeded"
    a.tick(db,worker,lambda:None,now=now+1)
    assert policy(db)["result"]=="succeeded"


@pytest.mark.parametrize("state",["failed","interrupted","missing"])
def test_failed_or_unconfirmed_job_pauses(db,upstream,state):
    enable(db)
    worker=Worker()
    now=100+a.WEEK
    a.tick(db,worker,lambda:None,now=now)
    if state=="missing":worker.jobs.clear()
    else:worker.jobs[0]["state"]=state
    a.tick(db,worker,lambda:None,now=now+a.WEEK)
    assert not policy(db)["enabled"]
    assert policy(db)["result"]==("unknown" if state=="missing" else state)
    assert len(worker.dispatches())==1


def test_lost_response_and_crash_do_not_retry(db,upstream):
    enable(db)
    worker=Worker()
    worker.lose=True
    now=100+a.WEEK
    a.tick(db,worker,lambda:None,now=now)
    assert policy(db)["result"]=="unknown" and not policy(db)["enabled"]
    a.tick(db,worker,lambda:None,now=now+a.WEEK)
    assert len(worker.dispatches())==1
    enable(db,now=now)
    with db() as con:
        row=a.policies(con)["grocy"]
        row["result"]="dispatching"
        a.save(con,"grocy",row)
    a.tick(db,lambda *args:pytest.fail("uncertain dispatch"),lambda:None,now=now+a.WEEK)
    assert policy(db)["result"]=="unknown" and not policy(db)["enabled"]


def test_busy_and_stopped_apps_are_not_updated(db,upstream):
    enable(db)
    worker=Worker()
    worker.jobs=[{"id":1,"state":"running"}]
    now=100+a.WEEK
    a.tick(db,worker,lambda:pytest.fail("busy"),now=now)
    assert policy(db)["next_due"]==now
    worker.jobs.clear()
    worker.status="stopped"
    a.tick(db,worker,lambda:None,now=now)
    assert policy(db)["result"]=="not running" and not worker.dispatches()
    worker.status="not installed"
    a.tick(db,worker,lambda:None,now=now+a.WEEK)
    assert not policy(db)["enabled"] and not worker.dispatches()


def test_unavailable_backup_never_falls_back_to_skip(db,upstream):
    enable(db)
    worker=Worker()
    worker.image["backup_supported"]=False
    a.tick(db,worker,lambda:None,now=100+a.WEEK)
    assert policy(db)["result"]=="backup unavailable" and not policy(db)["enabled"]
    assert not worker.dispatches()


def test_no_newer_release_or_unconfirmed_image(db,upstream):
    enable(db)
    worker=Worker()
    upstream["comparison"]="current"
    now=100+a.WEEK
    a.tick(db,worker,lambda:None,now=now)
    assert policy(db)["result"]=="current" and not worker.dispatches()
    upstream["comparison"]="newer"
    worker.image["status"]="platform_unconfirmed"
    a.tick(db,worker,lambda:None,now=now+a.WEEK)
    assert policy(db)["result"]=="check unavailable" and not worker.dispatches()


def test_disable_does_not_cancel_queued_job(db,upstream):
    enable(db)
    worker=Worker()
    now=100+a.WEEK
    a.tick(db,worker,lambda:None,now=now)
    with db() as con:
        with pytest.raises(ValueError):a.configure(con,"grocy",True,False,now=now)
        a.configure(con,"grocy",False,True,now=now)
    assert policy(db)["job"]==9 and not policy(db)["enabled"]
    worker.jobs[0]["state"]="succeeded"
    a.tick(db,worker,lambda:None,now=now+1)
    assert policy(db)["result"]=="succeeded" and not worker.dispatches()[1:]


def test_admin_policy_permissions_and_managed_recovery_export(tmp_path,monkeypatch):
    import importlib
    from fastapi.testclient import TestClient
    from core.backup_export import export_database, clear_export
    from core.downloads import Downloads
    app=importlib.import_module("core.app")
    data=tmp_path/"data";data.mkdir()
    content=tmp_path/"content";content.mkdir()
    monkeypatch.setenv("AFTERGRID_KIWIX_CONTENT",str(content))
    monkeypatch.setattr(Downloads,"loop",lambda self:None)
    (data/"setup-token").write_text("token")
    worker=Worker()
    monkeypatch.setattr(app,"call",worker)
    headers={"Origin":"http://testserver"}
    path="/api/admin/application-update-policy"
    payload={"module":"grocy","enabled":True,"backup":False,"confirmed":True}
    with TestClient(app.create_app(data)) as client:
        assert client.get(path).status_code==401
        assert client.post(path,headers=headers,json=payload).status_code==401
        assert client.post("/api/setup",headers=headers,json={"username":"admin","password":"disposable test password","token":"token","server_name":"Fixture"}).status_code==201
        assert client.get(path).json()["applications"]=={}
        assert client.post(path,json=payload).status_code==403
        assert client.post(path,headers=headers,json={**payload,"confirmed":False}).status_code==409
        assert client.post(path,headers=headers,json={**payload,"module":"routing"}).status_code==409
        worker.status="stopped"
        assert client.post(path,headers=headers,json=payload).status_code==409
        worker.status="running"
        assert client.post(path,headers=headers,json=payload).json()["enabled"] is True
        assert client.get(path).json()["applications"]["grocy"]["backup"] is False
        assert not worker.dispatches()
        folder=export_database(data,1)
        try:
            with sqlite3.connect(folder/"core.sqlite3") as con:
                assert a.policies(con)["grocy"]["enabled"] is False
                assert a.policies(con)["grocy"]["job"] is None
            assert client.get(path).json()["applications"]["grocy"]["enabled"] is True
        finally:clear_export(data,1)
        assert client.post(path,headers=headers,json={**payload,"enabled":False}).json()["enabled"] is False
        assert not worker.dispatches()
