"""Browser admission and ambiguous dispatch must preserve the update hold."""
import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from core import app as core_app

ORIGIN = {"Origin": "http://testserver"}
COMMIT = "a" * 40
DIGEST = "b" * 64


@pytest.fixture
def portal(tmp_path, monkeypatch):
    inventory = {"manifest_job": 5, "records": [
        {"key": key, "aftergrid_pinned": True, "verification": "isolated",
         "repository_status": "present"} for key in ("core", "worker")]}
    checksum = hashlib.sha256(json.dumps(
        inventory, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    ready = {"activation_enabled": True, "candidate": {"candidate_sha256": DIGEST},
             "prepare_state": "finished"}
    calls = []
    dispatch = {"code": 202}
    marker = tmp_path / "recovery-maintenance.json"

    def call(path, payload=None, timeout=20):
        calls.append((path, payload))
        if path == "/jobs":
            return 200, [{"id": 5, "state": "succeeded"}]
        if path == "/recovery-manifest":
            return 200, inventory
        if path == "/core-update/cleanup":
            return dispatch.get("cleanup_code",200), {"retired":True,"candidate_sha256":DIGEST,"outcome":"promoted"}
        if path == "/core-update/discover":
            return 200, {"activation_enabled":True,"approved_version":"1.10.0"}
        if path == "/core-update/status":
            return 200, ready
        if path == "/core-update/prepare":
            return 202, {"accepted": True}
        if path == "/core-update/apply":
            # The claim must already be durable before a worker starts.
            assert json.loads(marker.read_text())["phase"] == "updating"
            return dispatch["code"], {"accepted": dispatch["code"] == 202}
        raise AssertionError(path)

    monkeypatch.setattr(core_app, "call", call)
    (tmp_path / "setup-token").write_text("test-token")
    with TestClient(core_app.create_app(tmp_path)) as client:
        yield client, calls, ready, dispatch, marker, checksum


def sign_in(client):
    assert client.post("/api/setup", headers=ORIGIN, json={
        "username": "admin", "password": "long test password",
        "token": "test-token"}).status_code == 201


def seal(marker, checksum):
    marker.write_text(json.dumps({"format": 1, "phase": "sealed", "modules": [],
                                 "manifest_job": 5, "inventory_sha256": checksum}))


def test_prepare_requires_admin_origin_and_confirmation(portal):
    client, calls, _, _, _, _ = portal
    path = "/api/admin/core-update/prepare"
    body = {"commit": COMMIT, "confirmed": True}
    assert client.post(path, json=body, headers=ORIGIN).status_code == 401
    sign_in(client)
    assert client.post(path, json=body).status_code == 403
    assert client.post(path, json=body, headers={"Origin": "http://other.invalid"}).status_code == 403
    assert client.post(path, json={**body, "confirmed": False}, headers=ORIGIN).status_code == 409
    assert not any(p == "/core-update/prepare" for p, _ in calls)
    assert client.post(path, json=body, headers=ORIGIN).status_code == 202
    assert calls[-1] == ("/core-update/prepare", {"commit": COMMIT})


@pytest.mark.parametrize("change", [
    {"activation_enabled": False}, {"candidate": {"candidate_sha256": "c" * 64}},
    {"prepare_state": "running"}, {"apply_state": "running"}, {"outcome": "promoted"}])
def test_apply_refuses_unready_or_changed_candidate_without_claim(portal, change):
    client, calls, ready, _, marker, checksum = portal
    sign_in(client)
    seal(marker, checksum)
    before = marker.read_bytes()
    ready.update(change)
    body = {"confirmed": True, "candidate_sha256": DIGEST, "inventory_sha256": checksum}
    assert client.post("/api/admin/core-update/apply", json=body, headers=ORIGIN).status_code == 409
    assert marker.read_bytes() == before
    assert not any(p == "/core-update/apply" for p, _ in calls)


@pytest.mark.parametrize("dispatch_code", [202, 409])
def test_apply_claim_survives_reconnection_and_failed_dispatch(portal, dispatch_code):
    client, calls, _, dispatch, marker, checksum = portal
    sign_in(client)
    seal(marker, checksum)
    body = {"confirmed": True, "candidate_sha256": DIGEST, "inventory_sha256": checksum}
    path = "/api/admin/core-update/apply"
    assert client.post(path, json=body).status_code == 403
    assert json.loads(marker.read_text())["phase"] == "sealed"
    dispatch["code"] = dispatch_code
    assert client.post(path, json=body, headers=ORIGIN).status_code == dispatch_code
    assert json.loads(marker.read_text())["candidate_sha256"] == DIGEST
    cookies = dict(client.cookies)
    with TestClient(core_app.create_app(marker.parent)) as reconnected:
        reconnected.cookies.update(cookies)
        assert reconnected.get("/api/admin/recovery-maintenance").json()["phase"] == "updating"
        assert reconnected.post("/api/admin/recovery-maintenance/release", json={
            "confirmed": True}, headers=ORIGIN).status_code == 409
    assert calls.count(("/core-update/apply", {"candidate_sha256": DIGEST})) == 1

def test_release_discovery_is_admin_same_origin_and_advisory(portal,monkeypatch):
    client,calls,ready,_,marker,_=portal
    discovered=[]
    def discover(installed):
        discovered.append(installed)
        return {"installed_version":installed,"latest_version":"1.10.0","comparison":"newer"}
    monkeypatch.setattr(core_app.core_releases,"discover",discover)
    path="/api/admin/core-update/discover"
    assert client.post(path,headers=ORIGIN,json={}).status_code==401
    sign_in(client)
    assert client.post(path,json={}).status_code==403
    assert not discovered
    response=client.post(path,headers=ORIGIN,json={}).json()
    assert response["latest_version"]=="1.10.0"
    assert response["approval_status"]=="checked" and response["approved_version"]=="1.10.0"
    assert discovered==[core_app.APP_VERSION]
    assert ("/core-update/discover",{}) in calls
    assert not any(p in {"/core-update/prepare","/core-update/apply"} for p,_ in calls)
    def unavailable(*a):raise ValueError("offline")
    monkeypatch.setattr(core_app.core_releases,"discover",unavailable)
    assert client.post(path,headers=ORIGIN,json={}).status_code==503

@pytest.mark.parametrize("dispatch_code",[202,409])
def test_explicit_skip_does_not_require_kopia_or_inventory(portal,dispatch_code):
    client,calls,_,dispatch,marker,_=portal
    sign_in(client)
    dispatch["code"]=dispatch_code
    path="/api/admin/core-update/apply"
    payload={"candidate_sha256":DIGEST,"skip_backup":True,"confirmed":True}
    assert client.post(path,json=payload,headers=ORIGIN).status_code==dispatch_code
    saved=json.loads(marker.read_text())
    assert saved["phase"]=="updating" and saved["backup_mode"]=="skip"
    assert saved["candidate_sha256"]==DIGEST and saved["baseline_job"]==5
    assert "inventory_sha256" not in saved and "manifest_job" not in saved
    assert not any(p=="/recovery-manifest" for p,_ in calls)
    assert client.post(path,json=payload,headers=ORIGIN).status_code==409

@pytest.mark.parametrize("change",[
    {"skip_backup":False},{"confirmed":False},{"inventory_sha256":"c"*64},
    {"candidate_sha256":"c"*64}])
def test_skip_requires_explicit_choice_and_exact_prepared_candidate(portal,change):
    client,calls,_,_,marker,_=portal
    sign_in(client)
    payload={"candidate_sha256":DIGEST,"skip_backup":True,"confirmed":True,**change}
    assert client.post("/api/admin/core-update/apply",json=payload,headers=ORIGIN).status_code==409
    assert not marker.exists()
    assert not any(p=="/core-update/apply" for p,_ in calls)


@pytest.mark.parametrize("cleanup_code",[200,409])
def test_finish_terminal_maintenance_requires_cleanup(portal,cleanup_code):
    client,calls,_,dispatch,marker,_=portal
    sign_in(client)
    dispatch["cleanup_code"]=cleanup_code
    marker.write_text(json.dumps({"format":1,"phase":"sealed","modules":[],
        "core_update_outcome":"promoted","core_update_candidate_sha256":DIGEST}))
    response=client.post("/api/admin/recovery-maintenance/release",headers=ORIGIN,json={"confirmed":True})
    assert response.status_code==cleanup_code
    assert ("/core-update/cleanup",{"candidate_sha256":DIGEST}) in calls
    assert marker.exists()==(cleanup_code!=200)


@pytest.mark.parametrize("reason,expected",[("storage_full","storage_full"),("memory_exhausted","memory_exhausted"),("scope_incompatible","scope_incompatible"),
    ("private token or error text",None),({"secret":"value"},None)])
def test_core_status_only_returns_allowlisted_failure_codes(portal,reason,expected):
    client,calls,ready,_,_,_=portal
    assert client.get("/api/admin/core-update/status").status_code==401
    sign_in(client)
    ready.update(prepare_state="failed",prepare_failure_reason=reason)
    result=client.get("/api/admin/core-update/status").json()
    assert result["status_available"] is True
    assert result.get("prepare_failure_reason")==expected
    assert not any(p in {"/core-update/prepare","/core-update/apply"} for p,_ in calls)


def test_core_status_distinguishes_unavailable_worker(portal,monkeypatch):
    client,_,_,_,_,_=portal
    sign_in(client)
    monkeypatch.setattr(core_app,"call",lambda *a,**k:(503,{}))
    result=client.get("/api/admin/core-update/status").json()
    assert result["status_available"] is False
    assert not result.get("prepare_state") and not result.get("apply_state")


def test_update_notifications_are_bounded_and_sanitized(portal):
    client,calls,ready,_,_,_=portal
    sign_in(client)
    ready["notifications"]=[
        {"notification_id":"a"*64,"notification_time":1796160000,"outcome":"prepare_failed","reason":"storage_full","log":"private"},
        {"notification_id":"b"*64,"notification_time":1796160001,"outcome":"rolled_back","reason":"secret"},
        {"notification_id":"c"*64,"notification_time":1796160002,"outcome":"starting"},
        {"notification_id":"bad","notification_time":1796160003,"outcome":"promoted"},
        {"notification_id":"d"*64,"notification_time":True,"outcome":"promoted"}]
    result=client.get("/api/admin/core-update/status").json()
    assert result["notifications"]==[
        {"notification_id":"a"*64,"notification_time":1796160000,"outcome":"prepare_failed","reason":"storage_full"},
        {"notification_id":"b"*64,"notification_time":1796160001,"outcome":"rolled_back"}]
    assert not any(p in {"/core-update/prepare","/core-update/apply"} for p,_ in calls)


def test_core_update_log_is_admin_only_and_filtered(portal):
    client,_,ready,_,_,_=portal
    path="/api/admin/core-update/status"
    assert client.get(path).status_code==401
    sign_in(client)
    stamp=1796160000
    rows=[{"time":stamp,"step":"building_images","raw":"private"},
          {"time":stamp,"step":"failed","reason":"storage_full","password":"private"},
          {"time":stamp,"step":"private token"},
          {"time":stamp,"step":"failed","reason":"private token"}]
    ready["update_log"]={"commit":"a"*40,"steps":rows}
    ready["notifications"]=[{"notification_id":"a"*64,"notification_time":stamp,"outcome":"prepare_failed","log":rows}]
    result=client.get(path).json()
    expected=[{"time":stamp,"step":"building_images"},{"time":stamp,"step":"failed","reason":"storage_full"},{"time":stamp,"step":"failed"}]
    assert result["update_log"]==expected
    assert result["notifications"][0]["log"]==expected
