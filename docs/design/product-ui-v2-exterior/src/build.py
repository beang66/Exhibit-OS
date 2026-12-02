# -*- coding: utf-8 -*-
import os, shutil, sys
sys.path.insert(0, os.path.dirname(__file__))
import screens as S
from lib import ROOT, ART

OUT = ROOT + r"\docs\design\product-ui-v2-exterior"
os.makedirs(OUT + r"\html", exist_ok=True)
os.makedirs(OUT + r"\assets", exist_ok=True)
for f in ("final-proposal-1440.png", "final-presentation-1440.png"):
    src = ROOT + r"\docs\design\product-ui-v1\ces2027-fixes-20261202" + "\\" + f
    if not os.path.exists(OUT + r"\assets" + "\\" + f):
        shutil.copy(src, OUT + r"\assets" + "\\" + f)

pages = {
    "d2-1-project-1440": S.d_project, "d2-2-brief-1440": S.d_brief, "d2-3-concept-1440": S.d_concept,
    "d2-4-spatial-1440": S.d_spatial, "d2-5-review-1440": S.d_review, "d2-6-deliverables-1440": S.d_deliver,
    "d2-1-project-390": S.m_project, "d2-2-brief-390": S.m_brief, "d2-3-concept-390": S.m_concept,
    "d2-4-spatial-390": S.m_spatial, "d2-5-review-390": S.m_review, "d2-6-deliverables-390": S.m_deliver,
}
try:
    import d0
    pages.update(d0.pages())
except ImportError:
    pass
import boards
pages.update(boards.pages())
only = sys.argv[1:]
for k, fn in pages.items():
    if only and not any(o in k for o in only):
        continue
    open(OUT + r"\html" + "\\" + k + ".html", "w", encoding="utf8").write(fn())
    print("wrote", k)
