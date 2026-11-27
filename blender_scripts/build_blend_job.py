"""One Spatial JSON -> one editable .blend (runs inside Blender's Python).

blender --background --factory-startup --python-exit-code 1 --python build_blend_job.py -- \
        --json DATA.json --out OUT.blend --candidate-id GEN-01 --sheet-id DS-GEN-01-xxxxxxxxxxxx

Exit 0 = saved; exit 3 = the Spatial JSON was refused (unit/schema/id rules of spatial_to_blend, message on the
BLEND_REJECTED line); any other non-zero code is an unexpected Blender/Python failure.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spatial_to_blend as s2b  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
args = {A[i].lstrip("-"): A[i + 1] for i in range(0, len(A) - 1, 2)}

try:
    result = s2b.build_blend(args["json"], args["out"], {
        "candidate_id": args.get("candidate-id", ""),
        "sheet_id": args.get("sheet-id", ""),
    })
except s2b.SpatialError as exc:
    print("BLEND_REJECTED " + json.dumps({"type": type(exc).__name__, "message": str(exc)}, ensure_ascii=False))
    sys.exit(3)
print("BLEND_RESULT " + json.dumps(result, ensure_ascii=False))
