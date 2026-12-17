"""Disposable native Compose ownership and timeout checks; no provider download."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

from worker.routing_builder_lifecycle import GIB, LABEL, NAME, budget_override, follow_logs, reconcile_builder, run_builder

IMAGE = "ghcr.io/valhalla/valhalla:3.9.3"


def docker(*args, timeout=15):
    return subprocess.check_output(["docker", *args], text=True, timeout=timeout).strip()


def main():
    # A fresh hosted runner only. The serving service is a distinct container.
    assert not docker("ps", "-aq")
    docker("pull", IMAGE, timeout=180)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        # This fixture isolates lifecycle ownership, not routing graph correctness.
        script = root / "build.sh"
        script.write_text('#!/bin/sh\nset -eu\necho "native-lifecycle-$1"\ncase "$1" in initial) exit 0;; candidate) sleep 120;; *) exit 2;; esac\n')
        probe=Path("modules/routing/check-build-memory.py").resolve()
        inspector=root/"inspect-build.sh"
        inspector.write_text("printf 'build 7\\n'\n")
        # Use actual new capacity probe; fake inspector/source only for
        # isolated builder ownership checks, not graph validation.
        compose_file = root / "compose.json"
        compose_file.write_text(json.dumps({"services":{"routing":{
            "image":IMAGE,"entrypoint":["/bin/sh","-c","exec sleep 180"],
            "restart":"unless-stopped",
            "network_mode":"none","read_only":True,"cap_drop":["ALL"],
            "security_opt":["no-new-privileges:true"],
            "user":f"{os.getuid()}:{os.getgid()}",
            "volumes":[f"{script}:/aftergrid/build.sh:ro",
                       f"{probe}:/aftergrid/check-build-memory.py:ro",
                       f"{inspector}:/aftergrid/inspect-build.sh:ro"]}}}))
        compose = ("compose","--project-name","aftergrid-routing","--file",str(compose_file))
        docker(*compose,"up","-d","--pull","never",timeout=60)
        try:
            serving = docker(*compose,"ps","-q","routing")
            assert serving
            before = docker("inspect","-f","{{.Id}} {{.State.StartedAt}}",serving)
            run_builder(compose,docker,print,"initial",seconds=30)
            assert not docker("ps","-aq","--filter","name=^/"+NAME+"$")
            live=[]
            def capture(text):
                print(text,flush=True)
                if "native-lifecycle-candidate" in text:
                    assert docker("inspect","-f","{{.State.Running}}",NAME)=="true"
                    assert docker("inspect","-f","{{.HostConfig.RestartPolicy.Name}}",NAME) in ("","no")
                    live.append(text)
            try:
                run_builder(compose,docker,capture,"candidate",seconds=5,stream=follow_logs)
            except subprocess.TimeoutExpired:
                print("Native builder deadline expired as intended")
            else:
                raise AssertionError("Expected timeout")
            assert live, "No live progress before deadline"
            assert not docker("ps","-aq","--filter","name=^/"+NAME+"$")
            assert before == docker("inspect","-f","{{.Id}} {{.State.StartedAt}}",serving)
            assert docker("inspect","-f","{{.State.Running}}",serving) == "true"
            assert docker("inspect","-f","{{.HostConfig.RestartPolicy.Name}}",serving) == "unless-stopped"
            run_builder(compose,docker,print,"initial",seconds=30)
            # Simulate the original worker disappearing after a durable token
            # and a detached launch. A fresh worker reads the stored identity.
            journal = root / "interrupted-token"
            journal.write_text("b" * 32)
            docker(*compose,"run","-d","--no-deps","--pull","never","--name",NAME,
                   "--label",LABEL+"="+journal.read_text(),"--entrypoint","/bin/sh",
                   "routing","/aftergrid/build.sh","candidate",timeout=60)
            try:
                reconcile_builder(docker,"c"*32)
            except RuntimeError:
                pass
            else:
                raise AssertionError("Foreign token was accepted")
            assert docker("inspect","-f","{{.State.Running}}",NAME) == "true"
            assert reconcile_builder(docker,journal.read_text())
            assert not docker("ps","-aq","--filter","name=^/"+NAME+"$")
            assert before == docker("inspect","-f","{{.Id}} {{.State.StartedAt}}",serving)
            run_builder(compose,docker,print,"initial",seconds=30)
            # Test both supported caps with the same disposable lifecycle
            # fixture. This is enforcement evidence, not a 2 GiB graph pass.
            for budget in (4*GIB,2*GIB):
                override=root/"budget.json"
                override.write_text(json.dumps(budget_override(budget)))
                messages=[]
                run_builder((*compose,"--file",str(override)),docker,messages.append,
                            "initial",seconds=30,budget=budget,stream=follow_logs)
                assert "Routing build memory cap verified: "+str(budget)+" bytes" in "".join(messages)
                assert "native-lifecycle-initial" in "".join(messages)
                assert not docker("ps","-aq","--filter","name=^/"+NAME+"$")
            # An actual mismatch must never invoke the native command.
            messages=[]
            try:
                run_builder((*compose,"--file",str(override)),docker,messages.append,
                            "initial",seconds=30,budget=4*GIB,stream=follow_logs)
            except RuntimeError:
                pass
            else:
                raise AssertionError("Mismatched cap was accepted")
            assert "native-lifecycle-initial" not in "".join(messages)
            assert not docker("ps","-aq","--filter","name=^/"+NAME+"$")
            assert before == docker("inspect","-f","{{.Id}} {{.State.StartedAt}}",serving)
            assert docker("inspect","-f","{{.HostConfig.Memory}}",serving) == "0"
            # Actual visible parent headroom and enforced cap, then fixed
            # source-size guard. No fake cgroup or bypass of the gate.
            override.write_text(json.dumps(budget_override(2*GIB,visible_capacity=True)))
            messages=[]
            run_builder((*compose,"--file",str(override)),docker,messages.append,
                        "initial",seconds=30,budget=2*GIB,source_bytes=7,stream=follow_logs)
            assert "visible cgroup hierarchy" in "".join(messages)
            assert "native-lifecycle-initial" in "".join(messages)
            messages=[]
            try:
                run_builder((*compose,"--file",str(override)),docker,messages.append,
                            "initial",seconds=30,budget=2*GIB,source_bytes=8,stream=follow_logs)
            except RuntimeError:
                pass
            else:
                raise AssertionError("Changed source size admitted")
            assert "Routing source changed after inspection" in "".join(messages)
            assert "native-lifecycle-initial" not in "".join(messages)
            assert not docker("ps","-aq","--filter","name=^/"+NAME+"$")
            assert before == docker("inspect","-f","{{.Id}} {{.State.StartedAt}}",serving)
            print("Native ownership, timeout cleanup, restart reconciliation, build-only caps, visible capacity admission, source-size refusal, retry and unchanged service passed")
        finally:
            docker(*compose,"down",timeout=30)


if __name__ == "__main__":
    main()
