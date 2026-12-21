import pytest
from worker import worker


@pytest.fixture
def routing_job(tmp_path,monkeypatch):
    monkeypatch.setattr(worker,"STATE",tmp_path)
    worker.init()
    with worker.db() as conn:
        job=conn.execute("INSERT INTO jobs(module,action,state,stage,created) VALUES('routing','prepare-graph','running','Build',1)").lastrowid
    return job


def test_worker_dispatches_only_fixed_builder(monkeypatch):
    calls=[]
    monkeypatch.setattr(worker,"RECOVERY_OFFLINE",False)
    monkeypatch.setattr(worker,"RECOVERY_CORE_ONLY",False)
    monkeypatch.setattr(worker,"run_routing_builder",lambda job,slot,**kw:calls.append((job,slot,kw["budget"])))
    for slot in ("initial","candidate"):
        worker.run(9,"routing",*worker.routing_command("build.sh",slot))
    assert calls==[(9,"initial","auto"),(9,"candidate","auto")]


def test_durable_ownership_and_clear(routing_job,monkeypatch):
    token="a"*32
    cid="b"*64
    monkeypatch.setattr(worker,"command",lambda ident:["docker","compose"])
    monkeypatch.setattr(worker,"compose_env",lambda *a,**k:{})
    def run(compose,invoke,output,slot,**callbacks):
        callbacks["persist_token"](token)
        with worker.db() as conn:
            assert tuple(conn.execute("SELECT job,token,container_id FROM routing_builder").fetchone())==(routing_job,token,None)
        callbacks["record_id"](token,cid)
        with worker.db() as conn:
            assert conn.execute("SELECT container_id FROM routing_builder").fetchone()[0]==cid
        output("native progress")
        callbacks["clear_token"](token)
    monkeypatch.setattr(worker.routing_builder_lifecycle,"run_builder",run)
    worker.run_routing_builder(routing_job,"candidate")
    with worker.db() as conn:
        assert conn.execute("SELECT count(*) FROM routing_builder").fetchone()[0]==0
        assert "native progress" in conn.execute("SELECT log FROM jobs WHERE id=?",(routing_job,)).fetchone()[0]


def test_restart_reconciliation_requires_settled_launch(routing_job,monkeypatch):
    token="a"*32
    cid="b"*64
    with worker.db() as conn:
        conn.execute("INSERT INTO routing_builder VALUES(1,?,?,NULL)",(routing_job,token))
    calls=[]
    def reconcile(invoke,t,expected_id=None):
        calls.append((t,expected_id))
        return False
    monkeypatch.setattr(worker.routing_builder_lifecycle,"reconcile_builder",reconcile)
    with pytest.raises(RuntimeError,match="launch not confirmed"):
        worker.reconcile_routing_builder()
    with worker.db() as conn:
        assert conn.execute("SELECT token FROM routing_builder").fetchone()[0]==token
        conn.execute("UPDATE routing_builder SET container_id=?",(cid,))
    worker.reconcile_routing_builder()
    assert calls==[(token,None),(token,cid)]
    with worker.db() as conn:
        assert conn.execute("SELECT count(*) FROM routing_builder").fetchone()[0]==0


def test_build_only_override_is_ephemeral(routing_job,monkeypatch):
    import json
    from pathlib import Path
    from worker.routing_builder_lifecycle import GIB
    monkeypatch.setattr(worker,"command",lambda ident:["docker","compose","--file","reviewed-image.json"])
    monkeypatch.setattr(worker,"compose_env",lambda *a,**k:{})
    seen=[]
    def run(compose,invoke,output,slot,**options):
        path=Path(compose[-1])
        assert compose[:-4]==("compose","--file","reviewed-image.json")
        assert compose[-4]=="--file" and Path(compose[-3]).name=="routing-build.yaml"
        assert compose[-2]=="--file"
        assert json.loads(path.read_text())=={"services":{"routing":{"mem_limit":4*GIB,"memswap_limit":4*GIB,"restart":"no"}}}
        assert options["budget"]==4*GIB
        seen.append(path)
    monkeypatch.setattr(worker.routing_builder_lifecycle,"run_builder",run)
    worker.run_routing_builder(routing_job,"candidate",budget=4*GIB)
    assert len(seen)==1 and not seen[0].exists()


def test_internal_auto_trial_retains_or_caps_inspected_source(routing_job,monkeypatch):
    from worker.routing_budget_selection import GIB,SMALL_ENVELOPE_BYTES
    monkeypatch.setattr(worker,"command",lambda ident:["docker","compose"])
    monkeypatch.setattr(worker,"compose_env",lambda *a,**k:{})
    monkeypatch.setattr(worker,"RECOVERY_OFFLINE",False)
    monkeypatch.setattr(worker,"RECOVERY_CORE_ONLY",False)
    sizes=iter([None,SMALL_ENVELOPE_BYTES,SMALL_ENVELOPE_BYTES+1])
    monkeypatch.setattr(worker.routing_budget_selection,"inspect_source",lambda *a:next(sizes))
    calls=[]
    monkeypatch.setattr(worker.routing_builder_lifecycle,"run_builder",
                        lambda *a,**kw:calls.append((kw["budget"],kw["source_bytes"])))
    worker.run_routing_builder(routing_job,"initial",budget="auto")
    assert not calls
    worker.run_routing_builder(routing_job,"candidate",budget="auto")
    worker.run_routing_builder(routing_job,"candidate",budget="auto")
    assert calls==[(2*GIB,SMALL_ENVELOPE_BYTES),(4*GIB,SMALL_ENVELOPE_BYTES+1)]
