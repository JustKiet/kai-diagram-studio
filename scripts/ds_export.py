"""Exporters for Diagram Studio: the scene read from the rendered page -> SVG and draw.io.

The browser has already laid everything out, so both exporters work from measured geometry:
- to_svg: boxes, shapes, text lines and wires as plain SVG. Fixed light colours sit in attributes (Word,
  Inkscape and other renderers use those); a <style> block switches the theme roles to the night palette under
  prefers-color-scheme: dark, which browsers and GitHub honour. The theme font is embedded.
- to_drawio: an uncompressed .drawio file. Regions become containers (moving a zone moves its contents),
  boxes become vertices with their text as an HTML label, connectors stay attached to their source and target
  at the same exit and entry points, and accent ("key") edges get their tape as a second edge underneath.
"""
import base64
import html
import re
import uuid
from pathlib import Path

ROLES = ("bg", "ink", "muted", "plane", "plane2", "soft", "hazard")
_SHAPES = {
    "database": "shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=7;",
    "object-storage": "shape=trapezoid;perimeter=trapezoidPerimeter;fixedSize=1;size=6;flipV=1;",
    "queue": "shape=cylinder3;direction=south;boundedLbl=1;backgroundOutline=1;size=7;",
    "stream": "shape=parallelogram;perimeter=parallelogramPerimeter;fixedSize=1;size=6;",
    "cache": "shape=card;size=10;",
    "document": "shape=note;size=10;",
    "decision": "shape=hexagon;perimeter=hexagonPerimeter2;fixedSize=1;size=14;",
    "terminal": "rounded=1;arcSize=50;",
}


def _q(v):
    """Escape for an XML attribute value."""
    return html.escape(str(v), quote=True)


def _n(v):
    """Compact number."""
    return f"{v:.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def _family(css_family):
    """First family name from a computed font-family list."""
    return css_family.split(",")[0].strip().strip("'\"") if css_family else "Helvetica"


def _bold(weight):
    try:
        return int(weight) >= 600
    except (TypeError, ValueError):
        return weight == "bold"


# ============================================================================ SVG
class _Paint:
    """Colour attributes plus role classes so a dark-mode rule can recolour them."""

    def __init__(self, theme):
        self.map, self.used = {}, set()
        night = theme.get("night") or {}
        for r in ROLES:
            if r in theme and r in night:
                self.map.setdefault(theme[r].lower(), r)

    def cls(self, prefix, colour):
        r = self.map.get((colour or "").lower())
        if r:
            self.used.add(r)
            return f"{prefix}-{r}"
        return ""

    def attrs(self, fill=None, stroke=None, fill_op=1.0, stroke_op=1.0, extra_cls=""):
        a, c = [], [extra_cls] if extra_cls else []
        a.append(f'fill="{fill}"' if fill else 'fill="none"')
        if fill:
            c.append(self.cls("f", fill))
            if fill_op < 1:
                a.append(f'fill-opacity="{_n(fill_op)}"')
        if stroke:
            a.append(f'stroke="{stroke}"')
            c.append(self.cls("s", stroke))
            if stroke_op < 1:
                a.append(f'stroke-opacity="{_n(stroke_op)}"')
        c = [x for x in c if x]
        if c:
            a.append(f'class="{" ".join(c)}"')
        return " ".join(a)

    def classify_markup(self, markup):
        """Add role classes to shapes inside copied SVG markup."""
        def fix(m):
            tag, attrs = m.group(1), m.group(2)
            classes = []
            f = re.search(r'\sfill="(#[0-9a-fA-F]{6})"', attrs)
            s = re.search(r'\sstroke="(#[0-9a-fA-F]{6})"', attrs)
            if f:
                classes.append(self.cls("f", f.group(1)))
            if s:
                classes.append(self.cls("s", s.group(1)))
            classes = [c for c in classes if c]
            return f'<{tag}{attrs}{f" class={chr(34)}{chr(32).join(classes)}{chr(34)}" if classes else ""}'
        return re.sub(r"<(path|rect|circle|ellipse|line|polyline|polygon)\b([^>]*?)(?=/?>)", fix, markup)


def _dash(style, width):
    if style == "dashed":
        return f' stroke-dasharray="{_n(max(4.0, 3.2 * width))} {_n(max(3.0, 2.6 * width))}"'
    if style == "dotted":
        return f' stroke-dasharray="{_n(width)} {_n(width * 1.8)}" stroke-linecap="round"'
    return ""


def _svg_box(it, paint):
    x, y, w, h = it["x"], it["y"], it["w"], it["h"]
    fill = it.get("fill")
    bs = it.get("borders") or [None] * 4
    present = [b for b in bs if b]
    uniform = len(present) == 4 and len({(b["w"], b["style"], b["c"]) for b in present}) == 1
    out = []
    if fill or uniform:
        bw = present[0]["w"] if uniform else 0
        rx = min(max(0.0, it.get("radius", 0) - bw / 2), (h - bw) / 2, (w - bw) / 2)
        stroke = present[0]["c"] if uniform else None
        a = paint.attrs(fill["c"] if fill else None, stroke, fill["a"] if fill else 1, present[0]["a"] if uniform else 1)
        sw = f' stroke-width="{_n(bw)}"' + _dash(present[0]["style"], bw) if uniform else ""
        out.append(f'<rect x="{_n(x + bw / 2)}" y="{_n(y + bw / 2)}" width="{_n(max(0.0, w - bw))}" '
                   f'height="{_n(max(0.0, h - bw))}"{f" rx={chr(34)}{_n(rx)}{chr(34)}" if rx > 0 else ""} {a}{sw}/>')
    if not uniform:
        for side, b in zip(("t", "r", "b", "l"), bs):
            if not b:
                continue
            bw = b["w"]
            if b["style"] == "solid":
                rect = {"t": (x, y, w, bw), "b": (x, y + h - bw, w, bw), "l": (x, y, bw, h), "r": (x + w - bw, y, bw, h)}[side]
                out.append(f'<rect x="{_n(rect[0])}" y="{_n(rect[1])}" width="{_n(rect[2])}" height="{_n(rect[3])}" '
                           f'{paint.attrs(b["c"], None, b["a"])}/>')
            else:
                line = {"t": (x, y + bw / 2, x + w, y + bw / 2), "b": (x, y + h - bw / 2, x + w, y + h - bw / 2),
                        "l": (x + bw / 2, y, x + bw / 2, y + h), "r": (x + w - bw / 2, y, x + w - bw / 2, y + h)}[side]
                out.append(f'<line x1="{_n(line[0])}" y1="{_n(line[1])}" x2="{_n(line[2])}" y2="{_n(line[3])}" '
                           f'{paint.attrs(None, b["c"], 1, b["a"])} stroke-width="{_n(bw)}"{_dash(b["style"], bw)}/>')
    if it.get("rot") and out:
        out = [f'<g transform="rotate({_n(it["rot"])} {_n(x + w / 2)} {_n(y + h / 2)})">'] + out + ["</g>"]
    return out


def _svg_text(t, paint, anchor="start", halo=None):
    a = paint.attrs(t["color"], halo, t.get("opacity", 1))
    extra = (f' stroke-width="4" stroke-linejoin="round" paint-order="stroke"' if halo else "")
    ls = f' letter-spacing="{_n(t["ls"])}"' if t.get("ls") else ""
    return (f'<text x="{_n(t["x"])}" y="{_n(t["y"])}" font-family="{_q(t["family"])}" font-size="{_n(t["size"])}" '
            f'font-weight="{_q(t["weight"])}" text-anchor="{anchor}"{ls} xml:space="preserve" {a}{extra}>{html.escape(t["text"])}</text>')


def _raw_svg(it):
    """Nest a self-contained SVG (Mermaid) at its measured box."""
    m = re.match(r"<svg\b([^>]*)>(.*)</svg>\s*$", it["markup"], re.S)
    if not m:
        return ""
    vb = re.search(r'viewBox="([^"]+)"', m.group(1))
    vb = f' viewBox="{vb.group(1)}"' if vb else ""
    return (f'<svg x="{_n(it["x"])}" y="{_n(it["y"])}" width="{_n(it["w"])}" height="{_n(it["h"])}"{vb}>'
            f'{m.group(2)}</svg>')


def to_svg(sc, theme, title=""):
    paint = _Paint(theme)
    body = [f'<rect width="100%" height="100%" {paint.attrs(sc["bg"])}/>']
    for it in sc["items"]:
        if it["type"] == "box":
            body += _svg_box(it, paint)
        elif it["type"] == "text":
            body.append(_svg_text(it, paint))
        elif it["type"] == "svg":
            if it.get("raw"):
                body.append(_raw_svg(it))
            else:
                par = f' preserveAspectRatio="{it["par"]}"' if it.get("par") else ""
                vb = f' viewBox="{it["viewBox"]}"' if it.get("viewBox") else ""
                body.append(f'<svg x="{_n(it["x"])}" y="{_n(it["y"])}" width="{_n(it["w"])}" height="{_n(it["h"])}"'
                            f'{vb}{par} overflow="visible">{paint.classify_markup(it["markup"])}</svg>')
        elif it["type"] == "img":
            body.append(f'<image x="{_n(it["x"])}" y="{_n(it["y"])}" width="{_n(it["w"])}" height="{_n(it["h"])}" '
                        f'href="{_q(it["src"])}" preserveAspectRatio="xMidYMid meet"/>')
    markers, defs = {}, []

    def marker(colour):
        if colour not in markers:
            mid = f"m{len(markers)}"
            markers[colour] = mid
            defs.append(f'<marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" {paint.attrs(colour)}/></marker>')
        return markers[colour]

    for e in sc["edges"]:
        pts = " ".join(f"{_n(float(x))},{_n(float(y))}" for x, y in e["pts"])
        if e.get("tape"):
            body.append(f'<polyline points="{pts}" fill="none" stroke="{e["tape"]}" stroke-width="{_n(e["tw"])}"/>')
        ends = (f' marker-end="url(#{marker(e["c"])})"' if e["end"] else "") + \
               (f' marker-start="url(#{marker(e["c"])})"' if e["start"] else "")
        dash = f' stroke-dasharray="{e["d"]}"' if e.get("d") else ""
        body.append(f'<polyline points="{pts}" {paint.attrs(None, e["c"])} stroke-width="{_n(e["w"])}"{dash} '
                    f'stroke-linejoin="round"{ends}/>')
        lab = e.get("label")
        if lab:
            if lab.get("pill"):
                p = lab["pill"]
                body.append(f'<rect x="{_n(p["x"])}" y="{_n(p["y"])}" width="{_n(p["w"])}" height="{_n(p["h"])}" rx="{p["rx"]}" '
                            f'{paint.attrs(p["fill"], p["stroke"], 1, p["opacity"])}/>')
            for ln in lab["lines"]:
                t = dict(x=ln["x"], y=ln["y"], text=ln["t"], family=lab["family"], size=lab["size"],
                         weight=lab["weight"], color=lab["color"])
                body.append(_svg_text(t, paint, anchor=lab["anchor"], halo=lab.get("halo")))
    font = ""
    ff = theme.get("font_file")
    if ff and Path(ff).exists():
        data = base64.b64encode(Path(ff).read_bytes()).decode("ascii")
        font = (f"@font-face{{font-family:'{theme['font']}';src:url(data:font/ttf;base64,{data}) format('truetype');"
                f"font-weight:100 900}}")
    night = theme.get("night") or {}
    dark = "".join(f".f-{r}{{fill:{night[r]}}}.s-{r}{{stroke:{night[r]}}}" for r in sorted(paint.used) if r in night)
    style = f"<style>{font}{f'@media (prefers-color-scheme: dark){{{dark}}}' if dark else ''}</style>"
    w, h = _n(float(sc["w"])), _n(float(sc["h"]))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{_q(title)}"><title>{html.escape(title)}</title>{style}'
            f'<defs>{"".join(defs)}</defs>{"".join(body)}</svg>\n')


# ============================================================================ draw.io
def _rect_contains(a, b, tol=1.5):
    return (a["x"] - tol <= b["x"] and a["y"] - tol <= b["y"] and a["x"] + a["w"] + tol >= b["x"] + b["w"]
            and a["y"] + a["h"] + tol >= b["y"] + b["h"])


def _font_style(fam):
    s = f"fontFamily={fam};"
    if fam == "Hanken Grotesk":
        s += "fontSource=https%3A%2F%2Ffonts.googleapis.com%2Fcss%3Ffamily%3DHanken%2BGrotesk;"
    return s


def _span(t):
    return (f'<span style="font-size:{_n(t["size"])}px;font-weight:{t["weight"]};color:{t["color"]}">'
            f'{html.escape(t["text"])}</span>')


def _box_style(it):
    """Fill, outline and corner style for a box (uniform borders only; others are drawn as strips)."""
    fill = it.get("fill")
    bs = [b for b in (it.get("borders") or []) if b]
    uniform = len(bs) == 4 and len({(b["w"], b["style"], b["c"]) for b in bs}) == 1
    s = f"fillColor={fill['c']};" if fill else "fillColor=none;"
    if fill and fill["a"] < 1:
        s += f"fillOpacity={round(fill['a'] * 100)};"
    if uniform:
        b = bs[0]
        s += f"strokeColor={b['c']};strokeWidth={_n(b['w'])};"
        if b["style"] in ("dashed", "dotted"):
            s += f"dashed=1;dashPattern={'4 3' if b['style'] == 'dashed' else '1 2'};"
    else:
        s += "strokeColor=none;"
    r = it.get("radius", 0)
    if r > 0:
        s += f"rounded=1;absoluteArcSize=1;arcSize={_n(min(r, it['h'] / 2) * 2)};"
    else:
        s += "rounded=0;"
    if it.get("rot"):
        s += f"rotation={_n(it['rot'])};"
    return s, uniform


def _outline_colours(markup):
    f = re.search(r'fill="(#[0-9a-fA-F]{6})"', markup)
    s = re.search(r'stroke="(#[0-9a-fA-F]{6})"', markup)
    w = re.search(r'stroke-width="([\d.]+)"', markup)
    return (f.group(1) if f else "none"), (s.group(1) if s else "none"), (w.group(1) if w else "1.25")


def _svg_data_uri(it):
    if it.get("raw"):
        src = it["markup"]
        if "xmlns=" not in src[:200]:
            src = src.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    else:
        par = f' preserveAspectRatio="{it["par"]}"' if it.get("par") else ""
        src = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{_n(it["w"])}" height="{_n(it["h"])}" '
               f'viewBox="{it.get("viewBox") or f"0 0 {_n(it["w"])} {_n(it["h"])}"}"{par}>{it["markup"]}</svg>')
    return "data:image/svg+xml," + base64.b64encode(src.encode()).decode("ascii")


def to_drawio(sc, theme, title="Diagram"):
    items = sc["items"]
    boxes = [it for it in items if it["type"] == "box"]
    by_sid = {b["sid"]: b for b in boxes}
    texts_of, boxes_of, icons_of, outline_of = {}, {}, {}, {}
    for it in items:
        o = it.get("owner")
        if it["type"] == "text" and o:
            texts_of.setdefault(o, []).append(it)
        elif it["type"] == "box" and o:
            boxes_of.setdefault(o, []).append(it)
        elif it["type"] in ("svg", "img") and o:
            if it.get("outline"):
                outline_of[o] = it
            else:
                icons_of.setdefault(o, []).append(it)

    # A node keeps its text as a single HTML label unless it holds sub-boxes or many lines (ERD cards, svc).
    label_mode = {}
    for b in boxes:
        if b["role"] == "node":
            label_mode[b["sid"]] = not boxes_of.get(b["sid"]) and len(texts_of.get(b["sid"], [])) <= 4

    ids, used = {}, set()

    def cid(sid):
        if sid not in ids:
            base = "c_" + re.sub(r"[^A-Za-z0-9_-]", "_", sid)
            k, n = base, 1
            while k in used:
                n += 1
                k = f"{base}_{n}"
            used.add(k)
            ids[sid] = k
        return ids[sid]

    containers = [b for b in boxes if b["role"] == "region" or (b["role"] == "node" and
                  (not label_mode.get(b["sid"]) or icons_of.get(b["sid"])))]

    def parent_of(it, self_sid=None):
        o = it.get("owner")
        if o and o in by_sid and any(c["sid"] == o for c in containers):
            return o
        best, area = None, float("inf")
        for c in containers:
            if c["sid"] == self_sid or not _rect_contains(c, it):
                continue
            a = c["w"] * c["h"]
            if self_sid and a <= it["w"] * it["h"] + 1:
                continue
            if a < area:
                best, area = c["sid"], a
        return best

    cells = []  # (key, parent_key, xml_fn(px, py))
    for it in items:
        t = it["type"]
        if t == "box":
            sid = it["sid"]
            style, uniform = _box_style(it)
            par = parent_of(it, self_sid=sid)
            value = ""
            if it["role"] == "node" and label_mode.get(sid):
                rows = []
                for tx in sorted(texts_of.get(sid, []), key=lambda q: (round(q["top"]), q["x"])):
                    if rows and abs(rows[-1][0]["top"] - tx["top"]) < 3:
                        rows[-1].append(tx)
                    else:
                        rows.append([tx])
                value = "<br>".join("&nbsp;".join(_span(q) for q in r) for r in rows)
                if rows:
                    lx = min(q["x"] for r in rows for q in r)
                    rx = max(q["x"] + q["w"] for r in rows for q in r)
                    centred = abs((lx + rx) / 2 - (it["x"] + it["w"] / 2)) < 4
                    style += ("align=center;" if centred else f"align=left;spacingLeft={_n(lx - it['x'])};") + "verticalAlign=middle;"
                    style += _font_style(_family(rows[0][0]["family"]))
            if it.get("shape") and it["shape"] in _SHAPES:
                f, s, w = _outline_colours(outline_of.get(sid, {}).get("markup", ""))
                style = re.sub(r"(fillColor|strokeColor|strokeWidth|rounded|absoluteArcSize|arcSize)=[^;]*;", "", style)
                style += _SHAPES[it["shape"]] + f"fillColor={f};strokeColor={s};strokeWidth={w};"
            if any(c["sid"] == sid for c in containers):
                style += "container=1;collapsible=0;recursiveResize=0;"
            style += "html=1;whiteSpace=wrap;"
            cells.append((sid, par, it, f"{style}", value, "vertex"))
            if not uniform:
                for k, (side, b) in enumerate(zip("trbl", it.get("borders") or [None] * 4)):
                    if not b:
                        continue
                    bw = b["w"]
                    x, y, w, h = it["x"], it["y"], it["w"], it["h"]
                    geo = {"t": (x, y, w, bw), "b": (x, y + h - bw, w, bw), "l": (x, y, bw, h), "r": (x + w - bw, y, bw, h)}[side]
                    strip = dict(x=geo[0], y=geo[1], w=geo[2], h=geo[3])
                    st = (f"fillColor={b['c']};strokeColor=none;html=1;" if b["style"] == "solid" else
                          f"line;strokeColor={b['c']};strokeWidth={_n(bw)};dashed=1;html=1;"
                          f"{'direction=south;' if side in 'lr' else ''}")
                    cells.append((f"{sid}~{side}", par, strip, st, "", "vertex"))
        elif t == "text":
            if it.get("owner") and label_mode.get(it["owner"]):
                continue
            par = parent_of(it)
            style = ("text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=top;spacing=0;"
                     f"whiteSpace=nowrap;overflow=visible;{_font_style(_family(it['family']))}")
            geo = dict(x=it["x"], y=it["top"], w=it["w"] + 3, h=it["h"])
            cells.append((f"t{len(cells)}", par, geo, style, _span(it), "vertex"))
        elif t in ("svg", "img"):
            if it.get("outline"):
                continue
            par = parent_of(it)
            uri = _svg_data_uri(it) if t == "svg" else it["src"].replace(";base64", "")
            style = f"shape=image;html=1;imageAspect=0;aspect=fixed;verticalLabelPosition=bottom;image={uri};"
            cells.append((f"i{len(cells)}", par, it, style, "", "vertex"))

    # Emit parents before children, otherwise keeping paint order.
    emitted, out, pending = set(), [], list(cells)
    absolute = {}
    while pending:
        progress, rest = False, []
        for c in pending:
            key, par = c[0], c[1]
            if par is None or par in emitted:
                out.append(c)
                emitted.add(key)
                progress = True
            else:
                rest.append(c)
        if not progress:
            out += [(c[0], None) + c[2:] for c in rest]
            break
        pending = rest
    geo_of = {c[0]: c[2] for c in cells}

    xml = []
    for key, par, geo, style, value, kind in out:
        px, py = (geo_of[par]["x"], geo_of[par]["y"]) if par else (0, 0)
        absolute[key] = geo
        pid = cid(par) if par else "1"
        xml.append(f'<mxCell id="{cid(key)}" value="{_q(value)}" style="{_q(style)}" vertex="1" parent="{pid}">'
                   f'<mxGeometry x="{_n(geo["x"] - px)}" y="{_n(geo["y"] - py)}" width="{_n(geo["w"])}" '
                   f'height="{_n(geo["h"])}" as="geometry"/></mxCell>')

    pmap = {c[0]: c[1] for c in out}

    def chain(k):
        res, q = [], pmap.get(k)
        while q:
            res.append(q)
            q = pmap.get(q)
        return res

    for i, e in enumerate(sc["edges"]):
        pts = [(float(x), float(y)) for x, y in e["pts"]]
        src, dst = by_sid.get(e["fsid"]), by_sid.get(e["tsid"])
        # draw.io keeps an edge in the nearest container that holds both ends, in that container's frame.
        common = None
        if src and dst:
            ta = set(chain(e["tsid"]) + [e["tsid"]])
            common = next((a for a in chain(e["fsid"]) if a in ta and a not in (e["fsid"], e["tsid"])), None)
        epar = cid(common) if common else "1"
        ox, oy = (geo_of[common]["x"], geo_of[common]["y"]) if common else (0.0, 0.0)

        def port(b, p, kind):
            if not b:
                return ""
            fx = min(1, max(0, (p[0] - b["x"]) / b["w"])) if b["w"] else 0.5
            fy = min(1, max(0, (p[1] - b["y"]) / b["h"])) if b["h"] else 0.5
            return f"{kind}X={_n(round(fx, 4))};{kind}Y={_n(round(fy, 4))};{kind}Dx=0;{kind}Dy=0;{kind}Perimeter=0;"

        ports = port(src, pts[0], "exit") + port(dst, pts[-1], "entry")
        ends = (f"endArrow={'block' if e['end'] else 'none'};endFill=1;endSize=6;"
                f"startArrow={'block' if e['start'] else 'none'};startFill=1;startSize=6;")
        conn = (f' source="{cid(e["fsid"])}"' if src else "") + (f' target="{cid(e["tsid"])}"' if dst else "")
        way = "".join(f'<mxPoint x="{_n(x - ox)}" y="{_n(y - oy)}"/>' for x, y in pts[1:-1])
        way = f'<Array as="points">{way}</Array>' if way else ""
        free = ("" if src else f'<mxPoint x="{_n(pts[0][0] - ox)}" y="{_n(pts[0][1] - oy)}" as="sourcePoint"/>') + \
               ("" if dst else f'<mxPoint x="{_n(pts[-1][0] - ox)}" y="{_n(pts[-1][1] - oy)}" as="targetPoint"/>')
        if e.get("tape"):
            xml.append(f'<mxCell id="e{i}_tape" value="" style="edgeStyle=none;html=1;rounded=0;endArrow=none;startArrow=none;'
                       f'strokeColor={e["tape"]};strokeWidth={_n(e["tw"])};{ports}" edge="1" parent="{epar}"{conn}>'
                       f'<mxGeometry relative="1" as="geometry">{way}{free}</mxGeometry></mxCell>')
        style = (f"edgeStyle=none;html=1;rounded=0;{ends}strokeColor={e['c']};strokeWidth={_n(e['w'])};{ports}"
                 + (f"dashed=1;dashPattern={e['d']};" if e.get("d") else ""))
        value, lgeo = "", ""
        lab = e.get("label")
        if lab:
            value = "<br>".join(html.escape(ln["t"]) for ln in lab["lines"])
            bg = (lab.get("pill") or {}).get("fill") or lab.get("halo") or "none"
            style += (f"fontSize={_n(lab['size'])};fontColor={lab['color']};labelBackgroundColor={bg};"
                      f"{'fontStyle=1;' if _bold(lab['weight']) else ''}{_font_style(_family(lab['family']))}")
            if lab.get("pill"):
                style += f"labelBorderColor={lab['pill']['stroke']};"
            bx = lab["box"]
            cx, cy = bx["x"] + bx["w"] / 2, bx["y"] + bx["h"] / 2
            # Foot of the label centre on the polyline, as a fraction of its length.
            total, best = 0.0, None
            seglens = []
            for (ax, ay), (bx2, by2) in zip(pts, pts[1:]):
                seglens.append(((bx2 - ax) ** 2 + (by2 - ay) ** 2) ** 0.5)
            run = 0.0
            for (ax, ay), (bx2, by2), L in zip(pts, pts[1:], seglens):
                if L == 0:
                    continue
                t = max(0.0, min(1.0, ((cx - ax) * (bx2 - ax) + (cy - ay) * (by2 - ay)) / (L * L)))
                fx, fy = ax + (bx2 - ax) * t, ay + (by2 - ay) * t
                d = (fx - cx) ** 2 + (fy - cy) ** 2
                if best is None or d < best[0]:
                    best = (d, run + t * L, fx, fy)
                run += L
            total = run or 1.0
            if best:
                _, along, fx, fy = best
                lgeo = (f' x="{_n(round(2 * along / total - 1, 4))}" y="0"',
                        f'<mxPoint x="{_n(cx - fx)}" y="{_n(cy - fy)}" as="offset"/>')
        attrs, offset = lgeo if lgeo else ("", "")
        xml.append(f'<mxCell id="e{i}" value="{_q(value)}" style="{_q(style)}" edge="1" parent="{epar}"{conn}>'
                   f'<mxGeometry{attrs} relative="1" as="geometry">{way}{free}{offset}</mxGeometry></mxCell>')

    w, h = round(sc["w"]), round(sc["h"])
    return (f'<mxfile host="diagram-studio" type="device"><diagram id="{uuid.uuid4().hex[:20]}" name="{_q(title)}">'
            f'<mxGraphModel dx="{w}" dy="{h}" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" '
            f'fold="1" page="0" pageScale="1" pageWidth="{w}" pageHeight="{h}" background="{sc["bg"]}" math="0" shadow="0">'
            f'<root><mxCell id="0"/><mxCell id="1" parent="0"/>{"".join(xml)}</root></mxGraphModel></diagram></mxfile>\n')
