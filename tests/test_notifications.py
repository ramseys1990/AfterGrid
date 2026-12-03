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
