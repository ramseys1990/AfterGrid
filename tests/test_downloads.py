import hashlib
import pytest
from core.downloads import key_for_url,parse_metalink,Downloads

KEY="/zim/wikipedia/test.zim"

def test_metadata_uses_official_canonical_origin(monkeypatch):
    import io
    import urllib.error
    from core import downloads

    digest=hashlib.sha256(b"abc").hexdigest()
    raw=f'<metalink xmlns="urn:ietf:params:xml:ns:metalink"><file name="test.zim"><size>3</size><hash type="sha-256">{digest}</hash></file></metalink>'.encode()

    class OfficialMetadata:
        def open(self,url,timeout):
            assert timeout == 20
            if url == "https://download.kiwix.org"+KEY+".meta4":
                raise urllib.error.HTTPError(url,301,"Moved Permanently",{},None)
            assert url == "https://lb.download.kiwix.org"+KEY+".meta4"
            return io.BytesIO(raw)

    def opener(*handlers):
        assert any(isinstance(handler,downloads.NoRedirect) for handler in handlers)
        return OfficialMetadata()

    monkeypatch.setattr(downloads.urllib.request,"build_opener",opener)
    assert downloads.metadata(KEY) == (3,digest)


def test_keys_and_metadata():
    assert key_for_url("https://download.kiwix.org"+KEY+".meta4")==KEY
    assert key_for_url("https://download.kiwix.org/zim/../test.zim") is None
    assert key_for_url("https://download.kiwix.org.evil.test"+KEY) is None
    assert key_for_url("http://download.kiwix.org"+KEY) is None
    digest=hashlib.sha256(b"abc").hexdigest()
    raw=f'<metalink xmlns="urn:ietf:params:xml:ns:metalink"><file name="test.zim"><size>3</size><hash type="sha-256">{digest}</hash></file></metalink>'.encode()
    assert parse_metalink(raw,"test.zim")== (3,digest)
    with pytest.raises(ValueError):parse_metalink(raw,"different.zim")

def test_persistent_queue(tmp_path):
    content=tmp_path/"content";content.mkdir()
    manager=Downloads(tmp_path,content)
    # Initialize without starting a real network job.
    manager.stop.set()
    with manager.db() as con:
        con.execute("CREATE TABLE downloads (key TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,state TEXT NOT NULL,size INTEGER,digest TEXT,detail TEXT NOT NULL DEFAULT '',updated INTEGER NOT NULL)")
    manager.enqueue(KEY);manager.enqueue(KEY)
    assert len(manager.list())==1
    (content/"test.zim.part").write_bytes(b"abc")
    assert manager.list()[0]["bytes"]==3
    with pytest.raises(ValueError):manager.enqueue("/zim/../oops.zim")


@pytest.mark.parametrize("primary_succeeds",[True,False])
def test_unavailable_mirror_uses_one_official_primary(tmp_path,monkeypatch,primary_succeeds):
    from core import downloads
    content=tmp_path/"content";content.mkdir()
    manager=Downloads(tmp_path,content)
    with manager.db() as con:
        con.execute("CREATE TABLE downloads (key TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,state TEXT NOT NULL,size INTEGER,digest TEXT,detail TEXT NOT NULL DEFAULT '',updated INTEGER NOT NULL)")
    manager.enqueue(KEY)
    with manager.db() as con:
        row=con.execute("SELECT * FROM downloads").fetchone()
    monkeypatch.setattr(downloads,"metadata",lambda key:(3,hashlib.sha256(b"abc").hexdigest()))
    monkeypatch.setattr(downloads,"RESERVE",0)
    indexed=[]
    monkeypatch.setattr(downloads,"index_archive",lambda directory,name:indexed.append(name))
    calls=[]

    class Transfer:
        def __init__(self,args,**kwargs):
            calls.append(list(args))
            self.returncode=28
            if len(calls)==2 and primary_succeeds:
                (content/"test.zim.part").write_bytes(b"abc")
                self.returncode=0
        def poll(self):return self.returncode

    monkeypatch.setattr(downloads.subprocess,"Popen",Transfer)
    if primary_succeeds:
        manager.execute(row)
        assert (content/"test.zim").read_bytes()==b"abc"
        assert indexed==["test.zim"]
        assert manager.list()[0]["state"]=="complete"
    else:
        with pytest.raises(ValueError,match="official primary failed"):
            manager.execute(row)
        assert not (content/"test.zim").exists()
        assert not indexed
    assert [args[-1] for args in calls]==[
        "https://download.kiwix.org"+KEY,"https://mirror.download.kiwix.org"+KEY]
    assert all(args[args.index("--continue-at")+1]=="-" for args in calls)


def test_verify_before_publish(tmp_path,monkeypatch):
    from core import downloads
    content=tmp_path/"content";content.mkdir()
    manager=Downloads(tmp_path,content)
    with manager.db() as con:
        con.execute("CREATE TABLE downloads (key TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,state TEXT NOT NULL,size INTEGER,digest TEXT,detail TEXT NOT NULL DEFAULT '',updated INTEGER NOT NULL)")
    manager.enqueue(KEY)
    expected=hashlib.sha256(b"abc").hexdigest()
    monkeypatch.setattr(downloads,"metadata",lambda key:(3,expected))
    monkeypatch.setattr(downloads,"RESERVE",0)
    indexed=[]
    monkeypatch.setattr(downloads,"index_archive",lambda directory,name:indexed.append(name))
    partial=content/"test.zim.part"
    partial.write_bytes(b"bad")
    with manager.db() as con:
        row=con.execute("SELECT * FROM downloads").fetchone()
    with pytest.raises(ValueError,match="SHA-256"):
        manager.execute(row)
    assert not (content/"test.zim").exists()
    assert indexed==[]
    partial.write_bytes(b"abc")
    manager.execute(row)
    assert (content/"test.zim").read_bytes()==b"abc"
    assert not partial.exists()
    assert indexed==["test.zim"]
    assert manager.list()[0]["state"]=="complete"


def test_local_remove_restore_and_purge(tmp_path,monkeypatch):
    from core import downloads
    content=tmp_path/"content";content.mkdir()
    manager=Downloads(tmp_path,content)
    with manager.db() as con:
        con.execute("CREATE TABLE downloads (key TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,state TEXT NOT NULL,size INTEGER,digest TEXT,detail TEXT NOT NULL DEFAULT '',updated INTEGER NOT NULL)")
    archive=content/"test.zim";archive.write_bytes(b"local")
    indexed=set()
    monkeypatch.setattr(downloads,"index_archive",lambda directory,name:indexed.add(name))
    monkeypatch.setattr(downloads,"unindex_archive",lambda directory,name:indexed.discard(name))
    manager.local_action("test.zim","index")
    assert indexed=={"test.zim"}
    manager.local_action("test.zim","remove")
    assert not archive.exists() and not indexed
    assert (content/".removed/test.zim").read_bytes()==b"local"
    manager.local_action("test.zim","restore")
    assert archive.read_bytes()==b"local" and indexed=={"test.zim"}
    manager.local_action("test.zim","remove")
    manager.local_action("test.zim","purge")
    assert not (content/".removed/test.zim").exists()
    with pytest.raises(ValueError):manager.local_action("../other.zim","remove")
    manager.operation.acquire()
    try:
        with pytest.raises(ValueError,match="running"):manager.local_action("test.zim","index")
    finally:manager.operation.release()


def test_reviewed_identity_survives_native_retry_and_metadata_change(tmp_path,monkeypatch):
    from core import downloads
    content=tmp_path/"content";content.mkdir()
    manager=Downloads(tmp_path,content)
    with manager.db() as con:
        con.execute("CREATE TABLE downloads (key TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,state TEXT NOT NULL,size INTEGER,digest TEXT,detail TEXT NOT NULL DEFAULT '',updated INTEGER NOT NULL)")
    monkeypatch.setattr(downloads,"RESERVE",0)
    expected=(3,hashlib.sha256(b"abc").hexdigest())
    manager.enqueue(KEY,expected=expected)
    manager.enqueue(KEY,expected=expected)
    with pytest.raises(ValueError,match="different or unverified"):
        manager.enqueue(KEY,expected=(4,expected[1]))
    manager.update(KEY,"failed","Interrupted")
    manager.enqueue(KEY)
    with manager.db() as con:
        row=con.execute("SELECT * FROM downloads").fetchone()
        assert (row["size"],row["digest"])==expected
    partial=content/"test.zim.part"
    partial.write_bytes(b"ab")
    indexed=[]
    monkeypatch.setattr(downloads,"index_archive",lambda directory,name:indexed.append(name))
    monkeypatch.setattr(downloads,"metadata",lambda key:(4,expected[1]))
    with pytest.raises(ValueError,match="identity retained"):
        manager.execute(row)
    monkeypatch.setattr(downloads,"metadata",lambda key:(3,"b"*64))
    with pytest.raises(ValueError,match="identity retained"):
        manager.execute(row)
    assert partial.read_bytes()==b"ab" and not indexed
    assert not (content/"test.zim").exists()
    with manager.db() as con:
        row=con.execute("SELECT * FROM downloads").fetchone()
        assert (row["size"],row["digest"])==expected
    partial.write_bytes(b"abc")
    monkeypatch.setattr(downloads,"metadata",lambda key:expected)
    manager.execute(row)
    assert (content/"test.zim").read_bytes()==b"abc"
    assert indexed==["test.zim"]
    assert manager.list()[0]["state"]=="complete"

def test_reviewed_admission_refuses_unbound_existing_and_insufficient_space(tmp_path,monkeypatch):
    from core import downloads
    from types import SimpleNamespace
    content=tmp_path/"content";content.mkdir()
    manager=Downloads(tmp_path,content)
    with manager.db() as con:
        con.execute("CREATE TABLE downloads (key TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,state TEXT NOT NULL,size INTEGER,digest TEXT,detail TEXT NOT NULL DEFAULT '',updated INTEGER NOT NULL)")
    expected=(3,hashlib.sha256(b"abc").hexdigest())
    for invalid in [(True,expected[1]),(3,"a"*63),(0,expected[1]),(downloads.LIMIT+1,expected[1])]:
        with pytest.raises(ValueError,match="Invalid reviewed"):
            manager.enqueue(KEY,expected=invalid)
    monkeypatch.setattr(downloads.shutil,"disk_usage",lambda p:SimpleNamespace(free=2))
    monkeypatch.setattr(downloads,"RESERVE",0)
    with pytest.raises(ValueError,match="Insufficient free space"):
        manager.enqueue(KEY,expected=expected)
    assert manager.list()==[]
    manager.enqueue(KEY)
    with pytest.raises(ValueError,match="different or unverified"):
        manager.enqueue(KEY,expected=expected)
    with manager.db() as con:
        row=con.execute("SELECT * FROM downloads").fetchone()
        assert row["size"] is None and row["digest"] is None


@pytest.fixture
def batch_manager(tmp_path,monkeypatch):
    from core import downloads
    content=tmp_path/"content";content.mkdir()
    manager=Downloads(tmp_path,content)
    with manager.db() as con:
        con.execute("CREATE TABLE downloads (key TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,state TEXT NOT NULL,size INTEGER,digest TEXT,detail TEXT NOT NULL DEFAULT '',updated INTEGER NOT NULL)")
    monkeypatch.setattr(downloads,"RESERVE",10)
    return manager

def test_reviewed_batch_combined_admission_and_replay(batch_manager,monkeypatch):
    from core import downloads
    from types import SimpleNamespace
    manager=batch_manager
    entries=[(KEY,3,hashlib.sha256(b"abc").hexdigest()),("/zim/wikipedia/other.zim",4,hashlib.sha256(b"defg").hexdigest())]
    monkeypatch.setattr(downloads.shutil,"disk_usage",lambda _:SimpleNamespace(free=16))
    plan=manager.reviewed_batch(entries)
    assert plan["required_free_bytes"]==17 and not plan["fits"]
    with pytest.raises(ValueError,match="capacity"):manager.reviewed_batch(entries,enqueue=True)
    assert not manager.list()
    monkeypatch.setattr(downloads.shutil,"disk_usage",lambda _:SimpleNamespace(free=17))
    assert manager.reviewed_batch(entries+entries,enqueue=True)["queued"]==[x[0] for x in entries]
    assert len(manager.list())==2
    assert manager.reviewed_batch(entries,enqueue=True)["queued"]==[]
    assert len(manager.list())==2

def test_reviewed_batch_reuses_verified_complete_and_retries_failed(batch_manager):
    manager=batch_manager
    first=(KEY,3,hashlib.sha256(b"abc").hexdigest())
    second=("/zim/wikipedia/other.zim",4,hashlib.sha256(b"defg").hexdigest())
    manager.reviewed_batch([first,second],enqueue=True)
    (manager.content/"test.zim").write_bytes(b"abc")
    (manager.content/"library.xml").write_text('<library><book id="fixture" path="test.zim"/></library>')
    manager.update(KEY,"complete")
    manager.update(second[0],"failed")
    (manager.content/"other.zim.part").write_bytes(b"de")
    plan=manager.reviewed_batch([first,second])
    assert [i["state"] for i in plan["items"]]==["recorded complete","retry"]
    assert plan["new_transfer_bytes"]==2
    assert manager.reviewed_batch([first,second],enqueue=True)["queued"]==[second[0]]
    assert (manager.content/"test.zim").read_bytes()==b"abc"
    assert (manager.content/"other.zim.part").read_bytes()==b"de"
    (manager.content/"test.zim").write_bytes(b"xyz")
    with pytest.raises(ValueError,match="checksum differs"):manager.reviewed_batch([first,second],enqueue=True)

def test_reviewed_batch_unknown_active_cost_and_local_collision(batch_manager):
    manager=batch_manager
    first=(KEY,3,"a"*64)
    manager.enqueue("/zim/wikipedia/unbounded.zim")
    assert manager.reviewed_batch([first])["required_free_bytes"] is None
    with pytest.raises(ValueError,match="capacity"):manager.reviewed_batch([first],enqueue=True)
    assert len(manager.list())==1
    (manager.content/"test.zim").write_bytes(b"abc")
    with pytest.raises(ValueError,match="without a reviewed receipt"):manager.reviewed_batch([first],enqueue=True)
    assert (manager.content/"test.zim").read_bytes()==b"abc"
