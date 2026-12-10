"""Browser release selection is narrow and disabled until separately released."""
import pytest
import core_update as update
from worker import worker


def test_browser_release_gate_never_touches_docker(monkeypatch):
    monkeypatch.setattr(update,"PRODUCTION_EXECUTION_ENABLED",False)
    monkeypatch.setattr(update.assets,"docker",lambda *a,**k:pytest.fail("Unexpected Docker call"))
    monkeypatch.setattr(update.assets,"real_directory",lambda *a:pytest.fail("Unexpected host access"))
    assert update.browser_status()["activation_enabled"] is False
    assert worker.core_update_request("status")["activation_enabled"] is False
    for operation in ("prepare","apply"):
        with pytest.raises(ValueError,match="not released"):
            worker.core_update_request(operation,{})
    with pytest.raises(ValueError,match="not approved"):
        update.browser_prepare("a"*40)


def test_only_exact_reviewed_release_is_offered(monkeypatch):
    monkeypatch.setattr(update,"PRODUCTION_EXECUTION_ENABLED",True)
    def row(version):return {"version":version,"archive_sha256":"b"*64,"source_sha256":"c"*64}
    monkeypatch.setattr(update,"APPROVED_CORE_RELEASES",{
        "a"*40:row("1.2.0"),"b"*40:row("1.10.0"),
        "c"*40:{"archive_sha256":"d"*64,"source_sha256":"c"*64},
        "main":row("9.0.0"),"d"*40:row("01.2.0"),"e"*40:row("1.3.0-dev"),
        "f"*40:{**row("1.3.0"),"archive_sha256":"bad"},
        "1"*40:row("1.4.0"),"2"*40:row("1.4.0")})
    assert update.browser_releases()==["b"*40,"a"*40]
    monkeypatch.setattr(update,"browser_approval",lambda:None)
    monkeypatch.setattr(update,"browser_candidate",lambda:(_ for _ in ()).throw(FileNotFoundError()))
    status=update.browser_status()
    assert status["release_versions"]=={"b"*40:"1.10.0","a"*40:"1.2.0"}
    assert status["activation_enabled"] is True


def test_worker_refuses_path_url_or_extra_fields_before_docker(monkeypatch):
    # The worker uses the packaged tool module; patch that exact import.
    from worker import core_update_tools as tools
    monkeypatch.setattr(tools,"PRODUCTION_EXECUTION_ENABLED",True)
    monkeypatch.setattr(tools,"browser_releases",lambda:["a"*40])
    monkeypatch.setattr(worker,"ROOT",str(tools.ROOT))
    monkeypatch.setattr(worker,"RECOVERY_CORE_ONLY",False)
    monkeypatch.setattr(worker,"RECOVERY_OFFLINE",False)
    monkeypatch.setattr(tools.assets,"docker",lambda *a,**k:pytest.fail("Unexpected Docker call"))
    for body in ({"commit":"main"},{"commit":"a"*40,"url":"https://example.invalid"},{"commit":"/tmp/file"}):
        with pytest.raises(ValueError):worker.core_update_request("prepare",body)
    for body in ({"candidate_sha256":"../../etc"},{"candidate_sha256":"a"*64,"command":"shell"}):
        with pytest.raises(ValueError):worker.core_update_request("apply",body)


def test_browser_apply_refuses_stale_confirmation(monkeypatch):
    monkeypatch.setattr(update,"browser_candidate",lambda:(None,"a"*64))
    monkeypatch.setattr(update,"execute_reviewed_update",lambda *a,**k:pytest.fail("Unexpected execution"))
    with pytest.raises(ValueError,match="Confirmed candidate changed"):
        update.browser_apply("b"*64)


def test_dynamic_offer_cache_is_explicit_and_status_is_offline(tmp_path,monkeypatch):
    root=tmp_path/"installed";(root/"core").mkdir(parents=True)
    (root/"core/VERSION").write_text("1.0.0\n")
    staging=tmp_path/"staging";staging.mkdir(mode=0o700)
    record={"version":"1.1.0","commit":"a"*40,"archive_sha256":"b"*64,
            "source_sha256":"c"*64,"asset_id":42,"size":123,"approval_commit":"d"*40}
    monkeypatch.setattr(update,"ROOT",root)
    monkeypatch.setattr(update,"STAGING",staging)
    monkeypatch.setattr(update,"browser_staging",lambda:staging)
    monkeypatch.setattr(update,"PRODUCTION_EXECUTION_ENABLED",True)
    monkeypatch.setattr(update,"browser_candidate",lambda:(_ for _ in ()).throw(FileNotFoundError()))
    monkeypatch.setattr(update.release_approval,"resolve",lambda version:record)
    assert update.browser_discover()=={"activation_enabled":True,"approved_version":"1.1.0"}
    assert (staging/"browser-approval.json").stat().st_mode & 0o777==0o600
    monkeypatch.setattr(update.release_approval,"resolve",lambda *a:pytest.fail("Status attempted network access"))
    status=update.browser_status()
    assert status["release_versions"]=={"a"*40:"1.1.0"} and status["activation_enabled"]
    (root/"core/VERSION").write_text("1.1.0\n")
    assert update.browser_status()["releases"]==[]
    (root/"core/VERSION").write_text("1.0.0\n")
    def fail(*a):raise ValueError("Unavailable")
    monkeypatch.setattr(update.release_approval,"resolve",fail)
    with pytest.raises(ValueError,match="Unavailable"):update.browser_discover()
    assert not (staging/"browser-approval.json").exists()
    assert not update.browser_status()["activation_enabled"]


def test_dynamic_prepare_uses_exact_cached_offer(tmp_path,monkeypatch):
    record={"version":"1.1.0","commit":"a"*40,"archive_sha256":"b"*64,
            "source_sha256":"c"*64,"asset_id":42,"size":123,"approval_commit":"d"*40}
    candidate=tmp_path/("a"*40+"-"+"e"*12);candidate.mkdir()
    (candidate/"candidate.json").write_text("{}")
    monkeypatch.setattr(update,"browser_staging",lambda:tmp_path)
    monkeypatch.setattr(update,"browser_offer_records",lambda:{"a"*40:record})
    events=[]
    def prepare(commit,expected_record):
        assert commit=="a"*40 and expected_record==record
        events.append("prepare")
        return candidate
    monkeypatch.setattr(update,"prepare_published_release",prepare)
    monkeypatch.setattr(update,"production_scope",lambda *a:events.append("scope"))
    monkeypatch.setattr(update,"retain_previous",lambda *a:events.append("retain"))
    update.browser_prepare("a"*40)
    assert events==["prepare","scope","retain"]
    receipt=update.read_json_private(tmp_path/"browser-candidate.json")
    assert receipt["candidate"]==candidate.name
    assert receipt["candidate_sha256"]==update.assets.sha256_file(candidate/"candidate.json")
    with pytest.raises(ValueError,match="Existing candidate"):update.browser_prepare("a"*40)


@pytest.mark.parametrize("exc,expected",[
    (ValueError("Release approval changed during download"),"approval_changed"),
    (ValueError("Core release approval unavailable: secret URL"),"approval_unavailable"),
    (ValueError("Release archive integrity mismatch"),"archive_invalid"),
    (ValueError("Installed configuration changed"),"configuration_changed"),
    (ValueError("Module changes require a separately reviewed upgrade"),"scope_incompatible"),
    (ValueError("Compose changes require a separately reviewed upgrade"),"scope_incompatible"),
    (ValueError("Private root-owned update staging required"),"staging_invalid"),
    (ValueError("Worker state still in use"),"inspection_required"),
    (OSError(28,"private file path"),"storage_full"),
    (TimeoutError("private address"),"download_failed"),
    (ValueError("secret password or token"),"unknown"),
])
def test_browser_failure_codes_never_return_raw_errors(exc,expected):
    assert update.browser_failure_code(exc)==expected


def test_browser_failure_marker_accepts_only_fixed_code():
    prefix=update.BROWSER_FAILURE_PREFIX
    assert update.read_browser_failure_marker("private log\n"+prefix+"storage_full\nprivate stderr line")=="storage_full"
    assert update.read_browser_failure_marker(prefix+"token=secret")=="unknown"
    assert update.read_browser_failure_marker("arbitrary private log")=="unknown"


def test_shareable_update_log_uses_fixed_steps_and_is_retained(tmp_path,monkeypatch):
    monkeypatch.setattr(update,"browser_staging",lambda:tmp_path)
    monkeypatch.setattr(update,"_browser_log_path",None)
    update.begin_browser_log("a"*40)
    update.browser_log_step("downloading_release")
    update.browser_log_step("private token")
    update.browser_log_step("failed","storage_full")
    path=tmp_path/"browser-update-log.json"
    value=update.read_browser_log(path)
    assert [row["step"] for row in value["steps"]]==["downloading_release","failed"]
    assert value["steps"][-1]["reason"]=="storage_full"
    assert path.stat().st_mode & 0o777==0o600
    candidate=tmp_path/"candidate";candidate.mkdir()
    update.retain_browser_log(tmp_path,candidate,"b"*40)
    assert path.exists()
    update.retain_browser_log(tmp_path,candidate,"a"*40)
    assert not path.exists()
    assert update.read_browser_log(candidate/path.name)==value


def test_shareable_log_is_bounded_and_does_not_forward_secret_reason(tmp_path,monkeypatch):
    monkeypatch.setattr(update,"browser_staging",lambda:tmp_path)
    monkeypatch.setattr(update,"_browser_log_path",None)
    update.begin_browser_log("a"*40)
    for _ in range(update.BROWSER_LOG_LIMIT+2):update.browser_log_step("building_images")
    update.browser_log_step("failed","token=private")
    value=update.read_browser_log(tmp_path/"browser-update-log.json")
    assert len(value["steps"])==update.BROWSER_LOG_LIMIT
    assert "reason" not in value["steps"][-1]
    update.begin_browser_log("b"*40)
    assert update._browser_log_path is None


@pytest.mark.parametrize("outcome",["promoted","rolled_back"])
def test_completed_update_notice_uses_retained_receipt(tmp_path,monkeypatch,outcome):
    import hashlib
    candidate=tmp_path/("a"*40+"-"+"b"*12)
    candidate.mkdir()
    update.write_private_json(candidate/"candidate.json",{"commit":"a"*40})
    digest=hashlib.sha256((candidate/"candidate.json").read_bytes()).hexdigest()
    update.write_private_json(candidate/"production-dispatch.json",{"format":1,"phase":outcome,"candidate_sha256":digest})
    receipt=tmp_path/"browser-candidate.json"
    update.write_private_json(receipt,{"candidate":candidate.name,"candidate_sha256":digest})
    monkeypatch.setattr(update,"browser_staging",lambda:tmp_path)
    active=update.browser_terminal_notice(candidate,digest)
    receipt.rename(tmp_path/("browser-completed-"+digest+".json"))
    assert update.browser_completed_notices()==[active]
    assert active["outcome"]==outcome and active["notification_time"]>0
    assert len(active["notification_id"])==64
    (candidate/"candidate.json").write_text("{}")
    assert update.browser_completed_notices()==[]


def test_nonterminal_dispatch_is_not_a_completed_notice(tmp_path):
    update.write_private_json(tmp_path/"production-dispatch.json",{"format":1,"phase":"starting","candidate_sha256":"a"*64})
    assert update.browser_terminal_notice(tmp_path,"a"*64) is None


def test_independent_selection_missing_is_not_legacy(tmp_path, monkeypatch):
    monkeypatch.setattr(update,"ROOT",tmp_path)
    monkeypatch.setattr(update,"browser_staging",lambda:tmp_path)
    assert update.selected_browser_executor() is None
    (tmp_path/"updater_launcher.py").touch()
    with pytest.raises(ValueError,match="selection missing"):
        update.selected_browser_executor()


def test_preparation_executor_bound_to_exact_updater(monkeypatch):
    import json
    cid="a"*64
    commit="b"*40
    image="sha256:"+"c"*64
    row={"Id":cid,"Name":"/aftergrid-reviewed-prepare","Image":image,
         "Config":{"Entrypoint":["python3"],"Cmd":["/app/core_update_tools.py","--browser-prepare",commit]},
         "State":{"Status":"exited","Running":False,"ExitCode":0}}
    monkeypatch.setattr(update.assets,"docker",lambda *a,**k:cid if a[0]=="ps" else json.dumps([row]))
    update.require_prepared_executor(commit,image)
    for changed in ({"Image":"sha256:"+"d"*64},
                    {"State":{"Status":"exited","Running":False,"ExitCode":1}},
                    {"Config":{"Entrypoint":["python3"],"Cmd":["/app/core_update_tools.py","--browser-prepare","e"*40]}}):
        original=dict(row)
        row.update(changed)
        with pytest.raises(ValueError,match="does not match"):
            update.require_prepared_executor(commit,image)
        row.clear()
        row.update(original)
