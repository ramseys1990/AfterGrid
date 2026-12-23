"""Exercise digest-only delivery on a disposable GitHub Actions runner."""
import core_update_tools as update
import os
import re
import subprocess


REGISTRY = "127.0.0.1:5000"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=300).strip()


def main():
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("Requires a disposable hosted runner")
    commit = os.environ["GITHUB_SHA"]
    arch = docker("version", "--format", "{{.Server.Arch}}")
    assert arch in ("amd64", "arm64")
    refs = {}
    tags = {}
    for service in ("core", "worker"):
        local = f"aftergrid-candidate/{service}:{commit}-{commit[:12]}"
        repo = f"{REGISTRY}/aftergrid-{service}"
        tag = f"{repo}:candidate"
        docker("tag", local, tag)
        result = docker("push", tag)
        digest = re.search(r"digest: (sha256:[a-f0-9]{64})\b", result)
        if not digest:
            raise RuntimeError("Missing registry digest")
        refs[service] = digest[1]
        tags[service] = tag
        docker("image", "rm", local)

    # Move the core tag to the wrong image. A tag-based download would now fail.
    docker("tag", tags["worker"], tags["core"])
    docker("push", tags["core"])
    docker("image", "rm", *tags.values())
    # Exercise the same pull and verification path as the appliance.
    update.CORE_IMAGE_PREFIX = REGISTRY + "/aftergrid-"
    pair = update.pull_candidate(refs, commit, commit[:12], "linux/" + arch)
    for service, item in pair.items():
        update.image_ref_matches(item["tag"], item["image"])
        assert item["tag"] == f"aftergrid-candidate/{service}:{commit}-{commit[:12]}"
    try:
        update.pull_candidate(refs, "0" * 40, "1" * 12, "linux/" + arch)
    except ValueError as exc:
        if str(exc) != "Prebuilt image identity mismatch":
            raise
    else:
        raise AssertionError("Accepted images from another release")
    print(f"Verified both pinned images on linux/{arch} after the tag changed")


if __name__ == "__main__":
    main()
