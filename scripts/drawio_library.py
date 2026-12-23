"""Build the Plan sidebar library with the same native shapes as the diagram exporter."""
import base64
import json
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as ET
import zlib

import diagram
from ds_export import _SHAPES, _font_style, _span, to_drawio

OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "Diagram-Studio-Plan.xml"
T = diagram.THEMES["plan"]
FONT = _font_style(T["font"]) + "html=1;whiteSpace=wrap;"


def line(text, role="ink", size=14, weight=600):
    return _span(dict(text=text, color=T[role], size=size, weight=weight))


def box(label, fill="bg", border="ink", extra="", w=180, h=60, *, x=0, name="2"):
    style = (f"fillColor={T.get(fill, fill)};strokeColor={T.get(border, border)};"
             f"strokeWidth=1;{FONT}{extra}")
    cell = ET.Element("mxCell", id=name, parent="1", vertex="1", value=label, style=style)
    ET.SubElement(cell, "mxGeometry", x=str(x), y="0", width=str(w), height=str(h),
                  attrib={"as": "geometry"})
    return cell


def edges(kind, verb, attached=False):
    # A loose connector needs just one draggable line. Keep the full tape for
    # the example where both strokes can follow the same pair of terminals.
    spec = diagram._edge_styles()[kind].copy()
    if not attached:
        spec.pop("tape", None)
    spec.update(pts=[(0, 15), (180, 15)], fsid="", tsid="", start=False, end=True)
    scene = dict(items=[], edges=[spec], w=180, h=30, bg=T["bg"])
    cells = ET.fromstring(to_drawio(scene, T)).findall(".//mxCell[@edge]")
    for cell in cells:
        style = cell.get("style").replace("edgeStyle=none", "edgeStyle=orthogonalEdgeStyle")
        if attached:
            cell.attrib.update(source="2", target="3")
            cell.find("mxGeometry")[:] = []
        if cell.get("id") == "e0":
            cell.set("value", verb)
            bg = T["accent"] if kind == "key" else T["bg"]
            style += (f"{_font_style(T['font'])}fontSize=13;fontColor={spec.get('lc', spec['c'])};"
                      f"labelBackgroundColor={bg};")
        cell.set("style", style)
    return cells


def entry(title, *cells, size=None):
    if size is None:
        geo = cells[0].find("mxGeometry")
        size = int(geo.get("width")), int(geo.get("height"))
    model = ET.Element("mxGraphModel")
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")
    root.extend(cells)
    # draw.io uses encodeURIComponent, raw DEFLATE and then base64.
    xml = ET.tostring(model, encoding="unicode")
    compressor = zlib.compressobj(wbits=-15)
    data = compressor.compress(quote(xml, safe="~()*!.'-").encode()) + compressor.flush()
    return dict(title=title, w=size[0], h=size[1], xml=base64.b64encode(data).decode())


def library():
    yield entry("Service", box(line("Service") + "<br>" + line("Responsibility", "muted", 12.5, 500)))
    yield entry("Actor", box(line("Actor"), extra=_SHAPES["terminal"], w=140, h=40))
    yield entry("Key component", box(line("Key component", "bg"), "ink"))
    yield entry("Primary", box(line("Primary", "on_accent"), "accent", "on_accent"))
    yield entry("External", box(line("External"), "none", "muted", "dashed=1;dashPattern=4 3;"))
    yield entry("Muted", box(line("Muted", "muted"), "plane", "muted"))
    yield entry("Warning", box(line("Warning", "hazard"), border="hazard"))
    for shape, style in _SHAPES.items():
        title = shape.replace("-", " ").capitalize()
        yield entry(title, box(line(title), extra=style))
    for title, fill, border in [
        ("Private zone", "plane", "none"), ("Nested group", "plane2", "none"),
        ("Public boundary", "bg", "muted"), ("Cloud boundary", "bg", "ink"),
    ]:
        style = ("container=1;collapsible=0;recursiveResize=0;align=left;"
                 "verticalAlign=top;spacingLeft=12;spacingTop=8;")
        if border == "muted":
            style += "dashed=1;dashPattern=4 3;"
        yield entry(title, box(line(title, size=14.5, weight=700), fill, border, style, 420, 240))
    for kind, verb in [
        ("sync", "requests"), ("async", "publishes"), ("egress", "sends"),
        ("auth", "authenticates"), ("data", "reads"), ("warn", "rejects"),
        ("opt", "may retry"), ("key", "submits"),
    ]:
        yield entry(f"{kind} arrow", *edges(kind, verb), size=(180, 30))
    for role in ["Person", "Software system", "External system", "Container", "Component"]:
        label = "<br>".join([line(role.upper(), "muted", 11, 700), line("Name", size=15),
                            line("Responsibility", "muted", 12.5, 500)])
        style = "align=left;spacingLeft=23;"
        border = "ink"
        if role in ("Person", "External system"):
            border = "muted"
            style += "dashed=1;dashPattern=4 3;"
        yield entry("C4 " + role, box(label, border=border, extra=style, w=240, h=90))
    yield entry("Highlighted flow", box(line("Order service")),
                box(line("Orders"), extra=_SHAPES["database"], x=360, name="3"),
                *edges("key", "writes orders", attached=True), size=(540, 60))


if __name__ == "__main__":
    entries = list(library())
    OUTPUT.write_text(f"<mxlibrary>{json.dumps(entries, indent=2)}</mxlibrary>\n", encoding="utf-8")
    print(f"Wrote {len(entries)} entries to {OUTPUT}")
