"""Conservative routing memory profile selection (development evidence only).

A measured graph envelope is tied to reviewed source identity, not just PBF
size. Unknown regions must not be silently assigned an unvalidated low cap.
"""
import re

GIB=1024**3
RESERVE=2*GIB
# Exact native acceptance observations. Pacific was unrestricted, so its
# measured peak is not yet a successful capped build.
NORTHEAST_MD5="56fb284ea782c20bdd850cb027cc12b9"
PACIFIC_MD5="d3d4f652fc16d0e4c3297a26c312eda4"
PROFILES={
    ("us-northeast",1819005534,NORTHEAST_MD5):4*GIB,
}


def select_profile(region, size, digest, available, ancestor_headrooms, *, already_ready=False):
    if type(already_ready) is not bool:
        raise ValueError("Invalid graph readiness")
    if already_ready:
        return {"state":"retain","budget_bytes":None}
    if (not isinstance(region,str) or not region or type(size) is not int or size<=0
            or not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{32}",digest)):
        return {"state":"unknown-source","budget_bytes":None}
    if (type(available) is not int or available<0 or ancestor_headrooms is None
            or any(type(v) is not int or v<0 for v in ancestor_headrooms)):
        return {"state":"capacity-unknown","budget_bytes":None}
    effective=min([available,*ancestor_headrooms])
    budget=PROFILES.get((region,size,digest))
    if budget is None:
        return {"state":"profile-unverified","budget_bytes":None,
                "effective_available_bytes":effective}
    return {"state":"ready" if effective>=budget+RESERVE else "insufficient-headroom",
            "budget_bytes":budget,"effective_available_bytes":effective,
            "reserve_bytes":RESERVE}
