import sqlite3
import pytest
from core.content_backup_guard import guard,content_admission

def test_content_maintenance_admission(tmp_path):
    with sqlite3.connect(tmp_path/"downloads.sqlite3") as db:
        db.execute("CREATE TABLE downloads(state TEXT)")
        db.execute("INSERT INTO downloads VALUES('queued')")
    with pytest.raises(ValueError):guard(tmp_path,"begin",1)
    with sqlite3.connect(tmp_path/"downloads.sqlite3") as db:db.execute("UPDATE downloads SET state='complete'")
    (tmp_path/"map-job.json").write_text('{"state":"downloading"}')
    with pytest.raises(ValueError):guard(tmp_path,"begin",1)
    (tmp_path/"map-job.json").write_text('{"state":"complete"}')
    guard(tmp_path,"begin",1)
    with pytest.raises(ValueError):
        with content_admission(tmp_path):pass
    with pytest.raises(ValueError):guard(tmp_path,"end",2)
    guard(tmp_path,"end",1)
    with content_admission(tmp_path):pass


def test_browser_import_and_backup_exclude_each_other(tmp_path, monkeypatch):
    from core.content_backup_guard import upload_admission
    monkeypatch.setenv("AFTERGRID_KIWIX_CONTENT", str(tmp_path))
    with sqlite3.connect(tmp_path/"downloads.sqlite3") as db:
        db.execute("CREATE TABLE downloads(state TEXT)")
    staged = tmp_path/".browser-upload.part"
    with upload_admission(tmp_path):
        staged.write_bytes(b"incomplete archive")
        with pytest.raises(ValueError, match="import active"):
            guard(tmp_path, "begin", 1)
        assert staged.exists()
    guard(tmp_path, "begin", 1)
    assert not staged.exists()
    with pytest.raises(ValueError, match="backup maintenance"):
        with upload_admission(tmp_path):
            pass
    guard(tmp_path, "end", 1)
