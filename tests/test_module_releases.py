import json
import pytest
from core import module_releases as m

@pytest.mark.parametrize("ident,reference,tag,expected",[
    ("kiwix","ghcr.io/kiwix/kiwix-serve:3.8.2@sha256:"+"a"*64,"3.8.3","newer"),
    ("homebox","ghcr.io/sysadminsmedia/homebox:0.9.0","v0.10.0","newer"),
    ("grocy","lscr.io/linuxserver/grocy:v4.7.1-ls352","v4.7.1-ls353","newer"),
    ("media","jellyfin/jellyfin:12.4","v12.4.0","current"),
    ("notes","dokuwiki/dokuwiki:2026-07-14c","release-2026-07-14d","newer"),
    ("routing","ghcr.io/valhalla/valhalla:3.9.3","3.9.2","ahead"),
])
def test_official_release_comparison(monkeypatch,ident,reference,tag,expected):
    def fetch(url,limit):
        base="https://api.github.com/repos/"+m.SOURCES[ident][1]
        if url==base+"/releases?per_page=20":return b"[]"
        assert url==base+"/releases/latest"
        return json.dumps({"tag_name":tag,"draft":False,"prerelease":False,
            "published_at":"2026-12-01T00:00:00Z","body":"<script>plain text</script>"}).encode()
    monkeypatch.setattr(m.marketplace,"fetch",fetch)
    result=m.discover(ident,{"services":[{"configured_image":reference,"comparison":"matches local target"}]})
    assert result["comparison"]==expected
    assert result["installed_matches_reference"]
    assert result["notes"]=="<script>plain text</script>"
    assert result["release_url"].startswith("https://github.com/"+m.SOURCES[ident][1]+"/releases/tag/")
    assert not any(key in result for key in ("approved","activation_enabled","target_image"))

@pytest.mark.parametrize("ref",["evil.invalid/homebox:1.2.3","ghcr.io/sysadminsmedia/homebox:latest",
    "ghcr.io/sysadminsmedia/homebox:1.2.3-rc1"])
def test_unreviewed_reference_never_contacts_network(monkeypatch,ref):
    monkeypatch.setattr(m.marketplace,"fetch",lambda *a:pytest.fail("unexpected fetch"))
    with pytest.raises(ValueError):m.discover("homebox",{"services":[{"configured_image":ref}]})

@pytest.mark.parametrize("changes",[{"draft":True},{"prerelease":True},{"tag_name":"v1.2.0-rc1"},
    {"tag_name":"v01.2.0"},{"body":{}},{"published_at":None}])
def test_invalid_latest_release(monkeypatch,changes):
    row={"tag_name":"v1.2.0","draft":False,"prerelease":False,
        "published_at":"2026-12-01T00:00:00Z","body":"notes",**changes}
    monkeypatch.setattr(m.marketplace,"fetch",lambda *a:json.dumps(row).encode())
    with pytest.raises(ValueError):m.discover("homebox",{"services":[{"configured_image":"ghcr.io/sysadminsmedia/homebox:1.1.0"}]})

def test_unconfirmed_installed_version_and_bounded_notes(monkeypatch):
    monkeypatch.setattr(m.marketplace,"fetch",lambda *a:json.dumps({"tag_name":"v1.2.0","draft":False,
        "prerelease":False,"published_at":"2026-12-01T00:00:00Z","body":"x"*20000}).encode())
    r=m.discover("homebox",{"services":[{"configured_image":"ghcr.io/sysadminsmedia/homebox:1.1.0",
        "comparison":"differs from local target"}]})
    assert not r["installed_matches_reference"]
    assert r["notes_truncated"] and len(r["notes"])==m.core_releases.NOTES_LIMIT

def test_linuxserver_build_history(monkeypatch):
    def row(tag):
        return {"tag_name":tag,"draft":False,"prerelease":False,
                "published_at":"2026-12-01T00:00:00Z","body":tag}
    latest=row("v4.7.1-ls354")
    rows=[latest,row("v4.7.1-ls353"),row("v4.7.1-ls352")]
    monkeypatch.setattr(m.marketplace,"fetch",lambda url,limit:json.dumps(latest if url.endswith("/latest") else rows).encode())
    r=m.discover("grocy",{"services":[{"configured_image":"lscr.io/linuxserver/grocy:v4.7.1-ls352",
        "comparison":"matches local target"}]})
    assert r["history_status"]=="available"
    assert [change["version"] for change in r["changes"]]==["4.7.1-ls354","4.7.1-ls353"]


@pytest.mark.parametrize("response,expected,match",[
    ({"Version":"12.4.0","ServerName":"Private library","Id":"private-id"},"12.4.0",True),
    ({"Version":"12.3.1"},"12.3.1",False),
    ({"Version":"12.4.0-beta"},None,None),
    ({"Version":None},None,None),
    (None,None,None),
])
def test_native_media_version(monkeypatch,response,expected,match):
    calls=[]
    class Client:
        def __init__(self,ident):assert ident=="media"
        def request(self,path):
            calls.append(path)
            return response
        def close(self):calls.append("close")
    monkeypatch.setattr(m.native_setup,"NativeClient",Client)
    local={"services":[{"service":"media","configured_image":"jellyfin/jellyfin:12.4",
                        "installed_image_ids":["sha256:"+"a"*64]}]}
    result=m.runtime_version("media",local)
    assert result=={"status":"observed" if expected else "unavailable","version":expected,"matches_configured":match}
    assert calls==["/System/Info/Public","close"]


def test_native_version_refuses_unknown_identity(monkeypatch):
    monkeypatch.setattr(m.native_setup,"NativeClient",lambda *a:pytest.fail("unexpected request"))
    assert m.runtime_version("homebox",{})["status"]=="not_supported"
    for images in ([],["sha256:"+"a"*64,"sha256:"+"b"*64],["invalid"]):
        local={"services":[{"service":"media","configured_image":"jellyfin/jellyfin:12.4","installed_image_ids":images}]}
        assert m.runtime_version("media",local)["status"]=="unavailable"


def test_native_version_unavailable_preserves_advisory_check(monkeypatch):
    class Client:
        def __init__(self,ident):pass
        def request(self,path):raise m.native_setup.SetupError("private diagnostic")
        def close(self):pass
    monkeypatch.setattr(m.native_setup,"NativeClient",Client)
    local={"services":[{"service":"media","configured_image":"jellyfin/jellyfin:12.4",
                        "installed_image_ids":["sha256:"+"a"*64]}]}
    assert m.runtime_version("media",local)=={"status":"unavailable","version":None,"matches_configured":None}
