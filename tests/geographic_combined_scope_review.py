"""Disposable scope review only; never use approximate equality to auto-select.

The production appliance has no GIS dependency for this test. Raw official
polygons, not simplified outline or bounding rectangles, are compared.
"""
import json
import sys
import time
import urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.geographic_index import request_index,GEOMETRY_INDEX,GEOMETRY_MAX_BYTES,boundaries,normalize
from core.region_presets import PRESETS,resolve_preset
from shapely.geometry import shape
from shapely.ops import unary_union

def main():
    for attempt in range(3):
        try:
            data,_,_=request_index(GEOMETRY_INDEX,GEOMETRY_MAX_BYTES)
            break
        except (urllib.error.URLError,TimeoutError):
            if attempt==2:raise
            time.sleep(5*(attempt+1))
    boundaries(data)  # existing native index validation first
    rows=normalize(data)
    names={"US Midwest","US Northeast","US Pacific","US South","US West"}
    candidates=[r for r in rows if r["name"] in names and r["path"]]
    assert {r["name"] for r in candidates}==names
    raw={x["properties"]["id"]:x.get("geometry") for x in data["features"]}
    def geom(ident):
        if not raw.get(ident):return None
        g=shape(raw[ident])
        return g if g.is_valid and not g.is_empty else None
    results=[]
    for key in PRESETS:
        pack=resolve_preset(rows,key)
        parts=[geom(r["id"]) for r in pack["members"]]
        union=unary_union(parts) if pack["complete"] and parts and all(g is not None for g in parts) else None
        comparisons=[]
        for candidate in candidates:
            official=geom(candidate["id"])
            exact=union is not None and official is not None and union.is_valid and union.equals(official)
            comparisons.append({"id":candidate["id"],"name":candidate["name"],"exact_polygon_match":bool(exact),
                                "comparable":bool(union is not None and official is not None and union.is_valid)})
        results.append({"preset":key,"members":[r["id"] for r in pack["members"]],
                        "missing":pack["missing"],"ambiguous":pack["ambiguous"],"comparisons":comparisons})
    Path("combined-scope-review.json").write_text(json.dumps(results,indent=2))
    print(json.dumps(results),flush=True)
    # Test records evidence; a match requires separate reviewed implementation.
    # An invalid/unavailable polygon remains unknown, not an asserted mismatch.
    assert len(results)==len(PRESETS)
if __name__=="__main__":main()
