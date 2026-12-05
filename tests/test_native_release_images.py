"""Native release availability is read-only evidence, never approval."""
import json
from types import SimpleNamespace
import pytest
from worker import worker as w


@pytest.mark.parametrize("ident,configured,newer,target",[
    ("kiwix","ghcr.io/kiwix/kiwix-serve:3.8.2@sha256:"+"a"*64,"3.8.3","ghcr.io/kiwix/kiwix-serve:3.8.3"),
    ("homebox","ghcr.io/sysadminsmedia/homebox:0.27.1","0.28.0","ghcr.io/sysadminsmedia/homebox:0.28.0"),
    ("grocy","lscr.io/linuxserver/grocy:v4.7.1-ls352","4.7.1-ls353","lscr.io/linuxserver/grocy:v4.7.1-ls353"),
    ("media","jellyfin/jellyfin:12.4","12.4.1","jellyfin/jellyfin:12.4.1"),
    ("maps","maptiler/tileserver-gl-light:v5.7.0","5.8.0","maptiler/tileserver-gl-light:v5.8.0"),
    ("notes","dokuwiki/dokuwiki:2026-07-14c","2026-07-14d","dokuwiki/dokuwiki:2026-07-14d"),
    ("tailscale","ghcr.io/tailscale/tailscale:v1.106.4@sha256:"+"a"*64,"1.106.5","ghcr.io/tailscale/tailscale:v1.106.5"),
])
def test_reviewed_tag_convention(ident,configured,newer,target):
    assert w.native_release_reference(ident,newer,configured)==target


@pytest.mark.parametrize("ident,configured,version",[
    ("homebox","evil.invalid/homebox:1.0.0","1.1.0"),
    ("homebox","ghcr.io/sysadminsmedia/homebox:1.1.0","1.1.0"),
    ("homebox","ghcr.io/sysadminsmedia/homebox:1.1.0","1.0.0"),
    ("homebox","ghcr.io/sysadminsmedia/homebox:1.1.0","1.2.0@sha256:"+"a"*64),
    ("homebox","ghcr.io/sysadminsmedia/homebox:1.1.0","https://evil.invalid/foo"),
    ("homebox","ghcr.io/sysadminsmedia/homebox:1.1.0","1.2.0-rc1"),
    ("homebox","ghcr.io/sysadminsmedia/homebox:1.1.0","01.2.0"),
    ("media","jellyfin/jellyfin:12.4","12.4.0"),
    ("notes","dokuwiki/dokuwiki:2026-07-14c","2026-02-30"),
    ("tak","ghcr.io/microtak/microtak-server:0.18.1","0.19.0"),
    ("tailscale","ghcr.io/tailscale/tailscale:v1.106.4","1.106.3"),
    ("tailscale","ghcr.io/tailscale/tailscale:v1.106.4","1.106.5-rc1"),
    ("tailscale","evil.invalid/tailscale:v1.106.4","1.106.5"),
])
def test_unreviewed_or_nonnewer_reference_refused(ident,configured,version):
    with pytest.raises(ValueError):w.native_release_reference(ident,version,configured)


@pytest.mark.parametrize("mode,expected",[("index","available"),("single","platform_unconfirmed"),
    ("offline","recovery_disabled"),("unavailable","unavailable"),("bad-version","unavailable"),
    ("unsupported","not_reviewed")])
def test_registry_check_metadata_only(monkeypatch,mode,expected):
    monkeypatch.setattr(w,"RECOVERY_CORE_ONLY",False)
    monkeypatch.setattr(w,"RECOVERY_OFFLINE",mode=="offline")
    monkeypatch.setattr(w,"version_report",lambda ident:{"services":[{"service":ident,
        "configured_image":"ghcr.io/sysadminsmedia/homebox:1.1.0"}]})
    monkeypatch.setattr(w,"compose_env",lambda ident:{})
    commands=[]
    manifest="sha256:"+"a"*64
    config="sha256:"+"b"*64
    def run(argv,**kw):
        commands.append(argv)
        if argv==["docker","version","--format","{{.Server.Os}}/{{.Server.Arch}}"]:
            return SimpleNamespace(stdout="linux/amd64")
        assert argv[:5]==["docker","buildx","imagetools","inspect","--raw"]
        if mode=="unavailable":raise OSError("registry unreachable")
        if argv[-1].endswith(":1.2.0") and mode=="index":
            value={"schemaVersion":2,"manifests":[{"digest":manifest,"platform":{"os":"linux","architecture":"amd64"}}]}
        else:
            assert argv[-1].endswith("@"+manifest) or mode=="single"
            value={"schemaVersion":2,"config":{"digest":config,"mediaType":"application/vnd.oci.image.config.v1+json"}}
        return SimpleNamespace(stdout=json.dumps(value))
    monkeypatch.setattr(w.subprocess,"run",run)
    result=w.native_release_image_report("tak" if mode=="unsupported" else "homebox",
                                         "latest" if mode=="bad-version" else "1.2.0")
    assert result["status"]==expected and type(result["update_available"]) is bool
    if mode=="index":
        assert result["config_digest"]==config and result["platform_manifest_digest"]==manifest
        assert result["checked_reference"]=="ghcr.io/sysadminsmedia/homebox:1.2.0"
    if mode in {"offline","bad-version","unsupported"}:assert commands==[]
    assert not any("pull" in argv or "up" in argv for argv in commands)
