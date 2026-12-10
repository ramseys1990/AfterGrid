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


@pytest.mark.parametrize("platform", ["linux/amd64", "linux/arm64"])
def test_download_exact_approved_updater(publisher, platform, tmp_path, monkeypatch):
    import hashlib
    import io
    raw = b"reviewed updater image bytes"
    record = approval.resolve_updater("1.0.0", platform)
    record.update(size=len(raw), archive_sha256=hashlib.sha256(raw).hexdigest())
    expected_url = ("https://github.com/ramseys1990/AfterGrid/releases/download/"
                    "updater-v1.1.0/aftergrid-updater-" + platform.replace("/", "-") + ".tar.gz")
    calls = []

    class Response(io.BytesIO):
        status = 200
        headers = {"Content-Length": str(len(raw))}

        def geturl(self):
            return "https://release-assets.githubusercontent.com/fixture?token=example"

    class Opener:
        def open(self, request, timeout):
            calls.append(request.full_url)
            return Response(raw)

    monkeypatch.setattr(approval, "build_opener", lambda *args: Opener())
    dest = tmp_path / "updater.tar.gz"
    assert approval.download_updater_archive(record, dest) == dest
    assert dest.read_bytes() == raw
    assert dest.stat().st_mode & 0o777 == 0o600
    assert calls == [expected_url]
    with pytest.raises(FileExistsError):
        approval.download_updater_archive(record, dest)
    assert dest.read_bytes() == raw
    dest.unlink()
    with pytest.raises(ValueError, match="integrity"):
        approval.download_updater_archive({**record, "archive_sha256": "0" * 64}, dest)
    assert not dest.exists()


@pytest.mark.parametrize("change", [
    {"platform": "linux/../../other"}, {"version": "latest"},
    {"protocol": 2}, {"size": 0}, {"size": True},
    {"size": approval.UPDATER_ARCHIVE_LIMIT + 1},
    {"image_id": "aftergrid:latest"}, {"approval_commit": "main"},
    {"url": "https://example.invalid"},
])
def test_invalid_download_identity_refused_before_network(publisher, tmp_path, monkeypatch, change):
    record = approval.resolve_updater("1.0.0", PLATFORM)
    monkeypatch.setattr(approval, "build_opener", lambda *args: pytest.fail("unexpected network access"))
    with pytest.raises(ValueError, match="Invalid resolved updater"):
        approval.download_updater_archive({**record, **change}, tmp_path / "updater.tar.gz")
    assert not (tmp_path / "updater.tar.gz").exists()


def updater_archive_fixture(*, bad_layer=False, bad_labels=False, extra_image=False):
    import gzip
    import hashlib
    import io
    import json
    import tarfile
    from worker import portable_image_archive as archive
    layer = b"fixture layer"
    layer_name = "a" * 64 + "/layer.tar"
    config = json.dumps({"os": "linux", "architecture": "amd64",
        "config": {"Labels": {"org.aftergrid.component": "worker" if bad_labels else "updater",
            "org.aftergrid.updater.version": "1.1.0", "org.aftergrid.updater.protocol": "1"}},
        "rootfs": {"type": "layers", "diff_ids": ["sha256:" + hashlib.sha256(layer).hexdigest()]}}).encode()
    image = hashlib.sha256(config).hexdigest()
    manifest = {"Config": image + ".json", "RepoTags": ["unrelated:latest"], "Layers": [layer_name]}
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        archive.add_bytes(tar, "manifest.json", json.dumps([manifest, manifest] if extra_image else [manifest]).encode())
        archive.add_bytes(tar, image + ".json", config)
        archive.add_bytes(tar, layer_name, layer + b"x" if bad_layer else layer)
        archive.add_bytes(tar, "repositories", b"unrelated tag metadata")
    data = gzip.compress(raw.getvalue())
    record = {"version": "1.1.0", "protocol": 1, "commit": COMMIT,
              "platform": PLATFORM, "image_id": "sha256:" + image,
              "archive_sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
              "asset_id": 1, "approval_commit": MAIN}
    return record, data, config, layer


def test_approved_updater_archive_is_normalized_without_tags():
    import io
    import json
    import tarfile
    record, data, config, layer = updater_archive_fixture()
    output = io.BytesIO()
    result = approval.normalize_updater_download(record, io.BytesIO(data), output)
    assert result["image_id"] == record["image_id"]
    assert result["platform"] == PLATFORM
    output.seek(0)
    name = record["image_id"].split(":")[1] + ".json"
    with tarfile.open(fileobj=output, mode="r:") as tar:
        assert set(tar.getnames()) == {"manifest.json", name, "layers/0.tar"}
        assert tar.extractfile(name).read() == config
        assert tar.extractfile("layers/0.tar").read() == layer
        assert json.load(tar.extractfile("manifest.json")) == [
            {"Config": name, "RepoTags": None, "Layers": ["layers/0.tar"]}]


@pytest.mark.parametrize("attack", ["bad_layer", "bad_labels", "extra_image"])
def test_approved_bytes_still_require_valid_image_structure(attack):
    import io
    record, data, _, _ = updater_archive_fixture(**{attack: True})
    with pytest.raises(ValueError):
        approval.normalize_updater_download(record, io.BytesIO(data), io.BytesIO())


@pytest.mark.parametrize("change", [{"archive_sha256": "0"*64}, {"image_id": "sha256:"+"0"*64},
    {"version": "1.2.0"}, {"platform": "linux/arm64"}])
def test_normalization_requires_exact_approval(change):
    import io
    record, data, _, _ = updater_archive_fixture()
    with pytest.raises(ValueError):
        approval.normalize_updater_download({**record, **change}, io.BytesIO(data), io.BytesIO())


def test_stage_requires_exact_approved_version(tmp_path, monkeypatch, publisher):
    from worker import core_update_tools as tools
    monkeypatch.setattr(tools.assets, "local_docker", lambda: PLATFORM)
    monkeypatch.setattr(approval, "download_updater_archive",
                        lambda *a: pytest.fail("unapproved download"))
    with pytest.raises(ValueError, match="not approved"):
        tools.stage_approved_updater("1.0.0", "1.2.0", tmp_path)


def test_stage_rechecks_approval_before_load(tmp_path, monkeypatch, publisher):
    from worker import core_update_tools as tools
    tmp_path.chmod(0o700)
    monkeypatch.setattr(tools.assets, "local_docker", lambda: PLATFORM)
    record = approval.resolve_updater("1.0.0", PLATFORM)
    records = iter([record, {**record, "approval_commit": "0"*40}])
    monkeypatch.setattr(approval, "resolve_updater", lambda *args: next(records))

    def download(approved, destination):
        assert approved == record
        destination.write_bytes(b"fixture")
        return destination

    monkeypatch.setattr(approval, "download_updater_archive", download)
    monkeypatch.setattr(tools, "load_verified_updater",
                        lambda *a: pytest.fail("withdrawn artifact must not load"))
    with pytest.raises(ValueError, match="approval changed"):
        tools.stage_approved_updater("1.0.0", "1.1.0", tmp_path)
    assert not list(tmp_path.iterdir())


def test_stage_only_returns_local_verified_identity(tmp_path, monkeypatch, publisher):
    from worker import core_update_tools as tools
    tmp_path.chmod(0o700)
    monkeypatch.setattr(tools.assets, "local_docker", lambda: PLATFORM)
    record = approval.resolve_updater("1.0.0", PLATFORM)
    monkeypatch.setattr(approval, "resolve_updater", lambda *a: record)

    def download(approved, destination):
        assert approved == record
        destination.write_bytes(b"fixture")
        return destination

    monkeypatch.setattr(approval, "download_updater_archive", download)
    local = {"format": 1, "version": "1.1.0", "image_id": "sha256:"+"9"*64}

    def load(approved, source, stage):
        assert approved == record and source.parent == stage
        assert source.read_bytes() == b"fixture"
        return local

    monkeypatch.setattr(tools, "load_verified_updater", load)
    assert tools.stage_approved_updater("1.0.0", "1.1.0", tmp_path) == local
    assert not list(tmp_path.iterdir())
