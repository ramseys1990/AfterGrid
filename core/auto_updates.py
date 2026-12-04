"""Opt-in weekly admission to the existing native module update job."""
import time

try:
    from . import module_releases
    from .worker_client import WorkerUnavailable
except ImportError:
    import module_releases
    from worker_client import WorkerUnavailable

# Routing and experimental TAK are not supported by the shared updater.
MODULES=frozenset(module_releases.SOURCES)-{"routing","tak"}
WEEK=7*24*60*60
ACTIVE={"queued","running"}
TERMINAL={"succeeded","failed","interrupted"}


def init(con):
    con.execute("""CREATE TABLE IF NOT EXISTS module_auto_updates (
        module TEXT PRIMARY KEY,
        enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
        backup INTEGER NOT NULL CHECK(backup IN (0,1)),
        next_due INTEGER NOT NULL,
        job INTEGER,
        result TEXT NOT NULL)""")


def policies(con):
    rows={}
    for row in con.execute("SELECT module,enabled,backup,next_due,job,result FROM module_auto_updates"):
        module,enabled,backup,due,job,result=row
        if (module not in MODULES or enabled not in (0,1) or backup not in (0,1)
            or type(due) is not int or due<0
            or (job is not None and (type(job) is not int or job<=0))
            or result not in ACTIVE|TERMINAL|{"not checked","current","ahead","check unavailable",
                "not running","backup unavailable","dispatching","unknown"}
            or (result in ACTIVE and job is None)):
            raise ValueError("Invalid automatic update policy")
        rows[module]={"enabled":bool(enabled),"backup":bool(backup),"next_due":due,
                      "job":job,"result":result}
    return rows


def save(con,module,row):
    con.execute("""INSERT INTO module_auto_updates VALUES (?,?,?,?,?,?)
        ON CONFLICT(module) DO UPDATE SET enabled=excluded.enabled,backup=excluded.backup,
        next_due=excluded.next_due,job=excluded.job,result=excluded.result""",
        (module,int(row["enabled"]),int(row["backup"]),row["next_due"],row["job"],row["result"]))


def configure(con,module,enabled,backup,now=None):
    if module not in MODULES or type(enabled) is not bool or type(backup) is not bool:
        raise ValueError("Select a supported application and explicit backup choice")
    now=int(time.time() if now is None else now)
    prior=policies(con).get(module)
    if prior and prior["result"] in ACTIVE|{"dispatching"}:
        if enabled:raise ValueError("Wait for the current update outcome")
        row={**prior,"enabled":False}
    else:
        row={"enabled":enabled,"backup":backup,"next_due":now+WEEK,
             "job":None,"result":"not checked"}
    save(con,module,row)
    return row


def tick(db,call,idle,now=None):
    """Called under existing portal mutation lock, never in recovery mode."""
    now=int(time.time() if now is None else now)
    with db() as con:
        rows=policies(con)
        for module,row in rows.items():
            if row["result"]=="dispatching":
                row.update(enabled=False,result="unknown")
                save(con,module,row)
    if not any(row["result"] in ACTIVE or (row["enabled"] and row["next_due"]<=now) for row in rows.values()):
        return
    code,jobs=call("/jobs")
    if code!=200 or not isinstance(jobs,list) or not all(isinstance(j,dict) for j in jobs):return
    with db() as con:
        for module,row in rows.items():
            if row["result"] not in ACTIVE:continue
            matches=[j for j in jobs if j.get("id")==row["job"]]
            state=matches[0].get("state") if len(matches)==1 and (matches[0].get("module"),matches[0].get("action"))==(module,"update") else "unknown"
            if state not in ACTIVE|TERMINAL:state="unknown"
            row["result"]=state
            if state in {"failed","interrupted","unknown"}:row["enabled"]=False
            save(con,module,row)
    if any(j.get("state") in ACTIVE for j in jobs):return
    due=sorted((row["next_due"],module) for module,row in rows.items()
               if row["enabled"] and row["next_due"]<=now and row["result"] not in ACTIVE)
    if not due:return
    idle()
    module=due[0][1]
    row=rows[module]
    # Persist the next weekly slot before contacting any publisher.
    row.update(next_due=now+WEEK,job=None,result="check unavailable")
    with db() as con:save(con,module,row)
    try:
        code,modules=call("/modules")
        if code!=200 or not isinstance(modules,list):return
        matches=[m for m in modules if m.get("id")==module]
        if len(matches)!=1 or matches[0].get("status")!="running":
            row["result"]="not running"
            if not matches or matches[0].get("status")=="not installed":row["enabled"]=False
        else:
            code,local=call("/versions/"+module)
            if code!=200 or local.get("manual_update_supported") is not True:return
            release=module_releases.discover(module,local)
            if release["installed_matches_reference"] is not True:return
            if release["comparison"] in {"current","ahead"}:
                row["result"]=release["comparison"]
            elif release["comparison"]!="newer":return
            else:
                version=release["latest_version"]
                code,image=call("/native-release-image-check",{"module":module,"version":version},timeout=45)
                if code!=200 or image.get("status")!="available" or image.get("update_available") is not True:return
                if row["backup"] and image.get("backup_supported") is not True:
                    row.update(enabled=False,result="backup unavailable")
                else:
                    idle()
                    # Durable claim before the worker call. Never repeat an
                    # uncertain dispatch, including after a portal restart.
                    row["result"]="dispatching"
                    with db() as con:save(con,module,row)
                    try:
                        code,result=call("/jobs",{"module":module,"action":"update","version":version,"backup":row["backup"]})
                        if code!=202 or type(result.get("id")) is not int or result["id"]<=0:
                            raise ValueError("Dispatch unconfirmed")
                        row.update(job=result["id"],result="queued")
                    except Exception:
                        row.update(enabled=False,result="unknown")
    except (WorkerUnavailable,OSError,ValueError,KeyError,TypeError,AttributeError):
        return
    with db() as con:save(con,module,row)
