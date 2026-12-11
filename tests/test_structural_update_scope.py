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
