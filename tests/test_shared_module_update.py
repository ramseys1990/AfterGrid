"""One Compose update path; no module-specific migration or approval."""
import json
import pytest
from worker import worker as w


@pytest.mark.parametrize("ident,reference,version,target",[
    ("grocy","lscr.io/linuxserver/grocy:v4.7.1-ls352","4.7.1-ls353","lscr.io/linuxserver/grocy:v4.7.1-ls353"),
    ("homebox","ghcr.io/sysadminsmedia/homebox:0.27.1","0.28.0","ghcr.io/sysadminsmedia/homebox:0.28.0"),
    ("tailscale","ghcr.io/tailscale/tailscale:v1.106.4@sha256:"+"a"*64,"1.106.5","ghcr.io/tailscale/tailscale:v1.106.5"),
])
@pytest.mark.parametrize("backup",[False,True])
@pytest.mark.parametrize("failure",[None,"pull","backup","up"])
def test_shared_update(tmp_path,monkeypatch,ident,reference,version,target,backup,failure):
    if failure=="backup" and not backup:pytest.skip("no backup requested")
    monkeypatch.setattr(w,"STATE",tmp_path)
    monkeypatch.setattr(w,"RECOVERY_OFFLINE",False)
    monkeypatch.setattr(w,"RECOVERY_CORE_ONLY",False)
    w.init()
    monkeypatch.setattr(w,"catalog",lambda:{ident:{"id":ident}})
    monkeypatch.setattr(w,"state",lambda ident:"running")
    def versions(name):
        selected=w.selected_module_image(name)
        return {"services":[{"service":name,"configured_image":selected or reference,"comparison":"matches local target"}]}
    monkeypatch.setattr(w,"version_report",versions)
    events=[]
    def run(job,name,*args,image_override=None):
        events.append(args[0])
        assert name==ident
        if args[0]=="pull":
            assert json.loads(image_override.read_text())=={"services":{ident:{"image":target}}}
        if args[0]==failure:raise RuntimeError("fixture failure")
    def capture(job,name,**kw):
        events.append("backup")
        assert kw=={"finalize":False}
        if failure=="backup":raise RuntimeError("fixture failure")
    monkeypatch.setattr(w,"run",run)
    monkeypatch.setattr(w,"snapshot_application",capture)
    monkeypatch.setattr(w,"wait_ready",lambda ident:events.append("ready"))
    if ident=="tailscale":
        assert not w.update_backup_supported(ident)
        if backup:
            # Device identity is never copied into a portable backup.
            with pytest.raises(ValueError,match="backup choice"):
                w.enqueue(ident,"update",version=version,backup=True)
            assert not events
            with w.db() as conn:
                assert conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]==0
            return
    job=w.enqueue(ident,"update",version=version,backup=backup)
    with w.db() as conn:row=conn.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone()
    w.execute(row)
    with w.db() as conn:state=conn.execute("SELECT state FROM jobs WHERE id=?",(job,)).fetchone()["state"]
    assert state==("failed" if failure else "succeeded")
    if failure in {"pull","backup"}:
        assert w.selected_module_image(ident) is None and "up" not in events
    else:
        assert w.selected_module_image(ident)==target
        path=w.module_image_override(ident)
        assert json.loads(path.read_text())=={"services":{ident:{"image":target}}}
        path.unlink()
        assert json.loads(w.module_image_override(ident).read_text())=={"services":{ident:{"image":target}}}
    if failure is None:assert events==(["pull","backup","up","ready"] if backup else ["pull","up","ready"])


def test_reject_arbitrary_images_and_unsupported_modules(monkeypatch):
    monkeypatch.setattr(w,"RECOVERY_OFFLINE",False)
    monkeypatch.setattr(w,"RECOVERY_CORE_ONLY",False)
    monkeypatch.setattr(w,"state",lambda ident:"running")
    monkeypatch.setattr(w,"version_report",lambda ident:{"services":[{"service":ident,"configured_image":"ghcr.io/sysadminsmedia/homebox:1.0.0"}]})
    for ident,version in [("homebox","evil/image:1.1.0"),("homebox","1.0.0"),("routing","1.1.0"),("community-example","1.1.0")]:
        with pytest.raises(ValueError):w.module_update_target(ident,version)
