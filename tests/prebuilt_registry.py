"""Exercise digest-only delivery on a disposable GitHub Actions runner."""
import json
import os
import re
import subprocess


REGISTRY = "127.0.0.1:5000"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=300).strip()


def verify_pair(images, commit, arch):
    if set(images) != {"core", "worker"}:
        raise ValueError("Incomplete core pair")
    for service, image in images.items():
        labels = image["Config"]["Labels"]
        if (image["Os"] != "linux" or image["Architecture"] != arch
                or labels.get("org.aftergrid.component") != service
                or labels.get("org.opencontainers.image.revision") != commit
                or labels.get("org.opencontainers.image.source") != "https://github.com/ramseys1990/AfterGrid"):
            raise ValueError(f"Wrong {service} image")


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
        refs[service] = f"{repo}@{digest[1]}"
        tags[service] = tag
        docker("image", "rm", local)

    # Move the core tag to the wrong image. A tag-based download would now fail.
    docker("tag", tags["worker"], tags["core"])
    docker("push", tags["core"])
    docker("image", "rm", *tags.values())
    images = {}
    for service, ref in refs.items():
        docker("pull", ref)
        images[service] = json.loads(docker("image", "inspect", ref))[0]
    verify_pair(images, commit, arch)
    for bad, revision, platform in [
            (images, "wrong-revision", arch),
            (images, commit, "wrong-architecture"),
            ({"core": images["worker"], "worker": images["worker"]}, commit, arch),
            ({"core": images["core"]}, commit, arch)]:
        try:
            verify_pair(bad, revision, platform)
        except ValueError:
            continue
        raise AssertionError("Accepted a mismatched or incomplete pair")
    print(f"Verified both pinned images on linux/{arch} after the tag changed")


if __name__ == "__main__":
    main()
