import json
from types import SimpleNamespace
import pytest
from worker import worker as w


def test_selection_persists_and_failed_update_blocks_lifecycle(tmp_path,monkeypatch):
    monkeypatch.setattr(w,"STATE",tmp_path)
    monkeypatch.setattr(w,"RECOVERY_OFFLINE",False)
    w.init()
    assert w.grocy_override() is None
    evidence={"image":w.GROCY_TARGET,"previous":w.GROCY_PREVIOUS,"snapshot_id":"a"*32}
    with w.db() as conn:
        job=conn.execute("INSERT INTO jobs(module,action,state,stage,created) VALUES ('grocy','grocy-update','failed','failed',0)").lastrowid
        conn.execute("INSERT INTO update_preparations(job,request,evidence) VALUES (?,?,?)",(job,"{}",json.dumps(evidence)))
    path=w.grocy_override()
    assert json.loads(path.read_text())=={"services":{"grocy":{"image":w.GROCY_REFERENCE}}}
    path.unlink()
    assert w.grocy_override()==path
    for action in ("start","restart","install","share","grocy-update","update","snapshot","uninstall"):
        with pytest.raises(ValueError):w.grocy_update_admission("grocy",action)
    w.grocy_update_admission("grocy","stop")
    with w.db() as conn:conn.execute("UPDATE jobs SET state='succeeded' WHERE id=?",(job,))
    w.grocy_update_admission("grocy","start")
    with pytest.raises(ValueError):w.grocy_update_admission("grocy","grocy-update")


def test_exact_amd64_offer(monkeypatch):
    monkeypatch.setattr(w,"RECOVERY_CORE_ONLY",False)
    monkeypatch.setattr(w,"RECOVERY_OFFLINE",False)
    monkeypatch.setattr(w,"grocy_update_record",lambda:None)
    row={"service":"grocy","configured_image":w.GROCY_BASE,"installed_image_ids":[w.GROCY_PREVIOUS]}
    monkeypatch.setattr(w,"version_report",lambda ident:{"services":[row]})
    monkeypatch.setattr(w,"state",lambda ident:"running")
    monkeypatch.setattr(w,"kopia_status",lambda:{"connection":"connected"})
    monkeypatch.setattr(w.subprocess,"run",lambda *a,**kw:SimpleNamespace(stdout="linux/amd64"))
    assert w.grocy_update_offer()["status"]=="ready"
    row["installed_image_ids"]=["sha256:"+"b"*64]
    assert w.grocy_update_offer()["status"]=="unavailable"
    row["installed_image_ids"]=[w.GROCY_PREVIOUS]
    monkeypatch.setattr(w.subprocess,"run",lambda *a,**kw:SimpleNamespace(stdout="linux/arm64"))
    assert w.grocy_update_offer()["status"]=="unavailable"


def test_backup_failure_never_selects_candidate(monkeypatch):
    events=[]
    monkeypatch.setattr(w,"grocy_update_offer",lambda:{"status":"ready"})
    monkeypatch.setattr(w,"change",lambda *a,**kw:None)
    monkeypatch.setattr(w,"log",lambda *a:None)
    monkeypatch.setattr(w.subprocess,"run",lambda *a,**kw:None)
    monkeypatch.setattr(w,"exact_local_image",lambda *a:None)
    monkeypatch.setattr(w,"run",lambda job,ident,*args:events.append(args[0]))
    monkeypatch.setattr(w,"cleanly_stopped",lambda ident:True)
    monkeypatch.setattr(w,"native_snapshot",lambda ident,protect:"a"*32)
    monkeypatch.setattr(w,"wait_ready",lambda ident:events.append("ready"))
    monkeypatch.setattr(w,"db",lambda:pytest.fail("Candidate selected after failed backup"))
    def fail(*a,**kw):raise RuntimeError("verification failed")
    monkeypatch.setattr(w,"verify_snapshot",fail)
    with pytest.raises(RuntimeError,match="verification failed"):w.guided_grocy_update(1)
    assert events==["stop","start","ready"]


@pytest.mark.parametrize("extra,expected", [
    ({"backup_confirmed":True},202),
    ({},400),
    ({"backup_confirmed":False},400),
    ({"backup_confirmed":1},400),
    ({"backup_confirmed":True,"image":"arbitrary"},400),
])
def test_guided_update_worker_request_contract(monkeypatch,extra,expected):
    import io
    monkeypatch.setattr(w,"RECOVERY_CORE_ONLY",False)
    calls=[]
    def enqueue(*args):
        calls.append(args)
        return 42
    monkeypatch.setattr(w,"enqueue",enqueue)
    body=json.dumps({"module":"grocy","action":"grocy-update",**extra}).encode()
    responses=[]
    request=SimpleNamespace(path="/jobs",headers={"Content-Length":str(len(body))},
                            rfile=io.BytesIO(body),send_json=lambda status,value:responses.append((status,value)))
    w.Handler.do_POST(request)
    assert responses[0][0]==expected
    assert calls==([("grocy","grocy-update",True,None,False)] if expected==202 else [])
