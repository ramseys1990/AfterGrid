"""Terminal update cleanup is narrow, preserves evidence and never force removes."""
import json
import pytest
import core_update as update

DIGEST="b"*64
COMMIT="a"*40
IMAGE="sha256:"+"c"*64
CID="d"*64

@pytest.fixture
def terminal(tmp_path,monkeypatch):
    root=tmp_path/"installed";(root/"data/core").mkdir(parents=True)
    staging=tmp_path/"staging";staging.mkdir()
    candidate=staging/(COMMIT+"-"+"e"*12);candidate.mkdir()
    stage=root/(".core-update-source-"+DIGEST[:20]);stage.mkdir()
    def write(path,value):update.write_private_json(path,value)
    seal={"format":1,"phase":"sealed","modules":[],"core_update_outcome":"promoted","core_update_candidate_sha256":DIGEST}
    marker=root/"data/core/recovery-maintenance.json"
    write(marker,seal)
    plan={"commit":COMMIT,"configuration":{},"candidate":{name:{"image":IMAGE} for name in ("core","worker")},
          "previous":{name:{"image":IMAGE} for name in ("core","worker")}}
    write(candidate/"candidate.json",plan)
    write(candidate/"production-dispatch.json",{"format":1,"phase":"promoted","candidate_sha256":DIGEST})
    write(candidate/"promotion.json",{"format":1,"phase":"promoted","candidate_sha256":DIGEST,
          "disposable_only":False,"source_stage":str(stage)})
    write(stage/"source-transition.json",{"root":str(root),"candidate_sha256":DIGEST,"phase":"promoted",
          "sources":{name:{"candidate":"expected","previous":"old"} for name in ("core","worker")}})
    write(staging/"browser-candidate.json",{"candidate":candidate.name,"candidate_sha256":DIGEST})
    write(staging/"browser-approval.json",{})
    monkeypatch.setattr(update,"PRODUCTION_EXECUTION_ENABLED",True)
    monkeypatch.setattr(update,"ROOT",root)
    monkeypatch.setattr(update,"browser_staging",lambda:staging)
    monkeypatch.setattr(update,"browser_candidate",lambda path=None:(candidate,DIGEST))
    monkeypatch.setattr(update,"source_tree_digest",lambda path:"expected")
    monkeypatch.setattr(update,"check_scope",lambda *a:{})
    monkeypatch.setattr(update,"live_core",lambda root:{name:{"image":IMAGE} for name in ("core","worker")})
    calls=[]
    monkeypatch.setattr(update,"retire_executor",lambda *a:calls.append(a))
    return staging,candidate,marker,seal,calls

def test_terminal_cleanup_archives_pointer_and_can_finish_after_interruption(terminal):
    staging,candidate,marker,seal,calls=terminal
    result=update.browser_cleanup(DIGEST)
    assert result=={"outcome":"promoted","candidate_sha256":DIGEST,"retired":True}
    assert calls==[("prepare",COMMIT,IMAGE),("apply",DIGEST,IMAGE)]
    assert not (staging/"browser-candidate.json").exists()
    assert not (staging/"browser-approval.json").exists()
    assert (staging/("browser-completed-"+DIGEST+".json")).is_file()
    assert (candidate/"candidate.json").is_file() and (candidate/"promotion.json").is_file()
    assert json.loads(marker.read_text())==seal
    assert update.browser_cleanup(DIGEST)==result

@pytest.mark.parametrize("change",["marker","journal","source","executor"])
def test_cleanup_refuses_uncertain_outcome(terminal,monkeypatch,change):
    staging,candidate,marker,seal,calls=terminal
    if change=="marker":marker.write_text(json.dumps({**seal,"phase":"updating"}))
    if change=="journal":(candidate/"production-dispatch.json").write_text(json.dumps(
        {"format":1,"phase":"requires_inspection","candidate_sha256":DIGEST}))
    if change=="source":monkeypatch.setattr(update,"source_tree_digest",lambda path:"unknown")
    if change=="executor":
        def refuse(*a):raise ValueError("Executor not completed")
        monkeypatch.setattr(update,"retire_executor",refuse)
    with pytest.raises(ValueError):update.browser_cleanup(DIGEST)
    assert (staging/"browser-candidate.json").exists()
    assert marker.exists() and not calls


@pytest.mark.parametrize("wrong", [None,"source","image"])
def test_cleanup_rolled_back_requires_previous_identity(terminal,monkeypatch,wrong):
    staging,candidate,marker,seal,calls=terminal
    stage=update.ROOT/(".core-update-source-"+DIGEST[:20])
    previous="sha256:"+"e"*64
    seal["core_update_outcome"]="rolled_back"
    marker.write_text(json.dumps(seal))
    for name in ("production-dispatch.json","promotion.json"):
        path=candidate/name
        row=json.loads(path.read_text());row["phase"]="rolled_back"
        path.write_text(json.dumps(row))
    plan_path=candidate/"candidate.json"
    plan=json.loads(plan_path.read_text())
    plan["previous"]={name:{"image":previous} for name in ("core","worker")}
    plan_path.write_text(json.dumps(plan))
    transition_path=stage/"source-transition.json"
    transition=json.loads(transition_path.read_text());transition["phase"]="restored"
    transition_path.write_text(json.dumps(transition))
    monkeypatch.setattr(update,"source_tree_digest",lambda path:"expected" if wrong=="source" else "old")
    monkeypatch.setattr(update,"live_core",lambda root:{name:{"image":IMAGE if wrong=="image" else previous} for name in ("core","worker")})
    if wrong:
        with pytest.raises(ValueError):update.browser_cleanup(DIGEST)
        assert not calls and (staging/"browser-candidate.json").exists()
    else:
        result={"outcome":"rolled_back","candidate_sha256":DIGEST,"retired":True}
        assert update.browser_cleanup(DIGEST)==result
        assert calls==[("prepare",COMMIT,previous),("apply",DIGEST,previous)]
        assert update.browser_cleanup(DIGEST)==result
        assert json.loads(marker.read_text())==seal
        assert (candidate/"promotion.json").is_file()
        assert not (staging/"browser-approval.json").exists()

@pytest.mark.parametrize("changed",[None,"running","wrong-image","wrong-argument","wrong-name","failed"])
def test_retire_only_exact_exited_helper(monkeypatch,changed):
    record={"Id":CID,"Name":"/aftergrid-reviewed-apply","Image":IMAGE,
            "Config":{"Entrypoint":["python3"],"Cmd":["/app/core_update_tools.py","--browser-apply",DIGEST]},
            "State":{"Status":"exited","Running":False,"ExitCode":0}}
    if changed=="running":record["State"]["Running"]=True
    if changed=="failed":record["State"]["ExitCode"]=1
    if changed=="wrong-image":record["Image"]="sha256:"+"f"*64
    if changed=="wrong-name":record["Name"]="/unrelated"
    if changed=="wrong-argument":record["Config"]["Cmd"][-1]="f"*64
    calls=[]
    def docker(*args,**kwargs):
        if args[0]=="ps":return CID
        if args[:2]==("container","inspect"):return json.dumps([record])
        calls.append(args);return CID
    monkeypatch.setattr(update.assets,"docker",docker)
    if changed:
        with pytest.raises(ValueError):update.retire_executor("apply",DIGEST,IMAGE)
        assert not calls
    else:
        update.retire_executor("apply",DIGEST,IMAGE)
        assert calls==[("container","rm",CID)]
