"""First bounded structural scope, without activation or Docker writes."""
from pathlib import Path
import pytest
import core_update as update

COMPOSE=Path(__file__).resolve().parents[1]/"compose.yaml"

@pytest.fixture
def files(tmp_path):
    old=tmp_path/"old.yaml";new=tmp_path/"new.yaml"
    old.write_bytes(COMPOSE.read_bytes());new.write_bytes(old.read_bytes())
    return old,new

def change(files,old,new):
    path=files[1]
    data=path.read_text()
    assert data.count(old)==1
    path.write_text(data.replace(old,new))

def test_unchanged_compose(files):
    assert update.classify_compose_scope(*files)=={"kind":"unchanged","healthcheck":{}}

def test_bounded_core_and_worker_healthcheck_timing(files):
    change(files,"      interval: 10s\n","      interval: 12s\n")
    change(files,"      retries: 10\n","      retries: 8\n")
    assert update.classify_compose_scope(*files)=={
        "kind":"healthcheck-timing","healthcheck":{
            "core":{"interval":{"previous":"10s","candidate":"12s"}},
            "worker":{"retries":{"previous":"10","candidate":"8"}}}}
    assert files[0].read_bytes()==COMPOSE.read_bytes()

@pytest.mark.parametrize("old,new",[
    ("      interval: 10s\n","      interval: 31s\n"),
    ("      interval: 10s\n","      interval: 01s\n"),
    ("      interval: 10s\n","      interval: 10\n"),
    ("      retries: 10\n","      retries: 0\n"),
    ("      retries: 10\n","      retries: 10s\n"),
    ("      start_period: 5s\n","      start_period: 65s\n"),
    ("    build: ./core\n","    build: ./other\n"),
    ("      - ./data/core:/data\n","      - ./other:/data\n"),
    ("      AFTERGRID_DATA: /data\n","      AFTERGRID_DATA: /other\n"),
    ("      - ./modules:/modules:ro\n","      - ./modules:/modules:rw\n"),
    ("    name: aftergrid-apps\n","    name: different\n"),
    ("    healthcheck:\n      test: [\"CMD\", \"python\",","    healthcheck:\n      test: [\"CMD\", \"other\","),
    ("      start_period: 5s\n","      start_period: 5s\n      interval: 9s\n"),
    ("      start_period: 5s\n","      start_period: 5s\n  extra:\n    image: example.invalid/extra\n"),
    ("      start_period: 5s\n",""),
])
def test_unreviewed_compose_change_refused(files,old,new):
    change(files,old,new)
    with pytest.raises(ValueError):
        update.classify_compose_scope(*files)

def test_symlink_refused(files):
    files[1].unlink()
    files[1].symlink_to(files[0])
    with pytest.raises(ValueError,match="Invalid structural Compose"):
        update.classify_compose_scope(*files)

def test_existing_scope_guard_still_refuses_compose_change(tmp_path):
    root=tmp_path/"old";candidate=tmp_path/"new"
    for path in (root,candidate):
        path.mkdir()
        (path/"modules").mkdir()
        (path/"compose.yaml").write_bytes(COMPOSE.read_bytes())
    (root/".env").write_text("FIXTURE=1")
    change((root/"compose.yaml",candidate/"compose.yaml"),"      interval: 10s\n","      interval: 12s\n")
    assert update.classify_compose_scope(root/"compose.yaml",candidate/"compose.yaml")["kind"]=="healthcheck-timing"
    with pytest.raises(ValueError,match="Compose changes"):
        update.check_scope(root,candidate,allow_additive=True)


@pytest.fixture
def staged(tmp_path):
    import shutil
    root=tmp_path/"root";root.mkdir()
    candidate=tmp_path/"candidate";candidate.mkdir()
    source=candidate/"source";source.mkdir()
    for directory in (root,source):
        (directory/"modules").mkdir()
        (directory/"compose.yaml").write_bytes(COMPOSE.read_bytes())
        for name in ("core","worker"):
            (directory/name).mkdir()
            (directory/name/"fixture.txt").write_text(str(directory))
    (root/".env").write_text("FIXTURE=1")
    change((root/"compose.yaml",source/"compose.yaml"),"      interval: 10s\n","      interval: 12s\n")
    config=update.check_scope(root,source,allow_structural=True)
    plan={"root":str(root),"configuration":config,"source_sha256":update.candidate_source_digest(source)}
    update.write_private_json(candidate/"candidate.json",plan)
    stage=update.stage_source_transition(root,candidate)
    return root,candidate,stage,plan


def test_structural_promotion_and_rollback(staged):
    root,candidate,stage,plan=staged
    record=update.read_json_private(stage/"source-transition.json")
    assert record["compose"]=={"previous":plan["configuration"]["compose_sha256"],
                               "candidate":plan["configuration"]["candidate_compose_sha256"]}
    assert update.check_plan_scope(root,candidate,plan)
    assert update.source_transition(root,stage,True)["phase"]=="promoted"
    assert update.check_plan_scope(root,candidate,plan,promoted=True)
    assert update.candidate_source_digest(root)==plan["source_sha256"]
    assert update.source_transition(root,stage,True)["phase"]=="promoted"
    assert update.source_transition(root,stage,False)["phase"]=="restored"
    assert update.check_plan_scope(root,candidate,plan)
    assert (root/"compose.yaml").read_bytes()==COMPOSE.read_bytes()
    assert update.source_transition(root,stage,False)["phase"]=="restored"


@pytest.mark.parametrize("forward",[True,False])
def test_interrupted_compose_move(staged,forward):
    root,candidate,stage,plan=staged
    (root/"compose.yaml").rename(stage/"old/compose.yaml")
    assert update.source_transition(root,stage,forward)["phase"]==("promoted" if forward else "restored")
    assert update.check_plan_scope(root,candidate,plan,promoted=forward)


def test_compose_drift_refuses_before_other_source_moves(staged):
    root,candidate,stage,plan=staged
    path=root/"compose.yaml"
    path.write_text(path.read_text()+"# local change\n")
    old_core=update.source_tree_digest(root/"core")
    with pytest.raises(ValueError,match="Unknown Compose arrangement"):
        update.source_transition(root,stage,True)
    assert update.source_tree_digest(root/"core")==old_core
    assert not (stage/"old/core").exists()


def test_running_healthcheck_must_match_reviewed_values(staged,monkeypatch):
    import json
    root,candidate,stage,plan=staged
    actual={"core":{"container":"fixture"}}
    value={"Interval":12*10**9}
    monkeypatch.setattr(update.assets,"docker",lambda *args:json.dumps(value))
    update.verify_structural_health(actual,plan,promoted=True)
    with pytest.raises(ValueError,match="Running healthcheck differs"):
        update.verify_structural_health(actual,plan,promoted=False)
    value["Interval"]=10*10**9
    update.verify_structural_health(actual,plan,promoted=False)
    with pytest.raises(ValueError,match="Running healthcheck differs"):
        update.verify_structural_health(actual,plan,promoted=True)
