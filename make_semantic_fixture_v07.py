"""Generate a hypothetical training DXF for Exhibit OS v0.7 CAD semantic review.

Every value is invented. This file MUST NEVER be treated as a measured site plan.
"""
from pathlib import Path
import ezdxf

root=Path(__file__).resolve().parent
target=root/"examples"/"synthetic_wall_door_v07.dxf"
doc=ezdxf.new("R2010")
doc.header["$INSUNITS"]=4 # mm
for name in ("SITE_BOUNDARY","WALL","COLUMN","DOOR_OPENING","ENTRANCE","EXIT"):
    doc.layers.new(name)
model=doc.modelspace()
origin=(100000,200000)
def xy(seq):
    return [(origin[0]+a*1000,origin[1]+b*1000) for a,b in seq]
def footprint(layer,poly):
    model.add_lwpolyline(xy(poly),close=True,dxfattribs={"layer":layer})
footprint("SITE_BOUNDARY",[[0,0],[12,0],[12,10],[0,10]])
footprint("WALL",[[0,4.8],[12,4.8],[12,5.2],[0,5.2]])
footprint("COLUMN",[[2,2],[2.5,2],[2.5,2.5],[2,2.5]])
footprint("DOOR_OPENING",[[5.2,4.7],[6.8,4.7],[6.8,5.3],[5.2,5.3]])
model.add_point(xy([[0,2]])[0],dxfattribs={"layer":"ENTRANCE"})
model.add_point(xy([[12,8]])[0],dxfattribs={"layer":"EXIT"})
doc.saveas(target)
print("SYNTHETIC_CAD_FIXTURE",target)
