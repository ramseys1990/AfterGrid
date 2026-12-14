"""Read only official upstream metadata; stage evidence, never publish a listing."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.downloads import metadata

KEYS=[
    "/zim/wikipedia/wikipedia_en_knots_maxi_2026-10.zim",
    "/zim/wikipedia/wikipedia_en_climate-change_mini_2026-10.zim",
    # Compact general education references, not a complete curriculum.
    "/zim/wikipedia/wikipedia_en_mathematics_mini_2026-06.zim",
    "/zim/wikipedia/wikipedia_en_chemistry_mini_2026-10.zim",
    "/zim/wikipedia/wikipedia_en_physics_mini_2026-10.zim",
]
# Metadata-only bounds from the reviewed directory sizes. These are test
# budgets, not changes to the native download or storage limits.
PREPAREDNESS={
    "/zim/zimit/ready.gov_en_all_2026-10.zim": 3072 * 1024**2,
    "/zim/stack_exchange/outdoors.stackexchange.com_en_all_2026-10.zim": 256 * 1024**2,
    "/zim/stack_exchange/gardening.stackexchange.com_en_all_2026-10.zim": 1024 * 1024**2,
    "/zim/stack_exchange/mechanics.stackexchange.com_en_all_2026-10.zim": 512 * 1024**2,
    "/zim/wikipedia/wikipedia_en_medicine_mini_2026-10.zim": 256 * 1024**2,
    "/zim/stack_exchange/sustainability.stackexchange.com_en_all_2026-10.zim": 64 * 1024**2,
    "/zim/stack_exchange/ham.stackexchange.com_en_all_2026-10.zim": 128 * 1024**2,
    "/zim/ifixit/ifixit_en_all_2025-12.zim": 4096 * 1024**2,
}

# New reference candidates; exact upstream identities must be verified.
EXPANSION={
    "/zim/zimit/based.cooking_en_all_2026-11.zim": 64 * 1024**2,
    "/zim/zimit/nhs.uk_en_medicines_2026-09b.zim": 64 * 1024**2,
    "/zim/zimit/100r.co_en_all_2026-11.zim": 256 * 1024**2,
    "/zim/zimit/cd3wdproject.org_en_all_2026-11.zim": 768 * 1024**2,
    "/zim/zimit/milneopentextbooks.org_en_all_2026-11.zim": 2048 * 1024**2,
    "/zim/zimit/developer.mozilla.org_en_all_2026-11.zim": 768 * 1024**2,
    "/zim/stack_exchange/cooking.stackexchange.com_en_all_2026-10.zim": 512 * 1024**2,
    "/zim/stack_exchange/woodworking.stackexchange.com_en_all_2026-10.zim": 256 * 1024**2,
    "/zim/stack_exchange/diy.stackexchange.com_en_all_2026-10.zim": 3072 * 1024**2,
}

# Optional broad references, not required downloads for a starter collection.
GENERAL_REFERENCE={
    "/zim/wikibooks/wikibooks_en_all_nopic_2026-10.zim": 5 * 1024**3,
    "/zim/wikipedia/wikipedia_en_all_mini_2026-09.zim": 16 * 1024**3,
}

def main(output,group="education"):
    groups={"education":dict.fromkeys(KEYS,64*1024**2), "preparedness":PREPAREDNESS, "expansion":EXPANSION, "general-reference":GENERAL_REFERENCE}
    if group not in groups:
        raise ValueError("Unknown candidate group")
    budgets=groups[group]
    results=[]
    for key,limit in budgets.items():
        try:
            size,sha=metadata(key)
            if not 0<size<=limit:
                results.append({"key":key,"state":"outside_review_budget","size_bytes":size})
                continue
            results.append({"key":key,"state":"verified","size_bytes":size,"sha256":sha,
                            "metadata_origin":"https://lb.download.kiwix.org"+key+".meta4"})
        except (OSError,ValueError) as exc:
            # Keep independent candidate results even if one upstream request fails.
            results.append({"key":key,"state":"metadata_unavailable","error":type(exc).__name__})
    output=Path(output)
    with output.open("x",encoding="utf-8") as f:
        json.dump(results,f,indent=2)
        f.write("\n")
    print(json.dumps(results,indent=2))
    if any(row["state"]!="verified" for row in results):
        raise SystemExit("Some candidate metadata remains unverified")
if __name__=="__main__":
    main(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else "education")
