import json
from urllib.error import HTTPError
import pytest
from core import core_releases as releases


def row(**changes):
    return {"tag_name":"v1.10.0","draft":False,"prerelease":False,
            "published_at":"2026-12-01T00:00:00Z","body":"- Release notes\n<script>not markup</script>",
            "html_url":"https://example.invalid",**changes}


@pytest.mark.parametrize("installed,comparison",[("1.9.9","newer"),("1.10.0-dev","newer"),
    ("1.10.0","current"),("1.11.0-dev","ahead"),("2.0.0","ahead")])
def test_numeric_release_comparison(monkeypatch,installed,comparison):
    def fetch(url,limit):
        assert limit==releases.LIMIT
        if url==releases.BASE+"/releases?per_page=20":return json.dumps([row()]).encode()
        assert url==releases.LATEST
        return json.dumps(row()).encode()
    monkeypatch.setattr(releases.marketplace,"fetch",fetch)
    value=releases.discover(installed)
    assert value["comparison"]==comparison
    assert value["latest_version"]=="1.10.0"
    assert value["release_url"]=="https://github.com/ramseys1990/AfterGrid/releases/tag/v1.10.0"
    assert value["notes"]==row()["body"]
    assert not any(k in value for k in ("commit","approved","activation_enabled","archive_sha256"))


@pytest.mark.parametrize("changes",[{"draft":True},{"prerelease":True},{"tag_name":"v1.10.0-rc1"},
    {"tag_name":"v01.2.0"},{"tag_name":"main"},{"published_at":None},{"body":{},"draft":True},
    {"body":["bad"]}])
def test_invalid_release_refused(monkeypatch,changes):
    monkeypatch.setattr(releases.marketplace,"fetch",lambda *a:json.dumps(row(**changes)).encode())
    with pytest.raises(ValueError):releases.discover("1.0.0")


def test_notes_bounded_and_network_failure(monkeypatch):
    monkeypatch.setattr(releases.marketplace,"fetch",lambda *a:json.dumps(row(body="x"*20000+"\x00")).encode())
    value=releases.discover("1.0.0")
    assert len(value["notes"])==releases.NOTES_LIMIT and value["notes_truncated"]
    def offline(*a):raise HTTPError(releases.LATEST,404,"Not found",None,None)
    monkeypatch.setattr(releases.marketplace,"fetch",offline)
    with pytest.raises(ValueError,match="unavailable"):releases.discover("1.0.0")

def test_release_history_numeric_range_and_prerelease_exclusion(monkeypatch):
    rows=[row(tag_name="v1.9.0",body="earlier"),row(tag_name="v1.10.0",body="latest"),
          row(tag_name="v1.8.0",body="installed"),row(tag_name="v1.9.1-rc1",prerelease=True),
          row(tag_name="v1.7.0"),row(tag_name="v2.0.0")]
    monkeypatch.setattr(releases.marketplace,"fetch",lambda *a:json.dumps(rows).encode())
    result=releases.release_history(releases.BASE,releases.version_key("1.8.0"),
        releases.version_key("1.10.0"),releases.core_tag)
    assert result["history_status"]=="available"
    assert [change["version"] for change in result["changes"]]==["1.10.0","1.9.0"]


@pytest.mark.parametrize("rows",[[row()],[row(),row(tag_name="v1.8.0")]*10,
    [row(body="x"*20000),row(tag_name="v1.8.0")]])
def test_release_history_never_overstates_coverage(monkeypatch,rows):
    monkeypatch.setattr(releases.marketplace,"fetch",lambda *a:json.dumps(rows).encode())
    result=releases.release_history(releases.BASE,releases.version_key("1.8.0"),
        releases.version_key("1.10.0"),releases.core_tag)
    assert result["history_status"]=="partial"
    assert sum(len(change["notes"]) for change in result["changes"])<=releases.NOTES_LIMIT


def test_history_failure_preserves_latest_release(monkeypatch):
    def fetch(url,limit):
        if url==releases.LATEST:return json.dumps(row()).encode()
        raise OSError("history unavailable")
    monkeypatch.setattr(releases.marketplace,"fetch",fetch)
    result=releases.discover("1.8.0")
    assert result["latest_version"]=="1.10.0"
    assert result["history_status"]=="unavailable"
    assert result["changes"]==[] and result["notes"]
