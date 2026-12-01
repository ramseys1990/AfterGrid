from pathlib import Path
from types import SimpleNamespace
import pytest
from worker import worker,portable_reader as reader

@pytest.fixture
def env(tmp_path,monkeypatch):
    monkeypatch.setattr(worker,"STATE",tmp_path)
    monkeypatch.setattr(worker,"MODULES",Path(__file__).resolve().parents[1]/"modules")
    monkeypatch.setattr(worker,"RECOVERY_CORE_ONLY",False)
    monkeypatch.setattr(worker,"RECOVERY_OFFLINE",False)
    monkeypatch.setattr(reader.shutil,"disk_usage",lambda _:SimpleNamespace(free=30*1024**3))
    worker.init()
    return tmp_path

def proof():
    return {"platform":"linux/amd64","manifest_digest":"sha256:"+"a"*64,
            "image_id":"sha256:"+"b"*64,"diff_ids":["sha256:"+"c"*64]}

def test_reader_slot_and_interruption(env):
    assert reader.status(env)["import"]=={"size_bytes":None,"interrupted":False}
    with reader.stage(env,"import",3) as out:out.write(b"zip")
    assert reader.status(env)["import"]["size_bytes"]==3
    with pytest.raises(ValueError):
        with reader.stage(env,"import",3):pass
    reader.clear(env,"import")
    with pytest.raises(RuntimeError):
        with reader.stage(env,"import",3) as out:
            out.write(b"x");raise RuntimeError("interrupted")
    assert reader.status(env)["import"]["size_bytes"] is None

def test_selected_reader_no_pull_and_recovery_policy(env,monkeypatch):
    assert reader.selection(env,worker.MODULES) is None
    assert not (env/"portable-reader").exists()
    ref=reader.reference(worker.MODULES)
    monkeypatch.setattr(reader.admission,"exact_image",lambda ident,evidence:ident)
    reader.select(env,ref,proof())
    path,_=reader.selection(env,worker.MODULES)
    assert str(path) in worker.command("kiwix","config","-q")
    cmd=worker.command("kiwix","up","-d","--pull","never")
    assert str(path) in cmd and "--no-build" in cmd
    with pytest.raises(ValueError):worker.command("kiwix","up","-d")
    assert str(path) not in worker.command("kiwix","pull")
    assert str(path) not in worker.command("grocy","config","-q")
    path.write_text("{}")
    with pytest.raises(ValueError):worker.command("kiwix","up","-d","--pull","never")

def test_worker_import_job_uses_existing_lifecycle_without_pull(env,monkeypatch):
    with reader.stage(env,"import",3) as out:out.write(b"zip")
    with pytest.raises(ValueError):worker.enqueue_reader_transfer({"action":"import","confirmed":False})
    monkeypatch.setattr(worker,"state",lambda ident:"not installed")
    calls=[]
    monkeypatch.setattr(worker,"check_install_ports",lambda ident:calls.append(("ports",ident)))
    monkeypatch.setattr(reader.package,"import_package",lambda *a,**kw:proof())
    monkeypatch.setattr(reader.admission,"exact_image",lambda ident,evidence:ident)
    monkeypatch.setattr(worker,"run",lambda job,ident,*args:calls.append(args))
    monkeypatch.setattr(worker,"wait_ready",lambda ident:calls.append(("ready",ident)))
    job=worker.enqueue_reader_transfer({"action":"import","confirmed":True})
    with pytest.raises(ValueError):worker.reader_transfer_idle()
    worker.execute(worker.jobs()[0])
    row=worker.jobs()[0]
    assert row["id"]==job and row["state"]=="succeeded" and row["completed"]==4
    assert calls==[("ports","kiwix"),("config","-q"),("up","-d","--wait","--wait-timeout","90","--pull","never","--no-build"),("ready","kiwix")]
    assert reader.selection(env,worker.MODULES)[1]==proof()
    worker.reader_transfer_idle()
