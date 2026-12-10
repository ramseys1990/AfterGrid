import pytest

from worker import core_release_approval as approval

MAIN = "a" * 40
COMMIT = "b" * 40
TAG = "updater-v1.1.0"
PLATFORM = "linux/amd64"
IMAGE = {"archive_sha256": "c" * 64, "image_id": "sha256:" + "d" * 64}
ARM = {"archive_sha256": "e" * 64, "image_id": "sha256:" + "f" * 64}


@pytest.fixture
def publisher(monkeypatch):
    def ref(name, sha):
        return {"ref": name, "object": {"type": "commit", "sha": sha}}
    record = {"version": "1.1.0", "commit": COMMIT, "protocol": 1,
              "images": {PLATFORM: dict(IMAGE), "linux/arm64": dict(ARM)}}
    release = {"tag_name": TAG, "draft": False, "prerelease": False,
               "published_at": "2026-12-10T00:00:00Z",
               "assets": [
                   {"name": "aftergrid-updater-linux-amd64.tar.gz", "id": 1,
                    "size": 123, "digest": "sha256:" + IMAGE["archive_sha256"],
                    "state": "uploaded", "browser_download_url": "https://example.invalid"},
                   {"name": "aftergrid-updater-linux-arm64.tar.gz", "id": 2,
                    "size": 456, "digest": "sha256:" + ARM["archive_sha256"],
                    "state": "uploaded"},
               ]}
    document = {"format": 1, "release": record}
    data = {
        approval.API + "/git/ref/heads/main": ref("refs/heads/main", MAIN),
        approval.RAW + "/" + MAIN + "/releases/updater.json": document,
        approval.API + "/git/ref/tags/" + TAG: ref("refs/tags/" + TAG, COMMIT),
        approval.API + "/releases/tags/" + TAG: release,
    }
    calls = []

    def fetch(url, limit):
        calls.append(url)
        assert limit in {approval.APPROVAL_LIMIT, approval.API_LIMIT}
        return data[url]

    monkeypatch.setattr(approval, "fetch_json", fetch)
    return document, release, data, calls


@pytest.mark.parametrize("platform,image,asset_id,size", [
    (PLATFORM, IMAGE, 1, 123), ("linux/arm64", ARM, 2, 456),
])
def test_discovery_binds_platform_and_exact_artifact(publisher, platform, image, asset_id, size):
    _, _, data, calls = publisher
    assert approval.resolve_updater("1.0.0", platform) == {
        "version": "1.1.0", "protocol": 1, "commit": COMMIT, "platform": platform,
        **image, "asset_id": asset_id, "size": size, "approval_commit": MAIN,
    }
    assert calls == list(data)


@pytest.mark.parametrize("installed", ["1.1.0", "1.2.0", "2.0.0"])
def test_no_replacement_if_current_or_newer(publisher, installed):
    _, _, _, calls = publisher
    assert approval.resolve_updater(installed, PLATFORM) is None
    assert len(calls) == 2


def test_no_approved_updater(publisher):
    document, _, _, calls = publisher
    document["release"] = None
    assert approval.resolve_updater("1.0.0", PLATFORM) is None
    assert len(calls) == 2


def test_unknown_platform_never_contacts_publisher(publisher):
    _, _, _, calls = publisher
    with pytest.raises(ValueError, match="platform"):
        approval.resolve_updater("1.0.0", "linux/unknown")
    assert not calls


@pytest.mark.parametrize("change", [
    "tag", "draft", "prerelease", "digest", "duplicate", "oversize",
    "protocol", "missing_platform", "image_id", "url", "boolean_format",
])
def test_mismatch_never_admitted(publisher, change):
    document, release, data, _ = publisher
    record = document["release"]
    if change == "tag":
        data[approval.API + "/git/ref/tags/" + TAG]["object"]["sha"] = "0" * 40
    elif change in {"draft", "prerelease"}:
        release[change] = True
    elif change == "digest":
        release["assets"][0]["digest"] = "sha256:" + "0" * 64
    elif change == "duplicate":
        release["assets"].append(dict(release["assets"][0]))
    elif change == "oversize":
        release["assets"][0]["size"] = approval.UPDATER_ARCHIVE_LIMIT + 1
    elif change == "protocol":
        record["protocol"] = 2
    elif change == "missing_platform":
        del record["images"]["linux/arm64"]
    elif change == "image_id":
        record["images"][PLATFORM]["image_id"] = "latest"
    elif change == "url":
        record["url"] = "https://example.invalid"
    else:
        document["format"] = True
    with pytest.raises(ValueError, match="approval unavailable"):
        approval.resolve_updater("1.0.0", PLATFORM)
