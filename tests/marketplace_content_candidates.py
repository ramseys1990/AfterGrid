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
def main(output):
    results=[]
    for key in KEYS:
        size,sha=metadata(key)
        if size>64*1024**2:
            raise ValueError("Candidate exceeds small acceptance archive budget")
        results.append({"key":key,"size_bytes":size,"sha256":sha,
                        "metadata_origin":"https://lb.download.kiwix.org"+key+".meta4"})
    output=Path(output)
    with output.open("x",encoding="utf-8") as f:
        json.dump(results,f,indent=2)
        f.write("\n")
    print(json.dumps(results,indent=2))
if __name__=="__main__":
    main(sys.argv[1])
