"""diagram-studio — publication-quality technical diagrams from Python.

Layout is done by CSS (grid / flex) so boxes never overlap. Connectors are routed
in the browser from real element positions, so they always attach correctly.
Every render is linted for the defects that make diagrams look amateur, and one
spec exports PNG, theme-aware SVG, editable draw.io and vector PDF.

Quick start (edge-first: both ends of a cross-zone arrow share a board row):
    import sys; sys.path.insert(0, "<skill>/scripts")
    from diagram import *
    body = board(at(1, 1, comp("u", "", "Customer", "browser", cls="actor")),
                 at(1, 2, comp("api", "", "API", "orders", cls="key")),
                 cols=[180, 180], gutters={1: 110},
                 regions=[region("pub", "Internet", cols=1, tone="outside"), region("app", "Our cloud", cols=2)])
    render("demo", "Customers only reach the API", "", body,
           [edge("u", "api", fs="right", ts="left", l="places orders")], target="docx-portrait")

set_theme("classic") restores the earlier indigo look. See references/api.md for every option.
"""
from base64 import b64encode
import json
import os
import re
import glob
import subprocess
from pathlib import Path

from node_shapes import node_shape, shape_css, shape_icon, shape_outline

SKILL = Path(__file__).resolve().parent.parent
ASSETS = SKILL / "assets"
_ICONS = None
_TAGS = None
_EXTRA_CSS = []

# ============================================================================ themes
# "plan" (default): an architect's floor plan. Flat concrete planes for zones, square ink boxes, no glyphs,
# monochrome with ONE meaning accent (safety yellow) and a hazard red reserved for failure paths.
# "classic": the original indigo/slate card look. "neutral" is kept as an alias of classic.
_PLAN = dict(
    style="plan", icons=False, labels="halo",
    font="Hanken Grotesk", font_file=str(ASSETS / "fonts" / "HankenGrotesk.ttf"), mono="JetBrains Mono",
    bg="#FFFFFF", ink="#111110", muted="#55554F", plane="#E4E4E0", plane2="#CFCFCA", soft="#D8D8D4",
    accent="#FFE600", on_accent="#121211", hazard="#C4260F",
    night=dict(bg="#1A1A19", ink="#F1F1EC", muted="#B4B4AC", plane="#272725", plane2="#353532",
               soft="#3A3A37", hazard="#FF7357"),
)
# Keys the classic stylesheet, legends, Mermaid and node shapes read, mapped onto plan colours.
_PLAN.update(primary=_PLAN["ink"], ink2=_PLAN["ink"], body=_PLAN["ink"], rule=_PLAN["soft"],
             tint=_PLAN["plane"], tint2=_PLAN["plane2"], warn=_PLAN["hazard"], warn_bg=_PLAN["plane"],
             cloud=_PLAN["ink"], cloud_bg=_PLAN["bg"], cloud_border=_PLAN["ink"], ink_accent=_PLAN["accent"],
             light_bar=_PLAN["plane2"], mid_bar=_PLAN["muted"], zone_private_border=_PLAN["plane"])
_CLASSIC = dict(
    style="classic", icons=True, labels="box",
    font="Inter", font_file="", mono="ui-monospace",
    bg="#FFFFFF", primary="#4F46E5", ink="#111827", ink2="#1F2937", body="#1F2937", muted="#6B7280", rule="#E5E7EB",
    tint="#EEF2FF", tint2="#E0E7FF", warn="#B45309", warn_bg="#FFFBEB",
    cloud="#0E7490", cloud_bg="#ECFEFF", cloud_border="#67E8F9", ink_accent="#A5B4FC",
    light_bar="#C7D2FE", mid_bar="#818CF8", zone_private_border="#A5B4FC",
    plane="#EEF2FF", plane2="#E0E7FF", soft="#E5E7EB", accent="#4F46E5", on_accent="#FFFFFF", hazard="#B45309",
    night=None)
THEMES = {"plan": _PLAN, "classic": _CLASSIC, "neutral": _CLASSIC}
THEME = dict(THEMES["plan"])


def set_theme(name_or_dict="plan", **overrides):
    """Select a theme ('plan' default, 'classic') and optionally override colours, e.g.
    set_theme('plan', accent='#E4002B') for a brand accent. A dict may name its base: {'base': 'classic', ...}."""
    global THEME
    if isinstance(name_or_dict, str):
        base = THEMES[name_or_dict]
    else:
        base = {**THEMES[name_or_dict.get("base", "plan")], **{k: v for k, v in name_or_dict.items() if k != "base"}}
    THEME = {**base, **overrides}
    return THEME


# Output targets: (content width in inches, minimum acceptable printed text in pt)
TARGETS = {
    "docx-portrait": (7.0, 5.5), "docx-landscape": (9.5, 5.5), "a4-portrait": (6.7, 5.5),
    "pptx-full": (12.3, 11.0), "pptx-half": (6.0, 11.0), "screen": (None, None),
}

# ============================================================================ icons
BRAND_ICONS = {
    "logo-aws": "Amazon Web Services",
    "logo-azure": "Microsoft Azure",
    "logo-google-cloud": "Google Cloud",
    "aws-ecs": "Amazon Elastic Container Service",
    "aws-rds": "Amazon Relational Database Service",
    "aws-elb": "Elastic Load Balancing",
    "aws-sqs": "Amazon Simple Queue Service",
}


def _load_icons():
    global _ICONS, _TAGS
    if _ICONS is None:
        _ICONS = json.loads((ASSETS / "icons/icon-nodes.json").read_text())
        _TAGS = json.loads((ASSETS / "icons/tags.json").read_text())


def icon(name, size=18, color="currentColor", stroke=2):
    """Render a Lucide name, a bundled cloud mark, or a local SVG/PNG Path.
    Themes with icons=False (plan) drop Lucide glyphs; logos and local assets still render."""
    if not name:
        return ""
    if not THEME.get("icons", True) and not isinstance(name, Path) and name not in BRAND_ICONS:
        return ""
    if name in BRAND_ICONS:
        name = ASSETS / "icons" / "cloud" / f"{name}.svg"
    if isinstance(name, Path):
        media_type = {"svg": "svg+xml", "png": "png"}.get(name.suffix.lower().lstrip("."))
        if media_type is None:
            raise ValueError("Diagram icons must be SVG or PNG files")
        data = b64encode(name.read_bytes()).decode("ascii")
        return (f'<img class="asset-icon" alt="" width="{size}" height="{size}" '
                f'style="object-fit:contain" src="data:image/{media_type};base64,{data}">')
    _load_icons()
    nodes = _ICONS.get(name)
    if nodes is None:
        print(f"[diagram] unknown icon '{name}' — try find_icons('{name.split('-')[0]}')")
        nodes = _ICONS["square"]
    inner = "".join("<%s %s/>" % (t, " ".join(f'{k}="{v}"' for k, v in a.items())) for t, a in nodes)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{inner}</svg>')


def find_icons(query, limit=20):
    """Search icon names and tags, e.g. find_icons('database') -> ['database', 'database-backup', ...]."""
    _load_icons()
    q = query.lower()
    hits = [name for name, label in BRAND_ICONS.items() if q in name or q in label.lower()]
    hits += [n for n in _ICONS if q in n] + [n for n, tags in _TAGS.items() if any(q in t for t in tags) and q not in n]
    return list(dict.fromkeys(hits))[:limit]


# ============================================================================ primitives
def comp(cid, ic, name, sub="", cls="", tags=None, style="", *, shape=None):
    """A component or semantic node. Use shape='card' to keep a rectangular card."""
    cls = cls.replace("blue", "primary").replace("aws", "cloud")
    silhouette = node_shape(shape, name, ic, classes=cls)
    ic = shape_icon(silhouette, ic)
    shape_attr, outline = shape_outline(silhouette)
    t = "".join(f'<span class="tag">{x}</span>' for x in (tags or []))
    glyph = icon(ic) if ic else ""
    return (f'<div class="comp {cls}" id="{cid}" style="{style}"{shape_attr}>{outline}'
            f'{f"<div class=ic>{glyph}</div>" if glyph else ""}'
            f'<div class="txt"><div class="nm">{name}</div>{f"<div class=sub>{sub}</div>" if sub else ""}'
            f'{f"<div class=tags>{t}</div>" if t else ""}</div></div>')


ZONE_ALIASES = {"z-net": "z-public", "z-int": "z-private", "z-aws": "z-cloud"}


def zone(zid, label, inner, cls="z-private", style="", inner_style="", ic=None):
    """A trust boundary (dashed). cls: z-public | z-dmz | z-private | z-cloud | z-plain."""
    cls = ZONE_ALIASES.get(cls, cls)
    lab = (icon(ic, 15) + " " if ic else "") + label
    return (f'<div class="zone {cls}" id="{zid}" style="{style}"><div class="zl">{lab}</div>'
            f'<div class="zi" style="{inner_style}">{inner}</div></div>')


def group(gid, label, inner, style="", inner_style=""):
    """A solid-bordered logical grouping (tier, subsystem)."""
    return (f'<div class="grp" id="{gid}" style="{style}"><div class="gl">{label}</div>'
            f'<div class="gi" style="{inner_style}">{inner}</div></div>')


def row(*items, gap=14, style=""):
    return f'<div class="row" style="gap:{gap}px;{style}">{"".join(items)}</div>'


def col(*items, gap=14, style=""):
    return f'<div class="col" style="gap:{gap}px;{style}">{"".join(items)}</div>'


def note(text, style=""):
    return f'<div class="note" style="{style}">{text}</div>'


def badge(text, kind="primary"):
    """Inline pill. kind: primary | cloud | neutral | warn."""
    return f'<span class="badge b-{kind}">{text}</span>'


def cell(r, c, html, span=1, rspan=1, align="center", valign="center"):
    """Place html at an explicit grid row/column (use inside grid())."""
    return (f'<div style="grid-row:{r} / span {rspan};grid-column:{c} / span {span};display:flex;'
            f'justify-content:{align};align-items:{valign}">{html}</div>')


def grid(*cells, cols=3, row_gap=40, col_gap=40, template=None, style=""):
    """CSS grid container. template overrides cols, e.g. '1fr 1.4fr 1fr'."""
    tpl = template or f"repeat({cols}, minmax(0, 1fr))"
    return (f'<div style="display:grid;grid-template-columns:{tpl};row-gap:{row_gap}px;'
            f'column-gap:{col_gap}px;{style}">{"".join(cells)}</div>')


# ============================================================================ board (edge-first layout)
# Padding per region kind: (top, right, bottom, left). The label sits inside the padding.
REGION_PAD = {"zone": (46, 16, 16, 16), "band": (46, 16, 16, 16), "group": (36, 14, 14, 14), "frame": (14, 14, 34, 14)}


def _span(v):
    return (v, v) if isinstance(v, int) else (int(v[0]), int(v[1]))


def region(rid, label="", cols=1, rows=None, kind="zone", tone="", tag="", sub="", pad=None):
    """A background area that wraps a rectangle of board cells.

    kind: zone (flat plane, label top-left, tag top-right) | band (a zone used as a horizontal strip) |
          group (deeper plane, a logical tier) | frame (dashed outline, label at the bottom: an enforcement
          boundary such as a supervisor, a VPC or a policy perimeter).
    tone: '' default | deep (darker plane) | outside (white, dashed outline: the world outside your control) |
          white (white with an ink outline: an external provider).
    cols, rows: an int or (first, last), 1-based and inclusive. rows=None spans every row.
    pad: (top, right, bottom, left) to override the kind's padding.
    Regions must nest or stay apart; a partial overlap raises ValueError.
    """
    return dict(id=rid, label=label, cols=_span(cols), rows=_span(rows) if rows else None, kind=kind,
                tone=tone, tag=tag, sub=sub, pad=tuple(pad) if pad else None)


def at(r, c, html, span=1, rspan=1, align="stretch", valign="center"):
    """Place html in board cell (row r, column c), 1-based. align: stretch (fill the column width) |
    start | center | end. valign: center (default, keeps same-row arrows straight) | start | end | stretch."""
    return dict(r=r, c=c, html=html, span=span, rspan=rspan, align=align, valign=valign)


def board(*items, cols, regions=(), col_gap=24, row_gap=26, gutters=None, row_gutters=None, row_min=None,
          style=""):
    """Edge-first layout. Every zone shares one grid, so an arrow between two boxes in the same row is
    straight and its label lands in the gutter between zones.

    items: at(...) placements. cols: one width per logical column (int px, or CSS such as '1fr', 'auto').
    gutters: {k: px} sets the gap after logical column k; give ~90-130 where labelled arrows cross between
    zones. row_gutters: {k: px} the same for the gap after row k. row_min: minimum row height in px.
    Region padding and labels are added to the gaps for you, and nested regions stack their padding.
    Sibling regions that start (or end) on the same line are padded alike, so their edges align.
    """
    gutters, row_gutters = gutters or {}, row_gutters or {}
    ncols = len(cols)
    nrows = max([it["r"] + it["rspan"] - 1 for it in items]
                + [rg["rows"][1] for rg in regions if rg["rows"]] + [1])
    regs = []
    for i, rg in enumerate(regions):
        r = dict(rg, order=i, rows=rg["rows"] or (1, nrows))
        top, right, bottom, left = r["pad"] or REGION_PAD.get(r["kind"], REGION_PAD["zone"])
        if r["sub"] and not r["pad"] and r["kind"] != "frame":
            top += 18
        r["p"] = dict(t=top, r=right, b=bottom, l=left)
        (c1, c2), (r1, r2) = r["cols"], r["rows"]
        if not (1 <= c1 <= c2 <= ncols and 1 <= r1 <= r2 <= nrows):
            raise ValueError(f"region {r['id']!r} spans cols {r['cols']} rows {r['rows']} outside the "
                             f"{nrows}x{ncols} board")
        regs.append(r)
    for it in items:
        if not (1 <= it["c"] and it["c"] + it["span"] - 1 <= ncols):
            raise ValueError(f"at({it['r']}, {it['c']}) is outside the board's {ncols} columns")

    area = lambda r: (r["cols"][1] - r["cols"][0] + 1) * (r["rows"][1] - r["rows"][0] + 1)

    def contains(a, b):
        inside = (a["cols"][0] <= b["cols"][0] and a["cols"][1] >= b["cols"][1]
                  and a["rows"][0] <= b["rows"][0] and a["rows"][1] >= b["rows"][1])
        return inside and ((a["cols"], a["rows"]) != (b["cols"], b["rows"]) or a["order"] < b["order"])

    def overlap(a, b):
        return not (a["cols"][1] < b["cols"][0] or b["cols"][1] < a["cols"][0]
                    or a["rows"][1] < b["rows"][0] or b["rows"][1] < a["rows"][0])

    for i, a in enumerate(regs):
        for b in regs[i + 1:]:
            if overlap(a, b) and not contains(a, b) and not contains(b, a):
                raise ValueError(f"regions {a['id']!r} and {b['id']!r} overlap without one containing the other")
    for r in regs:
        parents = [p for p in regs if p is not r and contains(p, r)]
        r["parent"] = min(parents, key=lambda p: (area(p), -p["order"]))["id"] if parents else None
    byid = {r["id"]: r for r in regs}
    for r in regs:
        d, p = 0, r["parent"]
        while p:
            d, p = d + 1, byid[p]["parent"]
        r["depth"] = d

    # Insets: a region's padding plus the inset of any child sharing that edge line. Deepest first, then
    # siblings sharing a line are equalised so their outer edges align (host zone top = sandbox zone top).
    ins = {}
    sides = (("t", "rows", 0), ("b", "rows", 1), ("l", "cols", 0), ("r", "cols", 1))
    for d in range(max([r["depth"] for r in regs], default=0), -1, -1):
        level = [r for r in regs if r["depth"] == d]
        for r in level:
            kids = [k for k in regs if k["parent"] == r["id"]]
            ins[r["id"]] = {s: r["p"][s] + max([ins[k["id"]][s] for k in kids if k[axis][i] == r[axis][i]], default=0)
                            for s, axis, i in sides}
        for s, axis, i in sides:
            groups = {}
            for r in level:
                groups.setdefault((r["parent"], r[axis][i]), []).append(r)
            for sibs in groups.values():
                m = max(ins[r["id"]][s] for r in sibs)
                for r in sibs:
                    ins[r["id"]][s] = m

    def spacer(axis, k, n, gaps, default_gap):
        end = max([ins[r["id"]]["r" if axis == "cols" else "b"] for r in regs if r[axis][1] == k], default=0)
        start = max([ins[r["id"]]["l" if axis == "cols" else "t"] for r in regs if r[axis][0] == k + 1], default=0)
        gap = 0 if k in (0, n) else gaps.get(k, default_gap)
        return end + gap + start

    width = lambda w: f"{w}px" if isinstance(w, (int, float)) else str(w)
    col_t, row_t = [], []
    for k in range(ncols + 1):
        col_t.append(f"{spacer('cols', k, ncols, gutters, col_gap)}px")
        if k < ncols:
            col_t.append(width(cols[k]))
    for k in range(nrows + 1):
        row_t.append(f"{spacer('rows', k, nrows, row_gutters, row_gap)}px")
        if k < nrows:
            row_t.append(f"minmax({row_min}px, auto)" if row_min else "auto")

    out = []
    for r in sorted(regs, key=lambda r: (r["depth"], r["order"])):
        (c1, c2), (r1, r2), p, n = r["cols"], r["rows"], r["p"], ins[r["id"]]
        tone = f" tone-{r['tone']}" if r["tone"] else ""
        sub = f"<small>{r['sub']}</small>" if r["sub"] else ""
        lab = f'<div class="rl" style="left:{p["l"]}px">{r["label"]}{sub}</div>' if r["label"] else ""
        tag = f'<div class="rt" style="right:{p["r"]}px">{r["tag"]}</div>' if r["tag"] else ""
        out.append(f'<div class="rg rg-{r["kind"]}{tone}" id="{r["id"]}" data-depth="{r["depth"]}" '
                   f'style="grid-column:{2 * c1} / span {2 * (c2 - c1) + 1};grid-row:{2 * r1} / span {2 * (r2 - r1) + 1};'
                   f'margin:-{n["t"]}px -{n["r"]}px -{n["b"]}px -{n["l"]}px">{lab}{tag}</div>')
    flex = {"start": "flex-start", "center": "center", "end": "flex-end", "stretch": "stretch"}
    for it in items:
        out.append(f'<div class="cellw a-{it["align"]}" style="grid-column:{2 * it["c"]} / span {2 * it["span"] - 1};'
                   f'grid-row:{2 * it["r"]} / span {2 * it["rspan"] - 1};justify-content:{flex.get(it["align"], "center")};'
                   f'align-items:{flex.get(it["valign"], "center")}">{it["html"]}</div>')
    return (f'<div class="board" style="grid-template-columns:{" ".join(col_t)};'
            f'grid-template-rows:{" ".join(row_t)};{style}">{"".join(out)}</div>')


def edge(f, to, fs="bottom", ts="top", t="sync", l=None, **kw):
    """Connector spec. See references/api.md for ff/tf, mx/my, pts, lt/lx/ly, both, noarrow, straight."""
    e = dict(f=f, to=to, fs=fs, ts=ts, t=t, **kw)
    if l:
        e["l"] = l
    return e


def add_css(css):
    """Register extra CSS for this process (custom classes for bespoke diagrams)."""
    _EXTRA_CSS.append(css)


# ============================================================================ patterns
def chip(title, sub=""):
    """Small module tile, used inside svc()."""
    return f'<div class="chip">{title}{f"<small>{sub}</small>" if sub else ""}</div>'


def svc(sid, ic, name, chips, cols=1, cls="", style=""):
    """Service container with module chips (component views). cls: '' | key | primary."""
    cls = cls.replace("blue", "primary")
    return (f'<div class="svc {cls}" id="{sid}" style="{style}"><div class="hdr"><span class="ic">{icon(ic, 18)}</span>{name}</div>'
            f'<div class="bd" style="grid-template-columns:repeat({cols},1fr)">{"".join(chips)}</div></div>')


def node(nid, ic, name, specs=(), runs="", cls="", style=""):
    """Infrastructure node card (VM, server, pod) with spec pills, e.g. specs=['8 vCPU','16 GB']."""
    sp = "".join(f"<span>{s}</span>" for s in specs)
    return (f'<div class="node {cls}" id="{nid}" style="{style}"><div class="h"><span class="ic">{icon(ic, 17)}</span>{name}</div>'
            f'{f"<div class=spec>{sp}</div>" if sp else ""}{f"<div class=runs>{runs}</div>" if runs else ""}</div>')


def subnet(sid, title, inner, sub="", style=""):
    """Network segment container for node() cards."""
    return (f'<div class="subnet" id="{sid}" style="{style}"><div class="t">{title} <small>{sub}</small></div>'
            f'<div class="col" style="gap:12px">{inner}</div></div>')


def entity(eid, name, desc, fields):
    """ERD entity card. fields: (name, type[, key[, highlight]]); key 'PK' | 'FK' | short note."""
    rows = []
    for fld in fields:
        n, t = fld[0], fld[1]
        k = fld[2] if len(fld) > 2 else ""
        hl = ' class="hl"' if len(fld) > 3 and fld[3] else ""
        kb = {"PK": '<span class="pk">PK</span>', "FK": '<span class="fk">FK</span>'}.get(k, f'<span class="nt">{k}</span>' if k else "")
        rows.append(f'<tr{hl}><td>{n}</td><td class="ty">{t}</td><td class="k">{kb}</td></tr>')
    return (f'<div class="ent" id="{eid}"><div class="eh">{name}{f"<small>{desc}</small>" if desc else ""}</div>'
            f'<table>{"".join(rows)}</table></div>')


def ladder(layers, final=None):
    """Numbered layer ladder (defence layers, pipeline stages).
    layers: [(id, name, desc, badge_text, badge_kind, outcome_text, outcome_kind, emphasis)]
    outcome_kind: 'warn' (fail path) | 'muted'. Returns (html, edges)."""
    rows, edges = [], []
    for i, (lid, name, desc, bt, bk, ot, ok, emph) in enumerate(layers, 1):
        rows.append(f'<div class="lyr"><div class="num">{i}</div>'
                    f'{comp(lid, "", name + " " + badge(bt, bk), desc, cls="key" if emph else "")}'
                    f'{comp(lid + "_o", "circle-x" if ok == "warn" else "circle-check", ot, "", cls=ok)}</div>')
        edges.append(edge(lid, lid + "_o", fs="right", ts="left", t="data"))
        if i > 1:
            edges.append(edge(layers[i - 2][0], lid))
    if final:
        fid, fname, fdesc = final
        rows.append(f'<div class="lyr"><div></div>{comp(fid, "circle-check", fname, fdesc, cls="primary")}<div></div></div>')
        edges.append(edge(layers[-1][0], fid))
    return col(*rows, gap=22), edges


def bands(items, cols=4):
    """Layered control bands (security architecture). items: [(id, icon, title, sub, [(name, desc), ...])]."""
    out = []
    for bid, ic, title, sub, controls in items:
        cells = "".join(comp(f"{bid}_{i}", "", n, d) for i, (n, d) in enumerate(controls))
        out.append(f'<div class="band" id="{bid}"><div class="lab"><div class="t"><span class="ic">{icon(ic, 18)}</span>{title}</div>'
                   f'<div class="s">{sub}</div></div><div class="ctl" style="grid-template-columns:repeat({cols},1fr)">{cells}</div></div>')
    return col(*out, gap=12)


def timeline(weeks, rows, milestones=(), label_width=210, unit="W"):
    """Gantt-style roadmap. rows: [(label, sublabel, [(start, end, text, kind)])] with kind
    phase | sprint | track | lane | muted | '---' (section divider: label only).
    milestones: [(week, short_label)]. Returns html."""
    cells = ['<div class="lab"></div>'] + [f'<div class="wk">{unit}{w}</div>' for w in range(1, weeks + 1)]
    r = 2
    for label, sub, bars in rows:
        if label == "---":
            cells.append(f'<div class="sec" style="grid-row:{r}">{sub}</div>')
            r += 1
            continue
        cells.append(f'<div class="lab" style="grid-row:{r}">{label}{f"<small>{sub}</small>" if sub else ""}</div>')
        for s, e, txt, kind in bars:
            cells.append(f'<div class="bar k-{kind}" style="grid-row:{r};grid-column:{s + 1} / span {e - s + 1}">{txt}</div>')
        r += 1
    if milestones:
        cells.append(f'<div class="lab" style="grid-row:{r}">Milestones</div>')
        for w, txt in milestones:
            cells.append(f'<div class="ms" style="grid-row:{r};grid-column:{w + 1}"><div class="d"></div><div class="t">{txt}</div></div>')
    return (f'<div class="tl" style="grid-template-columns:{label_width}px repeat({weeks}, 1fr)">{"".join(cells)}</div>')


# ============================================================================ CSS
def _css_classic():
    T = THEME
    ff = f"@font-face {{ font-family:'{T['font']}'; src:url('file://{T['font_file']}'); font-weight:100 900; }}" if T.get("font_file") else ""
    return ff + f"""
* {{ box-sizing:border-box; margin:0; padding:0; }}
body {{ background:#fff; font-family:'{T['font']}', 'Segoe UI', Arial, sans-serif; color:{T['body']}; }}
#canvas {{ position:relative; padding:30px 34px 26px; background:#fff; }}
.hd {{ margin-bottom:20px; }} .hd .rule {{ width:56px; height:4px; background:{T['primary']}; border-radius:2px; margin-bottom:10px; }}
.hd h1 {{ font-size:24px; font-weight:700; color:{T['ink']}; letter-spacing:-0.2px; }}
.hd p {{ font-size:14px; color:{T['muted']}; margin-top:4px; font-weight:500; }}
.row {{ display:flex; align-items:stretch; }} .col {{ display:flex; flex-direction:column; }}
.zone {{ border:1.6px dashed; border-radius:16px; padding:12px 14px 14px; position:relative; }}
.zone .zl {{ font-size:13px; font-weight:700; margin-bottom:10px; display:flex; align-items:center; gap:6px; }}
.zone .zi {{ display:flex; flex-direction:column; gap:14px; }}
.z-public {{ background:#fff; border-color:#AEB6C2; }} .z-public .zl {{ color:{T['muted']}; }}
.z-dmz {{ background:#F4F5F7; border-color:#7A8394; }} .z-dmz .zl {{ color:#4B5563; }}
.z-private {{ background:{T['tint']}; border-color:{T['zone_private_border']}; }} .z-private .zl {{ color:{T['primary']}; }}
.z-cloud {{ background:{T['cloud_bg']}; border-color:{T['cloud']}; }} .z-cloud .zl {{ color:{T['cloud']}; }}
.z-plain {{ background:#FAFBFD; border-color:{T['rule']}; border-style:solid; }} .z-plain .zl {{ color:{T['ink']}; }}
.grp {{ border:1.3px solid {T['rule']}; border-radius:12px; background:rgba(255,255,255,.72); padding:10px 12px 12px; }}
.grp .gl {{ font-size:13px; font-weight:700; color:{T['ink']}; margin-bottom:9px; }}
.grp .gi {{ display:flex; gap:10px; flex-wrap:wrap; }}
.comp {{ background:#fff; border:1.5px solid #C5CFE0; border-radius:9px; padding:9px 11px; display:flex; gap:9px;
        align-items:flex-start; min-width:0; position:relative; }}
.comp .ic {{ color:{T['primary']}; flex:none; margin-top:1px; display:flex; }}
.comp .nm {{ font-size:14px; font-weight:600; color:{T['ink']}; line-height:1.25; }}
.comp .sub {{ font-size:12.5px; color:{T['muted']}; line-height:1.35; margin-top:2px; font-weight:500; }}
.comp .tags {{ display:flex; flex-wrap:wrap; gap:4px; margin-top:6px; }}
.tag {{ font-size:11.5px; font-weight:600; color:{T['primary']}; background:{T['tint']}; border-radius:999px; padding:2px 8px; }}
.comp.key {{ background:{T['ink']}; border-color:{T['ink']}; }} .comp.key .nm {{ color:#fff; }}
.comp.key .sub {{ color:#C9CEDD; }} .comp.key .ic {{ color:{T['ink_accent']}; }} .comp.key .tag {{ background:#232642; color:#A9C8FF; }}
.comp.primary {{ background:{T['primary']}; border-color:{T['primary']}; }} .comp.primary .nm, .comp.primary .sub, .comp.primary .ic {{ color:#fff; }}
.comp.cloud {{ border-color:{T['cloud_border']}; }} .comp.cloud .ic {{ color:{T['cloud']}; }}
.comp.ghost {{ border-style:dashed; }}
.comp.actor {{ border-radius:22px; padding:9px 14px 9px 12px; }}
.comp.dec {{ border-color:{T['warn']}; background:{T['warn_bg']}; border-width:1.8px; }} .comp.dec .ic {{ color:{T['warn']}; }}
.comp.warn {{ background:{T['warn_bg']}; border-color:{T['warn']}; }} .comp.warn .ic {{ color:{T['warn']}; }}
.comp.muted, .comp.term {{ background:#F4F5F7; border-color:#AEB6C2; }} .comp.muted .ic, .comp.term .ic {{ color:{T['muted']}; }}
.comp.term .nm {{ color:#4B5563; }}
.lyr .comp .nm {{ display:flex; align-items:center; justify-content:space-between; gap:10px; }}
.badge {{ font-size:11.5px; font-weight:700; border-radius:999px; padding:3px 10px; white-space:nowrap; flex:none; }}
.b-primary {{ background:{T['tint']}; color:{T['primary']}; border:1.3px solid #9DB8F2; }}
.b-cloud {{ background:{T['cloud_bg']}; color:{T['cloud']}; border:1.3px solid {T['cloud_border']}; }}
.b-neutral {{ background:#F4F5F7; color:#4B5563; border:1.3px solid #AEB6C2; }}
.b-warn {{ background:{T['warn_bg']}; color:{T['warn']}; border:1.3px solid {T['warn']}; }}
.note {{ font-size:12.5px; color:{T['body']}; background:{T['warn_bg']}; border-left:3px solid {T['warn']};
        padding:8px 11px; border-radius:0 6px 6px 0; line-height:1.4; font-weight:500; }}
.legend {{ display:flex; flex-wrap:wrap; gap:8px 22px; margin-top:18px; padding-top:12px; border-top:1px solid {T['rule']};
          font-size:12.5px; color:{T['body']}; font-weight:500; align-items:center; }}
.legend .li {{ display:flex; align-items:center; gap:8px; }} .legend .sw {{ width:30px; height:12px; border-radius:3px; border:1.6px dashed; }}
svg#wires {{ position:absolute; left:0; top:0; pointer-events:none; overflow:visible; }}
.elabel {{ font-family:'{T['font']}', sans-serif; font-size:12px; font-weight:600; }}
.chip {{ background:#fff; border:1.3px solid #C5CFE0; border-radius:7px; padding:7px 9px; font-size:13px; font-weight:600;
        color:{T['ink']}; line-height:1.25; }} .chip small {{ display:block; font-size:12px; font-weight:500; color:{T['muted']}; margin-top:2px; }}
.svc {{ border:1.6px solid {T['primary']}; border-radius:12px; background:#fff; padding:10px 12px 12px; }}
.svc .hdr {{ display:flex; align-items:center; gap:8px; font-size:15px; font-weight:700; color:{T['ink']}; margin-bottom:9px; }}
.svc .hdr .ic {{ color:{T['primary']}; display:flex; }} .svc .bd {{ display:grid; gap:8px; }}
.svc.key {{ background:{T['ink']}; border-color:{T['ink']}; }} .svc.key .hdr {{ color:#fff; }} .svc.key .hdr .ic {{ color:{T['ink_accent']}; }}
.svc.key .chip {{ background:{T['ink2']}; border-color:#2C2F52; color:#fff; }} .svc.key .chip small {{ color:#AEB4C8; }}
.svc.primary {{ background:{T['primary']}; }} .svc.primary .hdr, .svc.primary .hdr .ic {{ color:#fff; }} .svc.primary .chip {{ border-color:#fff; }}
.node {{ background:#fff; border:1.5px solid #C5CFE0; border-radius:10px; padding:9px 11px 10px; }}
.node .h {{ display:flex; align-items:center; gap:7px; font-size:14px; font-weight:700; color:{T['ink']}; }}
.node .h .ic {{ color:{T['primary']}; display:flex; }}
.node .spec {{ display:flex; gap:4px; flex-wrap:wrap; margin:6px 0; }}
.node .spec span {{ font-size:11.5px; font-weight:700; color:{T['ink']}; background:{T['tint2']}; border-radius:5px; padding:2px 6px; }}
.node .runs {{ font-size:12.5px; color:{T['muted']}; line-height:1.4; font-weight:500; }} .node.key {{ border-color:{T['ink']}; border-width:2px; }}
.subnet {{ border:1.4px solid #B9CCF5; border-radius:12px; background:rgba(255,255,255,.6); padding:9px 11px 11px; }}
.subnet .t {{ font-size:13px; font-weight:700; color:{T['primary']}; margin-bottom:8px; }} .subnet .t small {{ font-weight:500; color:{T['muted']}; }}
.ent {{ background:#fff; border:1.5px solid {T['primary']}; border-radius:9px; overflow:hidden; width:100%; }}
.ent .eh {{ background:{T['ink']}; color:#fff; font-size:13.5px; font-weight:700; padding:7px 10px; }}
.ent .eh small {{ display:block; font-size:11.5px; font-weight:500; color:#AEB4C8; margin-top:1px; }}
.ent table {{ width:100%; border-collapse:collapse; }}
.ent td {{ font-size:12px; padding:4px 6px; border-top:1px solid {T['tint2']}; color:{T['body']}; font-weight:500; white-space:nowrap; }}
.ent td.ty {{ color:{T['muted']}; width:1%; }} .ent td.k {{ width:1%; text-align:right; }} .ent tr.hl td {{ background:{T['tint']}; }}
.ent .pk {{ font-size:10.5px; font-weight:700; color:#fff; background:{T['primary']}; border-radius:4px; padding:1px 5px; }}
.ent .fk {{ font-size:10.5px; font-weight:700; color:{T['primary']}; background:{T['tint']}; border-radius:4px; padding:1px 5px; }}
.ent .nt {{ color:{T['warn']}; font-weight:600; }}
.lyr {{ display:grid; grid-template-columns:44px 1fr 260px; gap:0 56px; align-items:center; }}
.lyr .num {{ width:34px; height:34px; border-radius:50%; background:{T['primary']}; color:#fff; font-weight:700; font-size:15px;
            display:flex; align-items:center; justify-content:center; margin-left:4px; }}
.band {{ display:grid; grid-template-columns:190px 1fr; gap:14px; align-items:stretch; }}
.band .lab {{ background:{T['ink']}; color:#fff; border-radius:10px; padding:12px 14px; display:flex; flex-direction:column; justify-content:center; }}
.band .lab .t {{ font-size:15px; font-weight:700; display:flex; align-items:center; gap:8px; }} .band .lab .t .ic {{ color:{T['ink_accent']}; display:flex; }}
.band .lab .s {{ font-size:12px; color:#AEB4C8; margin-top:4px; font-weight:500; line-height:1.35; }}
.band .ctl {{ display:grid; gap:10px; }}
.tl {{ display:grid; row-gap:8px; align-items:center; }}
.tl .lab {{ font-size:13px; font-weight:600; color:{T['ink']}; padding-right:10px; line-height:1.25; }}
.tl .lab small {{ display:block; font-size:11.5px; color:{T['muted']}; font-weight:500; }}
.tl .wk {{ font-size:12px; font-weight:700; color:{T['muted']}; text-align:center; border-bottom:1.5px solid {T['rule']}; padding-bottom:5px; }}
.tl .bar {{ height:30px; border-radius:6px; display:flex; align-items:center; padding:0 8px; font-size:12px; font-weight:700;
           color:#fff; white-space:nowrap; overflow:hidden; margin:0 2px; }}
.tl .k-phase {{ background:{T['ink']}; }} .tl .k-sprint {{ background:{T['primary']}; }} .tl .k-track {{ background:{T['mid_bar']}; }}
.tl .k-lane {{ background:{T['light_bar']}; color:{T['ink']}; height:22px; font-weight:600; }}
.tl .k-muted {{ background:{T['tint2']}; color:#4B5563; height:22px; }}
.tl .sec {{ grid-column:1 / -1; font-size:13px; font-weight:700; color:{T['primary']}; margin-top:8px; border-top:1px solid {T['rule']}; padding-top:10px; }}
.tl .ms {{ display:flex; flex-direction:column; align-items:center; gap:3px; }}
.tl .ms .d {{ width:15px; height:15px; background:{T['warn']}; transform:rotate(45deg); border-radius:2px; }}
.tl .ms .t {{ font-size:11px; font-weight:700; color:{T['warn']}; white-space:nowrap; }}
.grid {{ display:grid; }} .mm.nat {{ display:flex; justify-content:center; }}
.mm.seq svg text, .mm.seq svg .messageText, .mm.seq svg .noteText, .mm.seq svg .labelText, .mm.seq svg .loopText {{ font-weight:500 !important; }}
""" + shape_css(T)


def _font_face():
    T = THEME
    return (f"@font-face {{ font-family:'{T['font']}'; src:url('file://{T['font_file']}'); font-weight:100 900; }}"
            if T.get("font_file") and Path(T["font_file"]).exists() else "")


def _css():
    """Stylesheet for the active theme, plus board rules and any add_css() extras."""
    base = _css_plan() if THEME.get("style") == "plan" else _css_classic()
    return base + _css_board() + "\n".join(_EXTRA_CSS)


def _css_plan():
    T = THEME
    return _font_face() + f"""
:root {{ --bg:{T['bg']}; --ink:{T['ink']}; --muted:{T['muted']}; --plane:{T['plane']}; --plane2:{T['plane2']};
  --soft:{T['soft']}; --accent:{T['accent']}; --on-accent:{T['on_accent']}; --hazard:{T['hazard']}; }}
* {{ box-sizing:border-box; margin:0; padding:0; }}
body {{ background:var(--bg); font-family:'{T['font']}', 'Inter', 'Segoe UI', Arial, sans-serif; color:var(--ink); }}
#canvas {{ position:relative; padding:28px 32px 26px; background:var(--bg); }}
.hd {{ margin-bottom:24px; border-top:4px solid var(--ink); padding-top:14px; }} .hd .rule {{ display:none; }}
.hd h1 {{ font-size:24px; font-weight:700; color:var(--ink); letter-spacing:-0.02em; line-height:1.15; }}
.hd p {{ font-size:14px; color:var(--muted); margin-top:5px; font-weight:500; }}
.row {{ display:flex; align-items:stretch; }} .col {{ display:flex; flex-direction:column; }}
.ic:empty {{ display:none; }}
.zone {{ background:var(--plane); padding:13px 16px 16px; position:relative; }}
.zone .zl {{ font-size:14.5px; font-weight:700; margin-bottom:12px; display:flex; align-items:center; gap:6px; color:var(--ink); }}
.zone .zi {{ display:flex; flex-direction:column; gap:14px; }}
.z-public {{ background:var(--bg); border:1.25px dashed var(--muted); }}
.z-dmz {{ background:var(--plane2); }} .z-private, .z-plain {{ background:var(--plane); }}
.z-cloud {{ background:var(--bg); border:1.25px solid var(--ink); }}
.grp {{ background:var(--plane2); padding:10px 12px 12px; }} .z-dmz .grp {{ background:var(--plane); }}
.grp .gl {{ font-size:13px; font-weight:700; color:var(--ink); margin-bottom:9px; }}
.grp .gi {{ display:flex; gap:10px; flex-wrap:wrap; }}
.comp {{ background:var(--bg); border:1.25px solid var(--ink); padding:9px 12px; display:flex; gap:9px;
        align-items:center; justify-content:center; text-align:center; min-width:0; position:relative; }}
.comp:has(> .ic) {{ justify-content:flex-start; text-align:left; }}
.comp .ic {{ color:var(--ink); flex:none; display:flex; }} .comp .txt {{ min-width:0; }}
.comp .nm {{ font-size:14px; font-weight:600; color:var(--ink); line-height:1.25; }}
.comp .sub {{ font-size:12.5px; color:var(--muted); line-height:1.35; margin-top:2px; font-weight:500; }}
.comp .tags {{ display:flex; flex-wrap:wrap; gap:4px; margin-top:6px; justify-content:center; }}
.tag {{ font-size:11.5px; font-weight:600; color:var(--ink); background:var(--plane); padding:1px 6px; }}
.comp.key {{ background:var(--ink); border-color:var(--ink); }} .comp.key .nm {{ color:var(--bg); }}
.comp.key .sub {{ color:var(--soft); }} .comp.key .tag {{ background:var(--muted); color:var(--bg); }}
.comp.primary {{ background:var(--accent); border-color:var(--on-accent); }}
.comp.primary .nm, .comp.primary .sub {{ color:var(--on-accent); }}
.comp.ghost {{ border-style:dashed; border-color:var(--muted); background:transparent; }}
.comp.actor {{ border-radius:999px; padding:9px 18px; }}
.comp.dec {{ border-width:1.5px; }}
.comp.warn {{ border-color:var(--hazard); }} .comp.warn .nm {{ color:var(--hazard); }}
.comp.muted, .comp.term {{ background:var(--plane); border-color:var(--muted); }} .comp.term .nm {{ color:var(--muted); }}
.lyr .comp .nm {{ display:flex; align-items:center; justify-content:space-between; gap:10px; }}
.lyr .comp {{ justify-content:flex-start; text-align:left; }}
.badge {{ font-size:11.5px; font-weight:700; padding:1px 7px; white-space:nowrap; flex:none; border:1.25px solid var(--ink);
         background:var(--bg); color:var(--ink); }}
.b-primary {{ background:var(--bg); color:var(--ink); border-color:var(--ink); }}
.b-neutral {{ background:var(--plane); color:var(--muted); border-color:var(--plane); }}
.b-warn {{ color:var(--hazard); border-color:var(--hazard); }}
.note {{ font-size:12.5px; color:var(--ink); background:var(--plane); border-left:4px solid var(--ink);
        padding:8px 11px; line-height:1.4; font-weight:500; }}
.legend {{ display:flex; flex-wrap:wrap; gap:8px 22px; margin-top:22px; padding-top:12px; border-top:1px solid var(--ink);
          font-size:12.5px; color:var(--ink); font-weight:500; align-items:center; }}
.legend .li {{ display:flex; align-items:center; gap:8px; }} .legend .sw {{ width:28px; height:12px; border:0; }}
svg#wires {{ position:absolute; left:0; top:0; pointer-events:none; overflow:visible; }}
.elabel {{ font-family:'{T['font']}', sans-serif; font-size:12.5px; font-weight:600; }}
.chip {{ background:var(--bg); border:1px solid var(--ink); padding:7px 9px; font-size:13px; font-weight:600;
        color:var(--ink); line-height:1.25; }} .chip small {{ display:block; font-size:12px; font-weight:500; color:var(--muted); margin-top:2px; }}
.svc {{ border:1.25px solid var(--ink); background:var(--bg); padding:10px 12px 12px; }}
.svc .hdr {{ display:flex; align-items:center; gap:8px; font-size:15px; font-weight:700; color:var(--ink); margin-bottom:9px; }}
.svc .hdr .ic {{ display:flex; }} .svc .hdr .ic:empty {{ display:none; }} .svc .bd {{ display:grid; gap:8px; }}
.svc .chip {{ background:var(--plane); border-color:var(--plane); }}
.svc.key {{ background:var(--ink); border-color:var(--ink); }} .svc.key .hdr {{ color:var(--bg); }}
.svc.key .chip {{ background:var(--muted); border-color:var(--muted); color:var(--bg); }} .svc.key .chip small {{ color:var(--soft); }}
.svc.primary {{ background:var(--accent); border-color:var(--on-accent); }} .svc.primary .hdr {{ color:var(--on-accent); }}
.svc.primary .chip {{ background:var(--bg); border-color:var(--on-accent); }}
.node {{ background:var(--bg); border:1.25px solid var(--ink); padding:9px 11px 10px; }}
.node .h {{ display:flex; align-items:center; gap:7px; font-size:14px; font-weight:700; color:var(--ink); }}
.node .h .ic {{ display:flex; }} .node .h .ic:empty {{ display:none; }}
.node .spec {{ display:flex; gap:4px; flex-wrap:wrap; margin:6px 0; }}
.node .spec span {{ font-size:11.5px; font-weight:700; color:var(--ink); background:var(--plane); padding:1px 6px; }}
.node .runs {{ font-size:12.5px; color:var(--muted); line-height:1.4; font-weight:500; }} .node.key {{ border-width:2.5px; }}
.subnet {{ background:var(--plane2); padding:9px 11px 11px; }}
.subnet .t {{ font-size:13px; font-weight:700; color:var(--ink); margin-bottom:8px; }} .subnet .t small {{ font-weight:500; color:var(--muted); }}
.ent {{ background:var(--bg); border:1.25px solid var(--ink); width:100%; }}
.ent .eh {{ background:var(--ink); color:var(--bg); font-size:13.5px; font-weight:700; padding:7px 10px; }}
.ent .eh small {{ display:block; font-size:11.5px; font-weight:500; color:var(--soft); margin-top:1px; }}
.ent table {{ width:100%; border-collapse:collapse; }}
.ent td {{ font-size:12px; padding:4px 7px; border-top:1px solid var(--soft); color:var(--ink); font-weight:500; white-space:nowrap; }}
.ent td.ty {{ color:var(--muted); width:1%; }} .ent td.k {{ width:1%; text-align:right; }} .ent tr.hl td {{ background:var(--plane); }}
.ent .pk {{ font-size:10.5px; font-weight:700; color:var(--bg); background:var(--ink); padding:1px 5px; }}
.ent .fk {{ font-size:10.5px; font-weight:700; color:var(--ink); border:1px solid var(--ink); padding:0 4px; }}
.ent .nt {{ color:var(--hazard); font-weight:600; }}
.lyr {{ display:grid; grid-template-columns:44px 1fr 260px; gap:0 56px; align-items:center; }}
.lyr .num {{ width:32px; height:32px; background:var(--ink); color:var(--bg); font-weight:700; font-size:15px;
            display:flex; align-items:center; justify-content:center; margin-left:4px; }}
.band {{ display:grid; grid-template-columns:190px 1fr; gap:14px; align-items:stretch; }}
.band .lab {{ background:var(--ink); color:var(--bg); padding:12px 14px; display:flex; flex-direction:column; justify-content:center; }}
.band .lab .t {{ font-size:15px; font-weight:700; display:flex; align-items:center; gap:8px; }} .band .lab .t .ic:empty {{ display:none; }}
.band .lab .s {{ font-size:12px; color:var(--soft); margin-top:4px; font-weight:500; line-height:1.35; }}
.band .ctl {{ display:grid; gap:10px; }}
.tl {{ display:grid; row-gap:8px; align-items:center; }}
.tl .lab {{ font-size:13px; font-weight:600; color:var(--ink); padding-right:10px; line-height:1.25; }}
.tl .lab small {{ display:block; font-size:11.5px; color:var(--muted); font-weight:500; }}
.tl .wk {{ font-size:12px; font-weight:700; color:var(--muted); text-align:center; border-bottom:1.5px solid var(--ink); padding-bottom:5px; }}
.tl .bar {{ height:30px; display:flex; align-items:center; padding:0 8px; font-size:12px; font-weight:700;
           color:var(--bg); white-space:nowrap; overflow:hidden; margin:0 2px; }}
.tl .k-phase {{ background:var(--ink); }} .tl .k-sprint {{ background:var(--muted); }}
.tl .k-track {{ background:var(--plane2); color:var(--ink); }}
.tl .k-lane {{ background:var(--plane); color:var(--ink); height:22px; font-weight:600; }}
.tl .k-muted {{ background:transparent; border:1.25px dashed var(--muted); color:var(--muted); height:22px; }}
.tl .sec {{ grid-column:1 / -1; font-size:13px; font-weight:700; color:var(--ink); margin-top:8px; border-top:1px solid var(--ink); padding-top:10px; }}
.tl .ms {{ display:flex; flex-direction:column; align-items:center; gap:4px; }}
.tl .ms .d {{ width:12px; height:12px; background:var(--ink); transform:rotate(45deg); }}
.tl .ms .t {{ font-size:11px; font-weight:700; color:var(--ink); white-space:nowrap; }}
.grid {{ display:grid; }} .mm.nat {{ display:flex; justify-content:center; }}
.mm.seq svg text, .mm.seq svg .messageText, .mm.seq svg .noteText, .mm.seq svg .labelText, .mm.seq svg .loopText {{ font-weight:500 !important; }}
""" + shape_css(T) + """
.comp[data-node-shape] { --shape-fill:var(--bg); --shape-edge:var(--ink); }
.comp > .node-outline { stroke-width:1.25; } .node-outline .outline-detail { stroke-opacity:1; }
.comp[data-node-shape="decision"] { --shape-fill:var(--bg); --shape-edge:var(--ink); }
.comp[data-node-shape="terminal"], .comp.muted[data-node-shape] { --shape-fill:var(--plane); --shape-edge:var(--muted); }
.comp.key[data-node-shape] { --shape-fill:var(--ink); --shape-edge:var(--ink); }
.comp.primary[data-node-shape] { --shape-fill:var(--accent); --shape-edge:var(--on-accent); }
.comp.warn[data-node-shape] { --shape-fill:var(--bg); --shape-edge:var(--hazard); }
"""


def _css_board():
    """Board and region rules. Shared mechanics; colours follow the theme."""
    T = THEME
    common = """
.board { display:grid; position:relative; justify-content:start; }
.board > .cellw { position:relative; z-index:2; display:flex; min-width:0; }
.board > .cellw.a-stretch > * { flex:1 1 auto; min-width:0; }
.rg { position:relative; z-index:0; min-width:0; }
.rg .rl { position:absolute; top:13px; white-space:nowrap; line-height:1.2; }
.rg .rl small { display:block; margin-top:3px; }
.rg .rt { position:absolute; top:15px; white-space:nowrap; }
.rg-frame .rl { top:auto; bottom:10px; }
"""
    if T.get("style") == "plan":
        return common + """
.rg-zone, .rg-band { background:var(--plane); } .rg.tone-deep { background:var(--plane2); }
.rg.tone-outside { background:var(--bg); border:1.25px dashed var(--muted); }
.rg.tone-white { background:var(--bg); border:1.25px solid var(--ink); }
.rg-group { background:var(--plane2); } .rg-group.tone-light { background:var(--plane); }
.rg-frame { border:1.25px dashed var(--ink); background:transparent; }
.rg .rl { font-size:15px; font-weight:700; color:var(--ink); }
.rg .rl small { font-size:12.5px; font-weight:500; color:var(--muted); }
.rg .rt { font-size:12.5px; font-weight:500; color:var(--muted); }
.rg-group .rl { font-size:13px; } .rg-frame .rl { font-size:12.5px; font-weight:500; color:var(--muted); }
"""
    return common + f"""
.rg-zone, .rg-band {{ background:{T['tint']}; border:1.6px dashed {T['zone_private_border']}; border-radius:16px; }}
.rg.tone-outside {{ background:#fff; border-color:#AEB6C2; }} .rg.tone-deep {{ background:#F4F5F7; border-color:#7A8394; }}
.rg.tone-white {{ background:{T['cloud_bg']}; border-color:{T['cloud']}; }}
.rg-group {{ background:rgba(255,255,255,.72); border:1.3px solid {T['rule']}; border-radius:12px; }}
.rg-frame {{ border:1.4px dashed {T['ink']}; border-radius:12px; }}
.rg .rl {{ font-size:13px; font-weight:700; color:{T['primary']}; }} .rg-group .rl {{ color:{T['ink']}; }}
.rg .rl small {{ font-size:12px; font-weight:500; color:{T['muted']}; }} .rg .rt {{ font-size:12px; color:{T['muted']}; }}
.rg-frame .rl {{ color:{T['muted']}; font-weight:600; }}
"""


# ============================================================================ router + lint (runs in the browser)
_JS = r"""
const NS='http://www.w3.org/2000/svg';
const REG_SEL='.rg,.zone,.grp,.svc,.subnet';
const NODE_SEL='.comp,.chip,.node,.ent,.tl .bar,.lyr .num,.band .lab';
function STY(){ return window.__STY; }
function CV(){ return document.getElementById('canvas'); }
function rel(el){ const r=el.getBoundingClientRect(), c=CV().getBoundingClientRect(); return {x:r.left-c.left, y:r.top-c.top, w:r.width, h:r.height}; }
function box(id){ const e=document.getElementById(id); if(!e) throw new Error('missing element id: '+id); return rel(e); }
function anc(b, side, f){ f=(f===undefined||f===null)?0.5:f;
  if(side==='top') return [b.x+b.w*f, b.y]; if(side==='bottom') return [b.x+b.w*f, b.y+b.h];
  if(side==='left') return [b.x, b.y+b.h*f]; return [b.x+b.w, b.y+b.h*f]; }
function outlineAnchor(id, b, side, fraction) {
  const element = document.getElementById(id);
  const frame = element.querySelector(':scope > .node-outline > .outline-frame');
  if (!frame) return anc(b, side, fraction);
  const outline = frame.ownerSVGElement.getBoundingClientRect();
  const bounds = element.getBoundingClientRect();
  const vertical = side === 'top' || side === 'bottom';
  const fromEnd = side === 'right' || side === 'bottom';
  const cross = Math.max(1, Math.min(99, (fraction ?? .5) * 100));
  const point = distance => { const axial = fromEnd ? 100 - distance : distance;
    return vertical ? new DOMPoint(cross, axial) : new DOMPoint(axial, cross); };
  let outside = 0, inside = 50;
  if (!frame.isPointInFill(point(inside))) return anc(b, side, fraction);
  for (let i = 0; i < 10; i++) { const midpoint = (outside + inside) / 2;
    if (frame.isPointInFill(point(midpoint))) inside = midpoint; else outside = midpoint; }
  const anchor = point(inside);
  const [x, y] = anc(b, side, fraction);
  return vertical ? [x, b.y + outline.y - bounds.y + anchor.y * outline.height / 100]
                  : [b.x + outline.x - bounds.x + anchor.x * outline.width / 100, y];
}
function inside(p,r,pad){ pad=pad||0; return p[0]>r.x-pad && p[0]<r.x+r.w+pad && p[1]>r.y-pad && p[1]<r.y+r.h+pad; }
function center(r){ return [r.x+r.w/2, r.y+r.h/2]; }
function parseColor(c){ const m=(c||'').match(/rgba?\(([^)]+)\)/); if(!m) return null;
  const p=m[1].split(/[\s,\/]+/).filter(Boolean).map(parseFloat); const a=p.length>3?p[3]:1; if(a<=0.001) return null;
  return {c:'#'+p.slice(0,3).map(v=>Math.max(0,Math.min(255,Math.round(v))).toString(16).padStart(2,'0')).join(''), a:Math.round(a*1000)/1000}; }
function regionsList(){ return [...CV().querySelectorAll(REG_SEL)].map(el=>({el, r:rel(el)})); }
function groundAt(x,y){ let best=null, area=Infinity;
  for(const {el,r} of window.__regions){ if(!inside([x,y],r)) continue; const col=parseColor(getComputedStyle(el).backgroundColor);
    if(!col||col.a<0.5) continue; const a=r.w*r.h; if(a<area){ area=a; best=col.c; } }
  return best || (parseColor(getComputedStyle(CV()).backgroundColor)||{c:'#ffffff'}).c; }
function segInfo(pts){ const segs=[]; let tot=0;
  for(let i=0;i<pts.length-1;i++){ const [ax,ay]=pts[i],[bx,by]=pts[i+1]; const L=Math.hypot(bx-ax,by-ay);
    segs.push({ax,ay,bx,by,L,horiz:Math.abs(by-ay)<=Math.abs(bx-ax)}); tot+=L; } return {segs,tot}; }
function pointAt(pts,frac){ const {segs,tot}=segInfo(pts); let d=tot*frac;
  for(let i=0;i<segs.length;i++){ const s=segs[i]; if(d<=s.L||i===segs.length-1){ const t=s.L?Math.min(1,d/s.L):0;
      return {x:s.ax+(s.bx-s.ax)*t, y:s.ay+(s.by-s.ay)*t, horiz:s.horiz}; } d-=s.L; } return {x:pts[0][0],y:pts[0][1],horiz:true}; }
// The longest stretch of the path outside every region that does not hold both ends, and outside every box.
function freeSpot(pts, srcEl, dstEl){
  const S=srcEl?rel(srcEl):null, D=dstEl?rel(dstEl):null, sc=S&&center(S), dc=D&&center(D);
  const block=window.__regions.filter(({r})=>!(sc&&dc&&inside(sc,r)&&inside(dc,r))).map(o=>o.r);
  const nodes=[...CV().querySelectorAll(NODE_SEL)].map(rel);
  let best=null;
  for(const s of segInfo(pts).segs){ if(s.L<1) continue; const n=Math.max(2,Math.ceil(s.L/2)); let run=null;
    for(let k=0;k<=n;k++){ const t=k/n, x=s.ax+(s.bx-s.ax)*t, y=s.ay+(s.by-s.ay)*t;
      const free=!block.some(r=>inside([x,y],r,-0.5)) && !nodes.some(r=>inside([x,y],r,2));
      if(free){ if(!run) run={t0:t,t1:t}; else run.t1=t; }
      if((!free||k===n)&&run){ const len=(run.t1-run.t0)*s.L;
        if(!best||len>best.len+0.5){ const tm=(run.t0+run.t1)/2; best={len,x:s.ax+(s.bx-s.ax)*tm,y:s.ay+(s.by-s.ay)*tm,horiz:s.horiz}; }
        run=null; } } }
  return best; }
// Without explicit ff/tf, put both ends on one shared line when the boxes overlap, so the edge runs straight.
function snapFr(e,A,B,fs,ts){
  if(e.ff!==undefined||e.tf!==undefined||e.snap===false||e.pts) return [e.ff,e.tf];
  const V=['top','bottom'], fv=V.includes(fs), tv=V.includes(ts); if(fv!==tv) return [e.ff,e.tf];
  if(!fv){ const lo=Math.max(A.y,B.y), hi=Math.min(A.y+A.h,B.y+B.h); if(hi-lo<10) return [e.ff,e.tf];
    const sm=(A.h<=B.h)?A:B; const y=Math.min(Math.max(sm.y+sm.h/2,lo+4),hi-4); return [(y-A.y)/A.h,(y-B.y)/B.h]; }
  const lo=Math.max(A.x,B.x), hi=Math.min(A.x+A.w,B.x+B.w); if(hi-lo<10) return [e.ff,e.tf];
  const sm=(A.w<=B.w)?A:B; const x=Math.min(Math.max(sm.x+sm.w/2,lo+4),hi-4); return [(x-A.x)/A.w,(x-B.x)/B.w]; }
window.__paths=[]; window.__labels=[]; window.__regions=[];
// How badly a label box collides: other wires (and their tape), placed labels, boxes, region titles.
function labelCost(b, e){
  let c=0; const hit=(x,y,pad)=>x>b.x-pad&&x<b.x+b.w+pad&&y>b.y-pad&&y<b.y+b.h+pad;
  for(const P of window.__paths){ if(P.e===e) continue; const pad=P.s.tape?(P.s.tw||13)/2:1.5;
    for(const s of segInfo(P.pts).segs){ const n=Math.max(2,Math.ceil(s.L/3));
      for(let k=0;k<=n;k++){ if(hit(s.ax+(s.bx-s.ax)*k/n, s.ay+(s.by-s.ay)*k/n, pad)){ c+=3; break; } } } }
  for(const L of window.__labels){ if(Math.max(0,Math.min(b.x+b.w,L.x+L.w)-Math.max(b.x,L.x))*Math.max(0,Math.min(b.y+b.h,L.y+L.h)-Math.max(b.y,L.y))>0) c+=4; }
  for(const el of CV().querySelectorAll(NODE_SEL+',.rg > .rl,.rg > .rt,.zone > .zl,.grp > .gl')){ const r=rel(el);
    if(Math.max(0,Math.min(b.x+b.w,r.x+r.w)-Math.max(b.x,r.x))*Math.max(0,Math.min(b.y+b.h,r.y+r.h)-Math.max(b.y,r.y))>4) c+=5; }
  return c; }
function drawLabel(svg, e, s, pts){
  const halo=(window.__LABELS==='halo'), lines=e.l.split('\n'), lh=15; let spot=null;
  if(e.lt!==undefined) spot=pointAt(pts,e.lt);
  else if(halo){ const f=freeSpot(pts, document.getElementById(e.f), document.getElementById(e.to)); if(f&&f.len>=18) spot=f; }
  if(!spot) spot=pointAt(pts,0.5);
  const g=document.createElementNS(NS,'g'); svg.appendChild(g);
  const meta={lines:[], anchor:'middle', color:s.lc||s.c, halo:null, pill:null};
  if(halo){
    // Two candidate sides (above/below a horizontal run, right/left of a vertical one); keep the one that
    // touches fewer other wires, labels and boxes. A taped edge pushes its label clear of the tape.
    const clear=8+(s.tape?(s.tw||13)/2:0), n=lines.length;
    const sides=spot.horiz
      ? [{tx:spot.x, ty:spot.y-clear-(n-1)*lh, anchor:'middle'}, {tx:spot.x, ty:spot.y+clear+10, anchor:'middle'}]
      : [{tx:spot.x+clear+1, ty:spot.y+4.5-(n-1)*lh/2, anchor:'start'}, {tx:spot.x-clear-1, ty:spot.y+4.5-(n-1)*lh/2, anchor:'end'}];
    if(e.lside==='below'||e.lside==='left') sides.reverse();
    let pick=null;
    for(const c of sides){
      c.tx+=(e.lx||0); c.ty+=(e.ly||0);
      for(const ch of [...g.childNodes]) g.removeChild(ch);
      for(let i=0;i<n;i++){ const t=document.createElementNS(NS,'text'); t.setAttribute('class','elabel');
        t.setAttribute('text-anchor',c.anchor); t.setAttribute('x',c.tx); t.setAttribute('y',c.ty+i*lh); t.textContent=lines[i]; g.appendChild(t); }
      const bb=g.getBBox(); c.cost=labelCost({x:bb.x-2,y:bb.y-1,w:bb.width+4,h:bb.height+2}, e);
      if(!pick||c.cost<pick.cost) pick=c; if(c.cost===0||e.lside) break;
    }
    for(const ch of [...g.childNodes]) g.removeChild(ch);
    const probe=spot.horiz?[spot.x, pick.ty-4]:[pick.anchor==='end'?pick.tx-20:pick.tx+20, spot.y];
    const gc=groundAt(probe[0], probe[1]);
    for(let i=0;i<n;i++){ const t=document.createElementNS(NS,'text'); t.setAttribute('class','elabel');
      t.setAttribute('fill',meta.color); t.setAttribute('text-anchor',pick.anchor); t.setAttribute('x',pick.tx); t.setAttribute('y',pick.ty+i*lh);
      t.setAttribute('stroke',gc); t.setAttribute('stroke-width','4'); t.setAttribute('stroke-linejoin','round'); t.setAttribute('paint-order','stroke');
      t.textContent=lines[i]; g.appendChild(t); meta.lines.push({t:lines[i], x:pick.tx, y:pick.ty+i*lh}); }
    meta.anchor=pick.anchor; meta.halo=gc;
  } else {
    const tx=spot.x+(e.lx||0), ty=spot.y+(e.ly||0); let maxw=0; const tmp=[];
    for(let i=0;i<lines.length;i++){ const t=document.createElementNS(NS,'text'); t.setAttribute('class','elabel');
      t.setAttribute('fill',meta.color); t.setAttribute('text-anchor','middle'); t.setAttribute('x',tx);
      const y=ty+(i-(lines.length-1)/2)*lh+4; t.setAttribute('y',y); t.textContent=lines[i]; g.appendChild(t); tmp.push(t);
      meta.lines.push({t:lines[i], x:tx, y}); }
    for(const t of tmp){ maxw=Math.max(maxw,t.getBBox().width); }
    const r=document.createElementNS(NS,'rect'); const hh=lines.length*lh+6;
    r.setAttribute('x',tx-maxw/2-6); r.setAttribute('y',ty-hh/2); r.setAttribute('width',maxw+12); r.setAttribute('height',hh);
    r.setAttribute('rx',4); r.setAttribute('fill','#fff'); r.setAttribute('stroke',s.c); r.setAttribute('stroke-opacity','0.35');
    g.insertBefore(r,g.firstChild); meta.pill={x:tx-maxw/2-6, y:ty-hh/2, w:maxw+12, h:hh, fill:'#ffffff', stroke:s.c, opacity:0.35, rx:4};
  }
  const bb=g.getBBox(), cs=getComputedStyle(g.querySelector('text'));
  Object.assign(meta,{size:parseFloat(cs.fontSize), weight:cs.fontWeight, family:cs.fontFamily, box:{x:bb.x,y:bb.y,w:bb.width,h:bb.height}});
  window.__labels.push({text:e.l.replace(/\n/g,' '), x:bb.x, y:bb.y, w:bb.width, h:bb.height, e});
  return meta;
}
function draw(edges){
  const S=STY(); const cv=CV(); window.__regions=regionsList();
  const svg=document.createElementNS(NS,'svg'); svg.id='wires';
  svg.setAttribute('width',cv.scrollWidth); svg.setAttribute('height',cv.scrollHeight);
  let defs='<defs>'; for(const k in S){ defs+=`<marker id="a-${k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="${S[k].c}"/></marker>`; }
  svg.innerHTML=defs+'</defs>'; cv.appendChild(svg);
  for(const e of edges){
    const s=S[e.t||'sync']||S.sync, A=box(e.f), B=box(e.to), fs=e.fs||'bottom', ts=e.ts||'top';
    const [ff,tf]=snapFr(e,A,B,fs,ts);
    const [x1,y1]=outlineAnchor(e.f,A,fs,ff), [x2,y2]=outlineAnchor(e.to,B,ts,tf);
    const V=['top','bottom']; const fv=V.includes(fs), tv=V.includes(ts);
    const RX=v=>{ if(v==='x1')return x1; if(v==='x2')return x2; if(typeof v==='string'&&v.startsWith('r+'))return Math.max(A.x+A.w,B.x+B.w)+(+v.slice(2)); if(typeof v==='string'&&v.startsWith('l-'))return Math.min(A.x,B.x)-(+v.slice(2)); return v; };
    const RY=v=>{ if(v==='y1')return y1; if(v==='y2')return y2; if(typeof v==='string'&&v.startsWith('b+'))return Math.max(A.y+A.h,B.y+B.h)+(+v.slice(2)); if(typeof v==='string'&&v.startsWith('t-'))return Math.min(A.y,B.y)-(+v.slice(2)); return v; };
    let pts;
    if(e.pts){ pts=[[x1,y1],...e.pts.map(p=>[RX(p[0]),RY(p[1])]),[x2,y2]]; }
    else if(e.straight){ pts=[[x1,y1],[x2,y2]]; }
    else if(fv&&tv){ const my=(e.my!==undefined&&e.my!==null)?e.my:(y1+y2)/2; pts=(Math.abs(x1-x2)<1)?[[x1,y1],[x2,y2]]:[[x1,y1],[x1,my],[x2,my],[x2,y2]]; }
    else if(!fv&&!tv){ const mx=(e.mx!==undefined&&e.mx!==null)?e.mx:(x1+x2)/2; pts=(Math.abs(y1-y2)<1)?[[x1,y1],[x2,y2]]:[[x1,y1],[mx,y1],[mx,y2],[x2,y2]]; }
    else if(fv&&!tv){ pts=[[x1,y1],[x1,y2],[x2,y2]]; }
    else { pts=[[x1,y1],[x2,y1],[x2,y2]]; }
    const d='M'+pts.map(p=>p[0].toFixed(1)+','+p[1].toFixed(1)).join(' L');
    if(s.tape){ const tp=document.createElementNS(NS,'path'); tp.setAttribute('d',d); tp.setAttribute('fill','none');
      tp.setAttribute('stroke',s.tape); tp.setAttribute('stroke-width',s.tw||13); svg.appendChild(tp); }
    const p=document.createElementNS(NS,'path');
    p.setAttribute('d',d); p.setAttribute('fill','none'); p.setAttribute('stroke',s.c); p.setAttribute('stroke-width',s.w);
    if(s.d) p.setAttribute('stroke-dasharray',s.d); p.setAttribute('stroke-linejoin','round');
    if(!e.noarrow) p.setAttribute('marker-end',`url(#a-${e.t||'sync'})`); if(e.both) p.setAttribute('marker-start',`url(#a-${e.t||'sync'})`);
    svg.appendChild(p);
    window.__paths.push({e, pts, s, fs, ts, label:null});
  }
  for(const rec of window.__paths){ if(rec.e.l) rec.label=drawLabel(svg, rec.e, rec.s, rec.pts); }
}
function lint(){
  const W=[]; const cv=CV(); const C=cv.getBoundingClientRect();
  const R=el=>{const r=el.getBoundingClientRect(); return {x:r.left-C.left,y:r.top-C.top,w:r.width,h:r.height};};
  const boxes=[...cv.querySelectorAll('.comp,.ent,.chip,.node,.band .lab')].map(el=>({el,r:R(el)}));
  const textRect=el=>{ const rg=document.createRange(); rg.selectNodeContents(el); const r=rg.getBoundingClientRect(); return {x:r.left-C.left,y:r.top-C.top,w:r.width,h:r.height}; };
  const titles=[...cv.querySelectorAll('.zone > .zl,.grp > .gl,.rg > .rl,.rg > .rt,.c4-bhead .c4-type,.c4-bhead h2,.c4-bhead p')].map(el=>({el,r:textRect(el)}));
  const name=el=>el.id||(el.closest('[id]')||{}).id||el.className;
  const right=C.width-(parseFloat(getComputedStyle(cv).paddingRight)||0);
  for(const el of cv.querySelectorAll('.comp,.ent,.node,.grp,.zone,.svc,.subnet,.tl,.rg')){ const r=R(el);
    if(r.x+r.w>right+1) W.push(`OVERFLOW: #${name(el)} extends ${Math.round(r.x+r.w-right)}px past the canvas margin — widen canvas or shrink columns (minmax(0,1fr))`); }
  for(const el of cv.querySelectorAll('.comp,.ent,.chip,.node,.ent td,.tl .bar')){
    if(el.scrollWidth>el.clientWidth+2) W.push(`CLIPPED: text overflows #${name(el)} ("${el.textContent.trim().slice(0,40)}") — shorten text, drop an annotation, or widen`); }
  const depth=(a,b)=>Math.min(Math.max(0,Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x)), Math.max(0,Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y)));
  for(const L of window.__labels){ const own=[document.getElementById(L.e.f),document.getElementById(L.e.to)];
    for(const {el,r} of boxes.concat(titles)){ const d=depth(L,r); if(!d) continue;
      const mine=own.some(o=>o&&(o===el||o.contains(el)||el.contains(o)));
      if((mine&&d>8)||(!mine&&d>3)){ W.push(`LABEL ON BOX: label "${L.text}" (${L.e.f}→${L.e.to}) overlaps #${name(el)} by ${Math.round(d)}px — move with lt/lx/ly, shorten, or widen the gap`); break; } } }
  for(const P of window.__paths){ const src=document.getElementById(P.e.f), dst=document.getElementById(P.e.to);
    const hit=new Set(), crossed=new Set();
    for(let i=0;i<P.pts.length-1;i++){ const [ax,ay]=P.pts[i], [bx,by]=P.pts[i+1]; const n=Math.max(2,Math.ceil(Math.hypot(bx-ax,by-ay)/5));
      for(let k=1;k<n;k++){ const x=ax+(bx-ax)*k/n, y=ay+(by-ay)*k/n;
        for(const el of cv.querySelectorAll('.comp,.ent,.chip,.node')){ if(el===src||el===dst||el.contains(src)||el.contains(dst)||src.contains(el)||dst.contains(el)) continue;
          const r=R(el); if(x>r.x+3&&x<r.x+r.w-3&&y>r.y+3&&y<r.y+r.h-3) hit.add(name(el)); }
        for(const {el,r} of titles){ if(x>r.x+1&&x<r.x+r.w-1&&y>r.y+1&&y<r.y+r.h-1) crossed.add(name(el)); } } }
    for(const h of hit) W.push(`LINE THROUGH BOX: ${P.e.f}→${P.e.to} crosses #${h} — reroute with mx/my/pts or rearrange the grid`);
    for(const h of crossed) W.push(`LINE THROUGH LABEL: ${P.e.f}→${P.e.to} crosses the label of #${h} — move the endpoint (ff/tf) or the region tag`); }
  const segs=[]; window.__paths.forEach((P,pi)=>{ for(let i=0;i<P.pts.length-1;i++){ const [ax,ay]=P.pts[i],[bx,by]=P.pts[i+1];
    if(Math.abs(ax-bx)<0.5) segs.push({pi,v:true,c:ax,a:Math.min(ay,by),b:Math.max(ay,by)});
    else if(Math.abs(ay-by)<0.5) segs.push({pi,v:false,c:ay,a:Math.min(ax,bx),b:Math.max(ax,bx)}); } });
  const seen=new Set();
  for(let i=0;i<segs.length;i++) for(let j=i+1;j<segs.length;j++){ const s=segs[i], t=segs[j];
    if(s.pi===t.pi||s.v!==t.v||Math.abs(s.c-t.c)>2.5) continue; const o=Math.min(s.b,t.b)-Math.max(s.a,t.a); if(o<14) continue;
    const A=window.__paths[s.pi].e, B=window.__paths[t.pi].e; if(A.f===B.f||A.to===B.to) continue;
    const key=s.pi+'-'+t.pi; if(seen.has(key)) continue; seen.add(key);
    W.push(`SHARED LANE: ${A.f}→${A.to} and ${B.f}→${B.to} run along the same ${s.v?'vertical':'horizontal'} line — give one a distinct ${s.v?'mx':'my'}`); }
  if(window.__PLAN){
    const regs=window.__regions;
    const outer=p=>{ let best=null,ba=-1; for(const o of regs){ if(!inside(p,o.r)) continue; const a=o.r.w*o.r.h; if(a>ba){ba=a;best=o.el;} } return best; };
    for(const P of window.__paths){ const a=outer(P.pts[0]), b=outer(P.pts[P.pts.length-1]);
      if(a!==b&&P.pts.length>2) W.push(`BENT CROSSING: ${P.e.f}→${P.e.to} turns while crossing between zones — put both ends in the same board row (or column) so it runs straight`); }
    for(const L of window.__labels){ for(const o of regs){ const r=o.r;
        const ox=Math.max(0,Math.min(L.x+L.w,r.x+r.w)-Math.max(L.x,r.x)), oy=Math.max(0,Math.min(L.y+L.h,r.y+r.h)-Math.max(L.y,r.y));
        const full=L.x>=r.x-1&&L.x+L.w<=r.x+r.w+1&&L.y>=r.y-1&&L.y+L.h<=r.y+r.h+1;
        if(ox*oy>6&&!full){ W.push(`LABEL ON BORDER: label "${L.text}" (${L.e.f}→${L.e.to}) straddles the edge of #${name(o.el)} — widen that gutter (board gutters=) or shorten the label`); break; } } }
    const acc=window.__paths.filter(P=>P.s&&P.s.tape).length+cv.querySelectorAll('.comp.primary,.svc.primary').length;
    if(acc>1) W.push(`ONE ACCENT: ${acc} elements use the accent (key edges, primary boxes) — keep one so the reader knows where to look`);
  }
  let minpx=99; const walker=document.createTreeWalker(cv,NodeFilter.SHOW_TEXT);
  while(walker.nextNode()){ const n=walker.currentNode; if(!n.textContent.trim()) continue; const el=n.parentElement; if(!el) continue;
    const fs=parseFloat(getComputedStyle(el).fontSize); if(fs&&fs<minpx) minpx=fs; }
  return {warnings:W, minpx, width:C.width, height:C.height};
}
// ---------------------------------------------------------------- scene: geometry for the SVG and draw.io exporters
function scene(){
  const cv=CV(), C=cv.getBoundingClientRect(); let seq=0;
  const R=el=>{ const r=el.getBoundingClientRect(); return {x:r.left-C.left, y:r.top-C.top, w:r.width, h:r.height}; };
  const sid=el=>{ if(!el.__sid) el.__sid=el.id||('_'+(++seq)); return el.__sid; };
  const role=el=>el.matches(REG_SEL)?'region':(el.matches(NODE_SEL)?'node':null);
  const owner=el=>{ let p=el; while(p&&p!==cv){ if(p.nodeType===1&&role(p)) return sid(p); p=p.parentElement; } return null; };
  const ctx=document.createElement('canvas').getContext('2d'); const asc={};
  const ascent=cs=>{ const k=cs.fontWeight+' '+cs.fontSize+' '+cs.fontFamily; if(!(k in asc)){ ctx.font=cs.fontStyle+' '+k; asc[k]=ctx.measureText('Hg').fontBoundingBoxAscent; } return asc[k]; };
  const out={w:C.width, h:C.height, bg:(parseColor(getComputedStyle(cv).backgroundColor)||{c:'#ffffff'}).c, items:[], edges:[]};
  const num=v=>parseFloat(v)||0;
  function svgMarkup(svg){
    if(svg.querySelector('style')) return {raw:true, markup:svg.outerHTML};
    const clone=svg.cloneNode(true); const src=[svg,...svg.querySelectorAll('*')], dst=[clone,...clone.querySelectorAll('*')];
    for(let i=0;i<src.length;i++){ const s=src[i], d=dst[i]; if(!['svg','g','path','rect','circle','ellipse','line','polyline','polygon'].includes(s.tagName)) continue;
      const cs=getComputedStyle(s); const f=parseColor(cs.fill), st=parseColor(cs.stroke);
      if(s.tagName!=='svg'&&s.tagName!=='g'){ d.setAttribute('fill', f?f.c:'none'); if(f&&f.a<1) d.setAttribute('fill-opacity',f.a);
        d.setAttribute('stroke', st?st.c:'none'); if(st){ d.setAttribute('stroke-width', num(cs.strokeWidth)); if(cs.strokeDasharray&&cs.strokeDasharray!=='none') d.setAttribute('stroke-dasharray', cs.strokeDasharray.replace(/px/g,''));
          const so=num(cs.strokeOpacity)*(st.a); if(so<1) d.setAttribute('stroke-opacity', so); d.setAttribute('stroke-linecap', cs.strokeLinecap); d.setAttribute('stroke-linejoin', cs.strokeLinejoin);
          if(cs.vectorEffect&&cs.vectorEffect!=='none') d.setAttribute('vector-effect', cs.vectorEffect); } }
      d.removeAttribute('class'); d.removeAttribute('style'); }
    clone.removeAttribute('width'); clone.removeAttribute('height'); clone.removeAttribute('aria-hidden'); clone.removeAttribute('focusable');
    return {raw:false, markup:clone.innerHTML, viewBox:svg.getAttribute('viewBox'), par:svg.getAttribute('preserveAspectRatio')||''};
  }
  function texts(n){
    const s=n.textContent; if(!s.trim()) return [];
    const el=n.parentElement, cs=getComputedStyle(el); if(cs.visibility==='hidden') return [];
    const rg=document.createRange(), lines=[]; let cur=null;
    for(let i=0;i<s.length;i++){ rg.setStart(n,i); rg.setEnd(n,i+1); const rs=rg.getClientRects(); if(!rs.length) continue;
      const r=rs[0], ws=/\s/.test(s[i]);
      if(!cur||Math.abs(r.top-cur.top)>2){ if(ws) continue; cur={top:r.top, l:r.left, rt:r.right, t:'', h:r.height}; lines.push(cur); }
      cur.t+=s[i]; if(!ws){ cur.rt=Math.max(cur.rt,r.right); cur.l=Math.min(cur.l,r.left); } }
    const a=ascent(cs), col=parseColor(cs.color)||{c:'#000000',a:1}, tt=cs.textTransform;
    const tf=t=>tt==='uppercase'?t.toUpperCase():tt==='lowercase'?t.toLowerCase():tt==='capitalize'?t.replace(/(^|\s)(\S)/g,(m,p,c)=>p+c.toUpperCase()):t;
    return lines.map(L=>({type:'text', text:tf(L.t.replace(/\s+/g,' ').trim()), x:L.l-C.left, y:L.top-C.top+a, top:L.top-C.top, w:L.rt-L.l, h:L.h,
      size:num(cs.fontSize), weight:cs.fontWeight, family:cs.fontFamily, color:col.c, opacity:col.a, ls:cs.letterSpacing==='normal'?0:num(cs.letterSpacing),
      owner:owner(el)})).filter(t=>t.text);
  }
  function walk(el){
    if(el.id==='wires') return;
    const tag=el.tagName.toLowerCase(); if(tag==='style'||tag==='script') return;
    const cs=getComputedStyle(el); if(cs.display==='none'||cs.visibility==='hidden') return;
    if(tag==='svg'){ const m=svgMarkup(el); out.items.push({type:'svg', ...R(el), owner:owner(el.parentElement), outline:el.classList.contains('node-outline'), ...m}); return; }
    if(tag==='img'){ out.items.push({type:'img', ...R(el), src:el.src, owner:owner(el.parentElement)}); return; }
    if(el!==cv){
      const fill=parseColor(cs.backgroundColor), rl=role(el);
      const borders=['Top','Right','Bottom','Left'].map(s=>{ const w=num(cs['border'+s+'Width']), st=cs['border'+s+'Style'], c=parseColor(cs['border'+s+'Color']);
        return (w>0&&st!=='none'&&st!=='hidden'&&c)?{w,style:st,c:c.c,a:c.a}:null; });
      if(fill||rl||borders.some(Boolean)){
        // A rotated box (e.g. a milestone diamond) is exported as its unrotated geometry plus an angle.
        let geo=R(el), rot=0; const m=/matrix\(([^)]+)\)/.exec(cs.transform||'');
        if(m){ const [ma,mb]=m[1].split(',').map(parseFloat); rot=Math.round(Math.atan2(mb,ma)*18000/Math.PI)/100;
          if(rot){ const cx=geo.x+geo.w/2, cy=geo.y+geo.h/2; geo={x:cx-el.offsetWidth/2, y:cy-el.offsetHeight/2, w:el.offsetWidth, h:el.offsetHeight}; } }
        out.items.push({type:'box', sid:sid(el), dom:el.id||'', role:rl, cls:typeof el.className==='string'?el.className:'', ...geo, rot,
          fill, borders, radius:num(cs.borderTopLeftRadius), owner:owner(el.parentElement), shape:el.getAttribute('data-node-shape')||'',
          depth:+(el.getAttribute('data-depth')||0)}); } }
    for(const ch of el.childNodes){ if(ch.nodeType===3) out.items.push(...texts(ch)); else if(ch.nodeType===1) walk(ch); }
  }
  walk(cv);
  const S=STY();
  for(const P of window.__paths){
    out.edges.push({f:P.e.f, to:P.e.to, fsid:sid(document.getElementById(P.e.f)), tsid:sid(document.getElementById(P.e.to)),
      t:P.e.t||'sync', pts:P.pts, c:P.s.c, w:P.s.w, d:P.s.d||'', tape:P.s.tape||'', tw:P.s.tw||13,
      end:!P.e.noarrow, start:!!P.e.both, label:P.label, text:P.e.l||''});
  }
  return out;
}
"""


def _edge_styles():
    """Line types. Each means one thing: sync request, async job, egress, auth, data access, warn (failure path),
    key (the one path the figure is about: ink on accent tape), opt (optional / conditional)."""
    T = THEME
    if T.get("style") == "plan":
        return {"sync": dict(c=T["ink"], w=1.5, d=""), "async": dict(c=T["ink"], w=1.5, d="6 4"),
                "egress": dict(c=T["ink"], w=1.6, d="9 5"), "auth": dict(c=T["ink"], w=1.6, d="1.5 4"),
                "data": dict(c=T["muted"], w=1.4, d="", lc=T["ink"]), "warn": dict(c=T["hazard"], w=1.8, d="6 4"),
                "key": dict(c=T["on_accent"], w=2, d="", tape=T["accent"], tw=13, lc=T["ink"]),
                "opt": dict(c=T["muted"], w=1.4, d="5 4", lc=T["ink"])}
    return {"sync": dict(c=T["primary"], w=2, d=""), "async": dict(c=T["primary"], w=2, d="7 5"),
            "egress": dict(c=T["cloud"], w=2.4, d="8 5"), "auth": dict(c=T["ink"], w=1.8, d="2 4"),
            "data": dict(c=T["muted"], w=1.7, d="", lc="#4B5563"), "warn": dict(c=T["warn"], w=2, d=""),
            "key": dict(c=T["primary"], w=2.4, d="", tape=T["tint2"], tw=12),
            "opt": dict(c=T["muted"], w=1.7, d="5 4", lc="#4B5563")}


LEGEND_TEXT = {"sync": "Synchronous request (HTTPS)", "async": "Asynchronous job (queue)",
               "egress": "Crosses to the cloud provider", "auth": "Authentication (SSO)",
               "data": "Internal data access", "warn": "Failure / fallback path",
               "key": "The path this figure is about", "opt": "Optional",
               "z-public": "Internet", "z-dmz": "DMZ", "z-private": "Internal network", "z-cloud": "Cloud account",
               "rg-zone": "Zone", "rg-deep": "Inner zone", "rg-outside": "Outside your control",
               "rg-white": "External provider", "rg-group": "Tier", "rg-frame": "Enforcement boundary"}


def _swatches():
    """Legend swatch (background, border CSS) per zone/region key, for the active theme."""
    T = THEME
    if T.get("style") == "plan":
        return {"z-public": (T["bg"], f"1.25px dashed {T['muted']}"), "z-dmz": (T["plane2"], "0"),
                "z-private": (T["plane"], "0"), "z-cloud": (T["bg"], f"1.25px solid {T['ink']}"),
                "rg-zone": (T["plane"], "0"), "rg-deep": (T["plane2"], "0"), "rg-group": (T["plane2"], "0"),
                "rg-outside": (T["bg"], f"1.25px dashed {T['muted']}"), "rg-white": (T["bg"], f"1.25px solid {T['ink']}"),
                "rg-frame": ("transparent", f"1.25px dashed {T['ink']}")}
    return {"z-public": ("#fff", "1.6px dashed #AEB6C2"), "z-dmz": ("#F4F5F7", "1.6px dashed #7A8394"),
            "z-private": (T["tint"], f"1.6px dashed {T['zone_private_border']}"),
            "z-cloud": (T["cloud_bg"], f"1.6px dashed {T['cloud']}"),
            "rg-zone": (T["tint"], f"1.6px dashed {T['zone_private_border']}"), "rg-deep": ("#F4F5F7", "1.6px dashed #7A8394"),
            "rg-group": ("#fff", f"1.3px solid {T['rule']}"), "rg-outside": ("#fff", "1.6px dashed #AEB6C2"),
            "rg-white": (T["cloud_bg"], f"1.6px dashed {T['cloud']}"), "rg-frame": ("transparent", f"1.4px dashed {T['ink']}")}


def _legend(keys, labels):
    S, zc = _edge_styles(), _swatches()
    txt = {**LEGEND_TEXT, **(labels or {})}
    out = []
    for k in keys:
        k = ZONE_ALIASES.get(k, k)
        if k in zc:
            f, b = zc[k]
            out.append(f'<div class="li"><div class="sw" style="background:{f};border:{b}"></div>{txt[k]}</div>')
        else:
            s = S[k]
            dash = f'stroke-dasharray="{s["d"]}"' if s["d"] else ""
            tape = f'<line x1="2" y1="6" x2="38" y2="6" stroke="{s["tape"]}" stroke-width="10"/>' if s.get("tape") else ""
            out.append(f'<div class="li"><svg width="40" height="12">{tape}<line x1="2" y1="6" x2="30" y2="6" stroke="{s["c"]}" '
                       f'stroke-width="{max(s["w"], 1.8)}" {dash}/><path d="M30,1 L38,6 L30,11 z" fill="{s["c"]}"/></svg>{txt[k]}</div>')
    return f'<div class="legend">{"".join(out)}</div>'


# ============================================================================ environment
def _chromium():
    """Find a Chromium binary Playwright can launch (None = let Playwright decide)."""
    for root in ("/opt/pw-browsers", os.path.expanduser("~/.cache/ms-playwright"), "/home/*/.cache/ms-playwright"):
        hits = glob.glob(f"{root}/chromium-*/chrome-linux/chrome")
        hits += glob.glob(f"{root}/chromium-*/chrome-linux64/chrome")
        if hits:
            return max(hits, key=lambda path: Path(path).parent.parent.name.removeprefix("chromium-").zfill(10))
    return None


def _headless_for_mermaid():
    for pat in [os.path.expanduser("~/.cache/puppeteer/chrome-headless-shell/*/chrome-headless-shell-linux64/chrome-headless-shell"),
                "/home/*/.cache/puppeteer/chrome-headless-shell/*/chrome-headless-shell-linux64/chrome-headless-shell",
                os.path.expanduser("~/.cache/puppeteer/chrome/*/chrome-linux64/chrome"), "/home/*/.cache/puppeteer/chrome/*/chrome-linux64/chrome"]:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[-1]
    return _chromium()


def doctor():
    """Print what is available in this environment."""
    try:
        import playwright  # noqa
        pw = "yes"
    except ImportError:
        pw = "NO  (pip install playwright --break-system-packages && playwright install chromium)"
    mm = subprocess.run(["bash", "-lc", "command -v mmdc"], capture_output=True, text=True).stdout.strip()
    print("playwright:", pw)
    print("chromium  :", _chromium() or "let Playwright resolve")
    print("mmdc      :", mm or "not found (npm i -g @mermaid-js/mermaid-cli) — only needed for mermaid()")
    print("headless  :", _headless_for_mermaid())
    print("font      :", THEME["font"], "->", THEME.get("font_file") or "system font")
    print("icons     :", len(json.loads((ASSETS / "icons/icon-nodes.json").read_text())), "Lucide icons,", len(BRAND_ICONS), "cloud marks")


# ============================================================================ render
def render(name, title, subtitle, body, edges=(), legend=(), width=1000, scale=2, out_dir="diagrams_out",
           target=None, legend_labels=None, formats=("png", "svg", "drawio"), lint=True, header=True, quiet=False):
    """Render to <out_dir>/<name>.{png,svg,drawio} (add "pdf" for vector PDF). Returns paths, warnings, text size.

    formats: any of png | svg (light/dark adaptive, fonts embedded) | drawio (editable: containers, attached
    connectors) | pdf. target: docx-portrait | docx-landscape | a4-portrait | pptx-full | pptx-half — reports
    printed text size.
    """
    from playwright.sync_api import sync_playwright
    out = Path(out_dir).resolve()
    (out / "src").mkdir(parents=True, exist_ok=True)
    hd = f'<div class="hd"><div class="rule"></div><h1>{title}</h1>{f"<p>{subtitle}</p>" if subtitle else ""}</div>' if header else ""
    flags = (f"window.__PLAN={json.dumps(THEME.get('style') == 'plan')};"
             f"window.__LABELS={json.dumps(THEME.get('labels', 'box'))};")
    html = (f'<!doctype html><html><head><meta charset="utf-8"><style>{_css()}</style></head><body>'
            f'<div id="canvas" style="width:{width}px">{hd}{body}{_legend(legend, legend_labels) if legend else ""}</div>'
            f'<script>window.__STY={json.dumps(_edge_styles())};{flags}{_JS}</script></body></html>')
    src = out / "src" / f"{name}.html"
    src.write_text(html)
    res = {"png": str(out / f"{name}.png"), "html": str(src)}
    with sync_playwright() as p:
        exe = _chromium()
        b = p.chromium.launch(**({"executable_path": exe} if exe else {}))
        pg = b.new_page(viewport={"width": width + 20, "height": 800}, device_scale_factor=scale)
        pg.goto(src.as_uri())
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(250)
        pg.evaluate(f"draw({json.dumps(list(edges))})")
        info = pg.evaluate("lint()")
        pg.locator("#canvas").screenshot(path=res["png"])
        if "pdf" in formats:
            res["pdf"] = str(out / f"{name}.pdf")
            h = int(info["height"]) + 2
            pg.pdf(path=res["pdf"], width=f"{int(info['width'])}px", height=f"{h}px", print_background=True,
                   margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
        sc = pg.evaluate("scene()") if {"svg", "drawio"} & set(formats) else None
        b.close()
    if sc is not None:
        import ds_export
        if "svg" in formats:
            res["svg"] = str(out / f"{name}.svg")
            Path(res["svg"]).write_text(ds_export.to_svg(sc, THEME, title=title))
        if "drawio" in formats:
            res["drawio"] = str(out / f"{name}.drawio")
            Path(res["drawio"]).write_text(ds_export.to_drawio(sc, THEME, title=title or name))
    res["warnings"] = info["warnings"] if lint else []
    res["min_text_px"] = info["minpx"]
    res["size_px"] = (round(info["width"]), round(info["height"]))
    if target and TARGETS.get(target, (None,))[0]:
        inches, min_pt = TARGETS[target]
        pt = info["minpx"] * inches * 72 / info["width"]
        res["min_text_pt"] = round(pt, 1)
        # height check: fits on the page at that width?
        h_in = inches * info["height"] / info["width"]
        res["height_in"] = round(h_in, 1)
        box_h = {"docx-portrait": 8.9, "docx-landscape": 6.3, "a4-portrait": 9.3, "pptx-full": 5.9, "pptx-half": 5.9}.get(target)
        if box_h and h_in > box_h:
            res["warnings"].append(f"TOO TALL: at {target} width it is {h_in:.1f}in tall (box {box_h}in) — it will be scaled down "
                                   f"to fit the height, shrinking text further; split it or rearrange into more columns")
        if target.startswith("pptx") and box_h and h_in < box_h * 0.45:
            res["warnings"].append(f"BANNER: only {h_in:.1f}in of a {box_h}in slide area — reshape toward ~{inches / box_h:.1f}:1 "
                                   f"(add a row, stack zones, or raise font sizes)")
        if round(pt, 1) < min_pt:
            res["warnings"].append(f"LEGIBILITY: smallest text ≈ {pt:.1f}pt at {target} width (want ≥ {min_pt}pt) — "
                                   f"reduce canvas width, enlarge fonts, or use a landscape/full-slide target")
    if not quiet:
        tag = f" | smallest text {res.get('min_text_pt', '?')}pt @ {target}" if target else ""
        print(f"[diagram] {res['png']}  {res['size_px'][0]}x{res['size_px'][1]}css{tag}")
        for w in res["warnings"]:
            print("   ⚠", w)
        if not res["warnings"]:
            print("   ✓ lint clean")
    return res


# ============================================================================ mermaid bridge
def _mermaid_config():
    T = THEME
    plan = T.get("style") == "plan"
    return {"theme": "base", "themeVariables": {
        "fontFamily": f"{T['font']}, sans-serif", "fontSize": "17px", "primaryColor": T["tint"], "primaryBorderColor": T["primary"],
        "primaryTextColor": T["ink"], "lineColor": T["primary"], "textColor": T["ink"], "actorBkg": T["ink"], "actorBorder": T["ink"],
        "actorTextColor": T["bg"] if plan else "#FFFFFF", "actorLineColor": T["muted"] if plan else "#9AA6BD", "signalColor": T["primary"], "signalTextColor": T["ink"],
        "labelBoxBkgColor": T["primary"], "labelBoxBorderColor": T["primary"], "labelTextColor": "#FFFFFF", "loopTextColor": T["ink"],
        "noteBkgColor": T["warn_bg"], "noteBorderColor": T["ink"] if plan else T["warn"], "noteTextColor": T["body"], "activationBkgColor": T["tint2"],
        "activationBorderColor": T["primary"], "sequenceNumberColor": "#FFFFFF", "edgeLabelBackground": "#FFFFFF"},
        "sequence": {"mirrorActors": False, "actorMargin": 26, "boxMargin": 8, "messageMargin": 30, "noteMargin": 10, "wrap": True,
                     "width": 150, "useMaxWidth": True, "messageFontSize": 17, "noteFontSize": 16, "actorFontSize": 16}}


def mermaid(name, code, title, subtitle="", width=1150, natural=False, footer="", out_dir="diagrams_out", target=None, **kw):
    """Render Mermaid (best for sequenceDiagram) inside the standard frame. Use 'participant', never 'actor'
    (actor labels render white-on-white). natural=True keeps Mermaid's own size instead of fitting the width."""
    out = Path(out_dir).resolve()
    (out / "src").mkdir(parents=True, exist_ok=True)
    src, svgp = out / "src" / f"{name}.mmd", out / "src" / f"{name}.svg"
    cfg, pp = out / "src" / "_mermaid.json", out / "src" / "_puppeteer.json"
    src.write_text(code)
    cfg.write_text(json.dumps(_mermaid_config()))
    exe = _headless_for_mermaid()
    pp.write_text(json.dumps({"args": ["--no-sandbox"], **({"executablePath": exe} if exe else {})}))
    r = subprocess.run(["mmdc", "-i", str(src), "-o", str(svgp), "-c", str(cfg), "-p", str(pp), "-b", "transparent",
                        "-w", str(width - 70)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("mmdc failed:\n" + (r.stderr or r.stdout)[-1500:])
    svg = svgp.read_text()
    if not natural:
        svg = re.sub(r'style="max-width:\s*[\d.]+px;?"', 'style="width:100%;height:auto"', svg, count=1)
    body = f'<div class="{"mm nat" if natural else "mm seq"}">{svg}</div>{footer}'
    return render(name, title, subtitle, body, [], width=width, out_dir=out_dir, target=target, **kw)


if __name__ == "__main__":
    import sys
    if "--doctor" in sys.argv:
        doctor()
    elif len(sys.argv) > 2 and sys.argv[1] == "--icons":
        print(find_icons(sys.argv[2], 40))
    else:
        print(__doc__)
