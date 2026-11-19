"""CADCraft file bridge: immutable, unapproved DXF previews from Exhibit OS models.

No DWG write-back, MCP commands or changes to original project drawings.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import ezdxf

from engine import asset_shape, validate

INSTALL = Path("C:/Program Files/ArtCraft/CADCraft")
CLI = INSTALL / "cadcraft-cli.exe"
GUI = INSTALL / "cadcraft.exe"


def installed() -> bool:
    return CLI.is_file() and GUI.is_file()


def make_preview(model: dict, dest: Path) -> None:
    """Export the validated concept geometry to a NEW DXF, never edit a source."""
    if model.get("geometry_unit") != "m":
        raise ValueError("CADCraft DXF preview requires model geometry in metres")
    report = validate(model)
    if report["errors"]:
        raise ValueError("Invalid spatial model; CADCraft preview refused")

    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6  # model XY coordinates are metres
    names = ("SITE_BOUNDARY", "OBSTACLE", "EXHIBIT_ZONE",
             "EXHIBIT_ASSET", "EXHIBIT_ROUTE", "ENTRANCE", "EXIT")
    for name in names:
        if name not in doc.layers:
            doc.layers.new(name)
    msp = doc.modelspace()

    def outline(coords, layer):
        msp.add_lwpolyline([(float(x), float(y)) for x, y in coords],
                           close=True, dxfattribs={"layer": layer})

    outline(model["site"]["boundary"], "SITE_BOUNDARY")
    for obstruction in model["site"].get("obstacles", []):
        outline(obstruction["polygon"], "OBSTACLE")
    for zone in model["zones"]:
        outline(zone["polygon"], "EXHIBIT_ZONE")
    for asset in model["assets"]:
        outline(list(asset_shape(asset).exterior.coords)[:-1], "EXHIBIT_ASSET")
    nodes = {x["id"]: x["point"] for x in model["circulation"]["nodes"]}
    for edge in model["circulation"]["edges"]:
        msp.add_line(nodes[edge["from"]], nodes[edge["to"]],
                     dxfattribs={"layer": "EXHIBIT_ROUTE"})
    for layer, key in (("ENTRANCE", "entrances"), ("EXIT", "exits")):
        for portal in model["site"].get(key, []):
            msp.add_point(portal["point"], dxfattribs={"layer": layer})

    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise FileExistsError("Previous CADCraft preview exists; never overwrite")
    staged = dest.with_name(dest.stem + ".tmp.dxf")
    if staged.exists():
        raise FileExistsError("Previous staged CAD export exists")
    try:
        doc.saveas(staged)
        staged.replace(dest)
    finally:
        staged.unlink(missing_ok=True)


def inspect_preview(path: Path) -> dict:
    """Verify CADCraft itself accepts the generated DXF; no file conversion."""
    if not installed():
        raise FileNotFoundError("CADCraft desktop and CLI were not found")
    result = subprocess.run([str(CLI), "info", "--compact", str(path)],
                            capture_output=True, text=True, timeout=20, check=True)
    info = json.loads(result.stdout)
    layers = {x["name"] for x in info.get("layers", [])}
    if not {"SITE_BOUNDARY", "EXHIBIT_ZONE", "EXHIBIT_ROUTE"} <= layers:
        raise ValueError("CADCraft lost essential concept drawing layers")
    if not info.get("entityCount"):
        raise ValueError("CADCraft read no entities from concept preview")
    if info.get("skipped", {}).get("count", 0):
        raise ValueError("CADCraft skipped entities when reading concept preview")
    return {"entity_count": info["entityCount"], "layers": sorted(layers),
            "read_notes": info.get("readNotes", [])}


def open_preview(path: Path) -> int:
    """Only call for an explicit local user action; file must be our new copy."""
    if not installed():
        raise FileNotFoundError("CADCraft GUI is not installed")
    return subprocess.Popen([str(GUI), str(path)],
                            cwd=str(INSTALL), close_fds=True).pid
