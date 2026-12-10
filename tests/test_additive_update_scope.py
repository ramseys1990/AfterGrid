"""Scope classification is intentionally separate from activation."""
import json
import shutil

import pytest
import core_update as update


def module(root,name):
    directory=root/name
    directory.mkdir()
    (directory/"module.yaml").write_text(json.dumps({"id":name,"name":name,"dependencies":[]}))
    (directory/"compose.yaml").write_text("services: {}\n")
    (directory/"README.md").write_text("Documentation\n")
    return directory


@pytest.fixture
def trees(tmp_path):
    installed=tmp_path/"installed"
    installed.mkdir()
    module(installed,"maps")
    module(installed,"kiwix")
    candidate=tmp_path/"candidate"
    shutil.copytree(installed,candidate)
    return installed,candidate


def test_unchanged(trees):
    assert update.classify_module_scope(*trees)=={
        "kind":"unchanged","added_modules":[],"documentation":[]}


def test_new_optional_module_and_documentation(trees):
    installed,candidate=trees
    before=update.tree_hashes(installed)
    module(candidate,"tailscale")
    (candidate/"maps/README.md").write_text("New map instructions\n")
    assert update.classify_module_scope(*trees)=={
        "kind":"additive","added_modules":["tailscale"],"documentation":["maps/README.md"]}
    assert update.tree_hashes(installed)==before
    assert not (installed/"tailscale").exists()


@pytest.mark.parametrize("path",["maps/compose.yaml","maps/module.yaml","maps/start.sh","README.md"])
def test_existing_runtime_or_top_level_change_refused(trees,path):
    _,candidate=trees
    (candidate/path).write_text("changed")
    with pytest.raises(ValueError,match="runtime changes"):
        update.classify_module_scope(*trees)


def test_documentation_cannot_become_executable(trees):
    _,candidate=trees
    (candidate/"maps/README.md").chmod(0o755)
    with pytest.raises(ValueError,match="runtime changes"):
        update.classify_module_scope(*trees)


def test_removal_refused(trees):
    _,candidate=trees
    shutil.rmtree(candidate/"kiwix")
    with pytest.raises(ValueError,match="removal"):
        update.classify_module_scope(*trees)


@pytest.mark.parametrize("name",["community-test","Invalid"])
def test_reserved_or_invalid_new_module_refused(trees,name):
    _,candidate=trees
    module(candidate,name)
    with pytest.raises(ValueError,match="identity"):
        update.classify_module_scope(*trees)


def test_incomplete_new_module_refused(trees):
    _,candidate=trees
    (candidate/"new").mkdir()
    with pytest.raises(ValueError,match="Incomplete"):
        update.classify_module_scope(*trees)


@pytest.mark.parametrize("manifest",['{"id":"maps"}','{"id":"new","id":"new"}','not json'])
def test_new_module_identity_or_manifest_refused(trees,manifest):
    _,candidate=trees
    directory=module(candidate,"new")
    (directory/"module.yaml").write_text(manifest)
    with pytest.raises(ValueError,match="manifest|identity"):
        update.classify_module_scope(*trees)


def test_symlink_refused(trees):
    _,candidate=trees
    (candidate/"maps/alias").symlink_to(candidate/"maps/compose.yaml")
    with pytest.raises(ValueError,match="symlink"):
        update.classify_module_scope(*trees)


def test_existing_scope_gate_remains_strict(trees,tmp_path):
    installed,candidate=trees
    left=tmp_path/"left";left.mkdir()
    right=tmp_path/"right";right.mkdir()
    shutil.copytree(installed,left/"modules")
    shutil.copytree(candidate,right/"modules")
    for root in (left,right):
        (root/"compose.yaml").write_text("services: {}")
        (root/".env").write_text("FIXTURE=1")
    module(right/"modules","new")
    assert update.classify_module_scope(left/"modules",right/"modules")["kind"]=="additive"
    with pytest.raises(ValueError,match="Module changes"):
        update.check_scope(left,right)
