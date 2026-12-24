"""Run the unmodified published updater on an empty GitHub-hosted guest."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time



def main():
    if os.geteuid() or os.environ.get("AFTERGRID_DISPOSABLE_RECOVERY_TEST") != "1":
        raise RuntimeError("Disposable hosted runner required")
    archive, candidate_archive, commit = sys.argv[1:]
    import hashlib
    expected = {
        "2.0.0": ("a82d51bd7775311cf7e9ecf7e5a98c29adc358703b34b6f87a412d80c7364b90", "b0d14ce6cdfb0f10f2b5f4f282c912f8c1dd2839b5ea3f2525606e20ce1838ec"),
        "2.0.1": ("4efd4a160e289d88b0e32e54b1e576c19a3e07b88af611f20e4c347bdae286ee", "981e7839ece87207f71238f5933804bd9b073a8c80478b1a5bef507be8ff401e"),
        "2.0.2": ("4abd98349ef3c09b695a65d93013f15c59739656b1a0e3512b52648f686dc015", "cb7387394df13e625cc0713abbd51974af40c5eb59e3cb2de645fcca1950425b"),
    }
    target_version = (Path(__file__).resolve().parents[1] / "core/VERSION").read_text().strip()
    prior = os.environ["PRIOR"]
    archive_hash, source_hash = expected[prior]
    with Path(archive).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != archive_hash:
            raise RuntimeError("Expected the pinned prior release archive")
    if subprocess.check_output(["docker", "ps", "-aq"]).strip():
        raise RuntimeError("Expected empty Docker host")
    with tempfile.TemporaryDirectory(prefix="aftergrid-guided-ci-") as work:
        staging = Path(work)
        root = staging / "original"
        root.mkdir(mode=0o700)
        subprocess.run(["tar", "-xzf", archive, "--strip-components=1", "-C", root], check=True)
        sys.path.insert(0, str(root / "worker"))
        import core_update_tools as old
        from recovery_core_smoke import BASE, call, client

        assert Path(old.assets.__file__).parent == root / "worker"
        assert Path(old.__file__).parent == root / "worker"
        assert old.source_version(root) == prior
        assert old.candidate_source_digest(root) == source_hash
        (root / ".env").write_text(
            f"AFTERGRID_BIND=127.0.0.1\nAFTERGRID_PORT=8080\nAFTERGRID_ORIGIN={BASE}\nAFTERGRID_ROOT={root}\n")
        for name in ("data/core", "content/kiwix", "content/maps", "content/routing", "content/media"):
            folder = root / name
            folder.mkdir(parents=True)
            os.chown(folder, 10001, 10001)
        token = root / "data/core/setup-token"
        token.write_text(secrets.token_hex(24))
        token.chmod(0o600)
        os.chown(token, 10001, 10001)
        compose = ["docker", "compose", "--project-name", "aftergrid-core",
                   "--project-directory", str(root), "--file", str(root / "compose.yaml"),
                   "--env-file", str(root / ".env")]
        try:
            subprocess.run([*compose, "up", "-d", "--build", "--wait", "--wait-timeout", "120"], check=True)
            browser = client()
            call(browser, "/api/setup", {"username": "admin", "password": secrets.token_hex(24),
                 "token": token.read_text(), "server_name": "Upgrade fixture"}, 201)
            call(browser, "/api/admin/first-run", {"modules": []}, 202)
            call(browser, "/api/admin/households", {"name": "Retained household"})
            def probe(version):
                status = call(browser, "/api/status")
                assert status["server_name"] == "Upgrade fixture"
                assert status["version"] == version, status["version"]
                assert call(browser, "/api/households")["households"][0]["name"] == "Retained household"

            probe(prior)
            print(f"Published {prior} is serving retained household data.", flush=True)
            package = Path(candidate_archive)
            candidate = old.prepare(root, staging, package, commit, old.assets.sha256_file(package),
                                    expected_version=target_version)
            old.retain_previous(root, candidate)
            jobs = call(browser, "/api/admin/jobs")
            assert not any(job["state"] in ("running", "queued") for job in jobs)
            marker = root / "data/core/recovery-maintenance.json"
            old.write_private_json(marker, {"format": 1, "phase": "updating", "modules": [],
                "backup_mode": "skip", "baseline_job": max((j["id"] for j in jobs), default=0),
                "candidate_sha256": old.assets.sha256_file(candidate / "candidate.json"),
                "claimed_at": int(time.time())})
            os.chown(marker, 10001, 10001)
            trial = old.candidate_trial(root, candidate, lambda: probe(target_version))
            assert trial["phase"] == "returned_to_previous" and trial["trial_verified"]
            probe(prior)
            print("Trial verified and previous services restored.", flush=True)
            result = old.promote_disposable(root, candidate, lambda: probe(target_version))
            assert result["phase"] == "promoted"
            old.finish_disposable_promotion(root, candidate)
            probe(target_version)
            assert old.source_version(root) == target_version
            assert (root / "worker/routing/build.sh").is_file()
            assert (root / "worker/routing/serve.sh").is_file()
            assert (root / "worker/routing-serve.yaml").is_file()
            print("Canonical promotion retained the session, household and server settings.", flush=True)
        finally:
            subprocess.run([*compose, "down", "--volumes"], check=True)


if __name__ == "__main__":
    main()
