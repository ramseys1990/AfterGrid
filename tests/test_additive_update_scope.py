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


@pytest.fixture
def staged(trees,tmp_path):
    installed,candidate=trees
    module(candidate,"tailscale")
    (candidate/"maps/README.md").write_text("Updated documentation\n")
    (installed/"kiwix/README.md").unlink()
    (candidate/"kiwix/README.md").write_text("New documentation\n")
    stage=tmp_path/"stage";stage.mkdir()
    record=update.stage_additive_modules(installed,candidate,stage)
    return installed,candidate,stage,record


def test_in_place_promotion_and_rollback(staged):
    installed,candidate,stage,record=staged
    runtime=installed/"maps/compose.yaml"
    original_inode=runtime.stat().st_ino
    module_inode=(installed/"maps").stat().st_ino
    original=update.tree_hashes(installed)
    assert not (installed/"tailscale").exists()
    assert update.transition_additive_modules(installed,stage,record,True)==record
    assert update.tree_hashes(installed)==update.tree_hashes(candidate)
    assert runtime.stat().st_ino==original_inode
    assert (installed/"maps").stat().st_ino==module_inode
    assert update.transition_additive_modules(installed,stage,record,True)==record
    assert update.transition_additive_modules(installed,stage,record,False)==record
    assert update.tree_hashes(installed)==original
    assert runtime.stat().st_ino==original_inode
    assert (installed/"maps").stat().st_ino==module_inode
    assert update.transition_additive_modules(installed,stage,record,False)==record


@pytest.mark.parametrize("forward",[True,False])
def test_interrupted_readme_rename_reconciles(staged,forward):
    installed,candidate,stage,record=staged
    original=update.tree_hashes(installed)
    # Crash after parking the old README, before moving the new file.
    live=installed/"maps/README.md"
    old=stage/"old/modules/maps/README.md"
    live.rename(old)
    assert update.transition_additive_modules(installed,stage,record,forward)==record
    assert update.tree_hashes(installed)==(update.tree_hashes(candidate) if forward else original)


def test_drift_refused_before_any_move(staged):
    installed,candidate,stage,record=staged
    (installed/"kiwix/compose.yaml").write_text("unexpected local edit")
    before=update.tree_hashes(installed)
    with pytest.raises(ValueError,match="Unrelated module source changed"):
        update.transition_additive_modules(installed,stage,record,True)
    assert update.tree_hashes(installed)==before
    assert not (installed/"tailscale").exists()


def test_unknown_destination_not_overwritten(staged):
    installed,candidate,stage,record=staged
    module(installed,"tailscale")
    (installed/"tailscale/README.md").write_text("unrelated")
    before=update.tree_hashes(installed)
    with pytest.raises(ValueError,match="Unknown module source arrangement"):
        update.transition_additive_modules(installed,stage,record,True)
    assert update.tree_hashes(installed)==before


def test_staged_content_tamper_refused(staged):
    installed,candidate,stage,record=staged
    (stage/"new/modules/maps/README.md").write_text("unexpected staged edit")
    before=update.tree_hashes(installed)
    with pytest.raises(ValueError,match="Unknown module source arrangement"):
        update.transition_additive_modules(installed,stage,record,True)
    assert update.tree_hashes(installed)==before


def test_path_escape_refused(staged):
    installed,candidate,stage,record=staged
    record["entries"][0]["path"]="../unrelated"
    with pytest.raises(ValueError,match="Invalid additive module identity"):
        update.transition_additive_modules(installed,stage,record,True)


def test_existing_source_journal_covers_additive_modules(tmp_path,trees):
    installed,proposed=trees
    root=tmp_path/"root";root.mkdir()
    candidate=tmp_path/"candidate-update";candidate.mkdir()
    source=candidate/"source";source.mkdir()
    shutil.copytree(installed,root/"modules")
    module(proposed,"tailscale")
    (proposed/"maps/README.md").write_text("Updated documentation")
    shutil.copytree(proposed,source/"modules")
    for directory in (root,source):
        (directory/"compose.yaml").write_text("services: {}")
        for name in ("core","worker"):
            (directory/name).mkdir()
            (directory/name/"fixture.txt").write_text(str(directory))
    (root/".env").write_text("FIXTURE=1")
    runtime=root/"modules/maps/compose.yaml"
    inode=runtime.stat().st_ino
    configuration=update.check_scope(root,source,allow_additive=True)
    assert configuration["additive"]["added_modules"]==["tailscale"]
    plan={"root":str(root),"configuration":configuration,
          "source_sha256":update.candidate_source_digest(source)}
    update.write_private_json(candidate/"candidate.json",plan)
    assert update.check_plan_scope(root,candidate,plan)
    stage=update.stage_source_transition(root,candidate)
    record=update.read_json_private(stage/"source-transition.json")
    assert record["modules"]["entries"]
    assert update.source_transition(root,stage,True)["phase"]=="promoted"
    assert update.check_plan_scope(root,candidate,plan,promoted=True)
    assert update.candidate_source_digest(root)==plan["source_sha256"]
    assert runtime.stat().st_ino==inode
    assert update.source_transition(root,stage,False)["phase"]=="restored"
    assert update.check_plan_scope(root,candidate,plan)
    assert not (root/"modules/tailscale").exists()
    assert runtime.stat().st_ino==inode
