from core.app import notification_records

def test_job_marker_stable_for_details_not_state_or_identity():
    job={"id":1,"created":1780000000,"state":"failed","stage":"private detail","log":"private log"}
    first=notification_records([job],"jobs")[0]
    assert len(first["notification_id"])==64
    assert "notification_id" not in job
    assert notification_records([{**job,"stage":"new detail"}],"jobs")[0]["notification_id"]==first["notification_id"]
    for change in ({"id":2},{"state":"succeeded"},{"created":1780000001}):
        assert notification_records([{**job,**change}],"jobs")[0]["notification_id"]!=first["notification_id"]
    assert "notification_id" not in notification_records([{**job,"state":"running"}],"jobs")[0]

def test_download_marker_changes_on_new_result():
    row={"key":"/private/archive.zim","updated":1780000000,"state":"complete"}
    first=notification_records([row],"downloads")[0]["notification_id"]
    assert len(first)==64 and "private" not in first
    assert notification_records([{**row,"updated":1780000001}],"downloads")[0]["notification_id"]!=first
    assert "notification_id" not in notification_records([{**row,"state":"removed"}],"downloads")[0]

def test_missing_identity_not_guessed():
    assert notification_records([{"state":"failed"}],"jobs")==[{"state":"failed"}]

import pytest
from core.map_downloads import MapDownloads
from core.routing_downloads import RoutingDownloads

@pytest.mark.parametrize("manager", [MapDownloads, RoutingDownloads])
def test_latest_operation_notification_persists_without_separate_history(tmp_path, manager):
    content = tmp_path / "content"
    content.mkdir()
    obj = manager(tmp_path, content)
    obj.write({"state":"failed", "detail":"Interrupted"})
    row = obj.read()
    assert len(row["notification_id"]) == 64
    assert type(row["notification_time"]) is int
    assert manager(tmp_path, content).status()["notification_id"] == row["notification_id"]
    obj.write({**row, "state":"estimating"})
    assert "notification_id" not in obj.read()
    assert "notification_time" not in obj.read()
    obj.write({"state":"failed", "detail":"Interrupted"})
    assert obj.read()["notification_id"] != row["notification_id"]

def test_legacy_map_record_has_no_fabricated_notification(tmp_path):
    obj = MapDownloads(tmp_path, tmp_path)
    obj.record.write_text('{"state":"failed","detail":"Old failure"}')
    assert "notification_id" not in obj.status()
