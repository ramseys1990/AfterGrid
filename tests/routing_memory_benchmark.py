"""Disposable Northeast build benchmark; never used by production routing."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

GIB = 1024**3
IMAGE = "ghcr.io/valhalla/valhalla:3.9.3"
SCRIPTS = Path(__file__).resolve().parents[1] / "modules/routing"
ROUTE_CHECK = r'''
import json, socket, time, urllib.request
assert {name for _,name in socket.if_nameindex()} == {"lo"}
base = "http://127.0.0.1:8002"
for _ in range(90):
    try:
        with urllib.request.urlopen(base+"/status",timeout=2) as response:
            assert response.status == 200
        break
    except OSError:
        time.sleep(1)
else:
    raise RuntimeError("Offline service not ready")
locations=[{"lon":-71.3826,"lat":41.8787},{"lon":-71.3549,"lat":41.8978}]
results={}
for mode in ("auto","pedestrian","bicycle"):
    body=json.dumps({"locations":locations,"costing":mode,"units":"kilometers"}).encode()
    request=urllib.request.Request(base+"/route",data=body,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(request,timeout=30) as response:
        trip=json.load(response)["trip"]
    summary=trip["summary"]
    assert summary["length"] > 1 and summary["time"] > 0 and trip["legs"][0]["maneuvers"]
    results[mode]={"km":summary["length"],"seconds":summary["time"]}
print(json.dumps(results))
'''

def docker(*args, **kwargs):
    return subprocess.check_output(["docker", *map(str,args)], text=True, **kwargs).strip()

def emit(data):
    print(json.dumps(data, sort_keys=True), flush=True)

def counters(path):
    return {key:int(value) for key,value in (line.split() for line in path.read_text().splitlines())}

def scalar(path):
    return int(path.read_text().strip())

def memory_available():
    return counters_meminfo()["MemAvailable"] * 1024

def counters_meminfo():
    return {row.split(":")[0]:int(row.split()[1]) for row in Path("/proc/meminfo").read_text().splitlines()}

def container_args(directory, scripts=SCRIPTS):
    return ["--network","none","--pull","never","--read-only","--tmpfs","/tmp",
            "--cap-drop","ALL","--security-opt","no-new-privileges",
            "--user",f"{os.getuid()}:{os.getgid()}",
            "-v",f"{directory}:/routing","-v",f"{scripts}:/aftergrid:ro"]

def cgroup_of(pid):
    rows=Path(f"/proc/{pid}/cgroup").read_text().splitlines()
    entry=[row[3:] for row in rows if row.startswith("0::")]
    assert len(entry)==1 and entry[0].startswith("/") and ".." not in Path(entry[0]).parts
    path=Path("/sys/fs/cgroup") / entry[0].lstrip("/")
    assert path != Path("/sys/fs/cgroup") and (path/"memory.max").exists()
    return path

def sample(cgroup):
    stat=counters(cgroup/"memory.stat")
    result={"current":scalar(cgroup/"memory.current"),"peak":scalar(cgroup/"memory.peak"),
            "swap":scalar(cgroup/"memory.swap.current"),"events":counters(cgroup/"memory.events"),
            "stat":{k:stat.get(k,0) for k in ("anon","file","kernel","file_dirty","file_writeback")},
            "cpu":counters(cgroup/"cpu.stat")}
    if (cgroup/"memory.pressure").exists():
        result["pressure"]=(cgroup/"memory.pressure").read_text().strip()
    if (cgroup/"memory.swap.peak").exists():
        result["swap_peak"]=scalar(cgroup/"memory.swap.peak")
    return result

def check_routes(directory, name):
    args=container_args(directory)
    # Completed graph mounted read-only; this is a serving check, not the build cap.
    args[args.index(f"{directory}:/routing")]=f"{directory}:/routing:ro"
    docker("run","-d","--name",name,*args,"--entrypoint","/bin/sh",IMAGE,"/aftergrid/serve.sh")
    try:
        output=subprocess.check_output(["docker","exec","-i",name,"python3","-"],
                                      input=ROUTE_CHECK,text=True,timeout=210)
        return json.loads(output)
    finally:
        subprocess.run(["docker","rm","-f",name],check=False,stdout=subprocess.DEVNULL)

def compare_routes(reference, current):
    for mode, expected in reference.items():
        for field in ("km","seconds"):
            assert abs(current[mode][field]-expected[field]) <= max(.01, .05*expected[field]), (mode,field)

def attempt(root, source, cap, threads=2):
    directory=root/f"build-{cap}g"
    directory.mkdir()
    os.link(source,directory/"region.osm.pbf")
    name=f"aftergrid-routing-benchmark-{cap}g"
    budget=cap*GIB
    assert memory_available() >= budget+2*GIB, "Host memory headroom below test reserve"
    assert shutil.disk_usage(directory).free >= 20*GIB, "Disposable build disk headroom below 20 GiB"
    free=shutil.disk_usage(directory).free
    minimum=free
    maxima={}
    last={}
    started=time.monotonic()
    count=0
    state={}
    scripts=SCRIPTS
    if threads==1:
        scripts=directory/"benchmark-scripts"
        shutil.copytree(SCRIPTS,scripts)
        config=scripts/"config.sh"
        original=config.read_text()
        assert original.count("--mjolnir-concurrency 2")==1
        config.write_text(original.replace("--mjolnir-concurrency 2","--mjolnir-concurrency 1"))
    else:
        assert threads==2
    args=container_args(directory,scripts)
    # Verify the actual cgroup before releasing the native build.
    command='i=0; while test ! -f /routing/.benchmark-start; do i=$((i+1)); test "$i" -lt 60 || exit 125; sleep 1; done; exec /bin/sh /aftergrid/build.sh initial'
    try:
        docker("run","-d","--name",name,*args,"--memory",budget,"--memory-swap",budget,
               "-v",f"{source}:/routing/region.osm.pbf:ro","--entrypoint","/bin/sh",IMAGE,"-ec",command)
        pid=int(docker("inspect","-f","{{.State.Pid}}",name))
        cg=cgroup_of(pid)
        assert scalar(cg/"memory.max")==budget and scalar(cg/"memory.swap.max")==0, "No-swap limit not enforced"
        # Reject a constrained parent with inadequate effective headroom.
        parent=cg.parent
        while parent != Path("/sys/fs/cgroup"):
            for key in ("memory.max","memory.high"):
                if (parent/key).exists():
                    value=(parent/key).read_text().strip()
                    if value!="max":
                        assert int(value)-scalar(parent/"memory.current") >= budget+2*GIB, "Ancestor headroom too low"
            parent=parent.parent
        emit({"case_gib":cap,"build_threads":threads,"effective_memory_max":budget,"effective_swap_max":0,
              "host_available":memory_available(),"free_before":free})
        (directory/".benchmark-start").touch()
        while True:
            state=json.loads(docker("inspect","-f","{{json .State}}",name))
            if not state["Running"]:
                break
            try:
                last=sample(cg)
            except FileNotFoundError:
                # Container can exit between inspect and sampling.
                time.sleep(.2)
                continue
            count+=1
            minimum=min(minimum,shutil.disk_usage(directory).free)
            for key in ("current","peak","swap","swap_peak"):
                if key in last:
                    maxima[key]=max(maxima.get(key,0),last[key])
            for key,value in last["stat"].items():
                maxima[key]=max(maxima.get(key,0),value)
            if count%15==0:
                emit({"case_gib":cap,"elapsed":round(time.monotonic()-started,1),"sample":last})
            if time.monotonic()-started>1800:
                subprocess.run(["docker","kill",name],check=False)
                raise RuntimeError("External benchmark safety deadline exceeded")
            time.sleep(1)
        minimum=min(minimum,shutil.disk_usage(directory).free)
        print(docker("logs",name,stderr=subprocess.STDOUT),flush=True)
        assert count>0, "No cgroup measurements collected"
        result={"case_gib":cap,"build_threads":threads,"exit_code":state["ExitCode"],"oom_killed":state["OOMKilled"],
                "seconds":round(time.monotonic()-started,1),"samples":count,"sampled_maxima":maxima,
                "last_sample":last,"sampled_filesystem_consumption":free-minimum}
        emit(result)
        assert maxima.get("swap",0)==0 and maxima.get("swap_peak",0)==0
        if state["ExitCode"]!=0:
            assert not (directory/"tiles/.aftergrid-ready").exists(), "Failed build published ready marker"
            return result
        assert (directory/"tiles/.aftergrid-ready").is_file()
        proof=(directory/"tiles/.aftergrid-source").read_text().split()
        assert int(proof[0])==source.stat().st_size
        with source.open("rb") as stream:
            assert proof[1]==hashlib.file_digest(stream,"sha256").hexdigest()
        result["graph_apparent_bytes"]=sum(p.stat().st_size for p in (directory/"tiles").rglob("*") if p.is_file())
        result["routes"]=check_routes(directory,name+"-serve")
        emit(result)
        return result
    finally:
        subprocess.run(["docker","rm","-f",name],check=False,stdout=subprocess.DEVNULL)
        shutil.rmtree(directory)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture",type=Path)
    parser.add_argument("--profile",choices=("original","single-thread"),default="single-thread")
    args=parser.parse_args()
    root=args.fixture.resolve()
    assert root.is_dir() and not root.is_symlink()
    source=root/"routing/region.osm.pbf"
    receipt=json.loads((root/"state/routing-download.json").read_text())
    assert receipt["region"]=="us-northeast" and receipt["state"]=="complete"
    assert source.stat().st_size==receipt["size_bytes"] and source.stat().st_size<=2*GIB
    with source.open("rb") as stream:
        assert hashlib.file_digest(stream,lambda:hashlib.md5(usedforsecurity=False)).hexdigest()==receipt["digest"]
    emit({"source":receipt["source_url"],"size":source.stat().st_size,"md5":receipt["digest"],
          "image":docker("image","inspect","-f","{{json .RepoDigests}}",IMAGE),
          "host_meminfo_kib":counters_meminfo()})
    # Compare the known reference only when the exact previously measured source is available.
    reference=({"auto":{"km":4.018,"seconds":286.665},
                "pedestrian":{"km":3.801,"seconds":2688.399},
                "bicycle":{"km":4.008,"seconds":871.261}}
               if receipt["digest"]=="56fb284ea782c20bdd850cb027cc12b9" else None)
    cases=((2,1),) if args.profile=="single-thread" else ((8,2),(4,2),(2,2))
    for cap,threads in cases:
        result=attempt(root,source,cap,threads)
        if result["exit_code"]!=0:
            oom=result["oom_killed"] or result["last_sample"]["events"].get("oom_kill",0)>0
            emit({"stopped_at_gib":cap,"build_threads":threads,"outcome":"unsupported-budget" if oom else "unexpected-build-failure",
                  "note":"A completed experiment is not a successful graph build."})
            # The 2 GiB stretch is exploratory; confirmed OOM and no ready graph are a measured
            # negative result, not a routing regression. Other failures stay red.
            return 0 if cap==2 and oom and result["exit_code"]==137 else 1
        if reference is None:
            reference=result["routes"]
        else:
            compare_routes(reference,result["routes"])
    return 0

if __name__=="__main__":
    raise SystemExit(main())
