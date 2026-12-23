"""Document-ready C4 notation on top of Diagram Studio's renderer."""

from html import escape

import diagram
from diagram import edge, icon, render
from node_shapes import node_shape, shape_icon, shape_outline


_CSS_CLASSIC = """
.comp.c4-element { width: 100%; background: #fff; border: 1px solid #aebad0; border-radius: 11px;
  padding: 10px 12px; gap: 10px; box-shadow: 0 2px 4px #1118270d; }
.comp.c4-element.c4-person { background: #eef2ff; border-color: #a5b4fc; }
.comp.c4-element.c4-external, .c4-boundary.c4-external { border-style: dashed; background: #f8fafc; }
.c4-element .txt { min-width: 0; flex: 1; }
.c4-element .nm { font-size: 15px; }
.c4-element .sub { color: #475569; }
.c4-type { margin-bottom: 4px; color: #4338ca; font-size: 11.5px; font-weight: 700; }
.c4-tech { margin-top: 4px; font-size: 12px; color: #334155; font-weight: 600; }
.c4-details { border-top: 1px solid #e2e8f0; margin-top: 8px; padding-top: 6px; list-style: none;
  font: 12px/1.5 ui-monospace, monospace; color: #334155; }
.c4-boundary { width: 100%; border: 1px solid #aab9d4; border-radius: 14px; background: #f5f7ff; padding: 12px; }
.c4-boundary .c4-boundary { background: #fbfcff; }
.c4-boundary .c4-bhead { display: flex; align-items: flex-start; gap: 8px; margin-bottom: 10px; }
.c4-boundary .c4-bhead h2 { font-size: 14px; color: #17213b; }
.c4-boundary .c4-bhead p { font-size: 12px; color: #475569; margin-top: 3px; }
.c4-boundary .c4-type { margin-bottom: 3px; }
.c4-key { margin-top: 18px; border-top: 1px solid #cbd5e1; padding-top: 9px; color: #334155;
  font-size: 12px; line-height: 1.45; }
.c4-key h2 { font-size: 12px; color: #17213b; margin-bottom: 3px; }
.c4-key .c4-icons { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 6px; }
.c4-key .c4-icons span { display: inline-flex; align-items: center; gap: 5px; }
.c4-key .c4-icons svg { color: #4338ca; }
"""

# Plan theme: square cards on concrete planes, type in small caps, no tint, no shadow.
_CSS_PLAN = """
.comp.c4-element { width: 100%; background: var(--bg); border: 1.25px solid var(--ink); border-radius: 0;
  padding: 10px 12px; gap: 10px; box-shadow: none; justify-content: flex-start; text-align: left; }
.comp.c4-element.c4-person { background: var(--plane2); border-color: var(--plane2); }
.comp.c4-element.c4-external { border-style: dashed; border-color: var(--muted); background: var(--bg); }
.c4-element .txt { min-width: 0; flex: 1; }
.c4-element .nm { font-size: 15px; }
.c4-element .sub { color: var(--muted); }
.c4-type { margin-bottom: 4px; color: var(--muted); font-size: 11px; font-weight: 700; letter-spacing: .06em;
  text-transform: uppercase; }
.c4-tech { margin-top: 4px; font-size: 12px; color: var(--ink); font-weight: 600; }
.c4-details { border-top: 1px solid var(--soft); margin-top: 8px; padding-top: 6px; list-style: none;
  font: 12px/1.5 "JetBrains Mono", ui-monospace, monospace; color: var(--ink); }
.c4-boundary { width: 100%; border: 0; border-radius: 0; background: var(--plane); padding: 12px 14px 12px; }
.c4-boundary .c4-boundary { background: var(--plane2); }
.c4-boundary.c4-external { background: transparent; border: 1.25px dashed var(--muted); }
.c4-boundary .c4-bhead { display: flex; align-items: flex-start; gap: 8px; margin-bottom: 10px; }
.c4-boundary .c4-bhead h2 { font-size: 14px; color: var(--ink); }
.c4-boundary .c4-bhead p { font-size: 12px; color: var(--muted); margin-top: 3px; }
.c4-boundary .c4-type { margin-bottom: 3px; }
.c4-key { margin-top: 18px; border-top: 1px solid var(--ink); padding-top: 9px; color: var(--muted);
  font-size: 12px; line-height: 1.45; }
.c4-key h2 { font-size: 12px; color: var(--ink); margin-bottom: 3px; }
.c4-key .c4-icons { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 6px; }
.c4-key .c4-icons span { display: inline-flex; align-items: center; gap: 5px; }
.c4-key .c4-icons svg { color: var(--ink); }
"""


def _css():
    return _CSS_PLAN if diagram.THEME.get("style") == "plan" else _CSS_CLASSIC


def element(cid, kind, name, description, technology="", ic=None, *, external=False, details=(), shape=None):
    """A labelled C4 person, software system, container, component or code element."""
    if not all(value.strip() for value in (kind, name, description)):
        raise ValueError("A C4 element needs a type, name and description")
    if kind in {"Container", "Container instance", "Component"} and not technology.strip():
        raise ValueError(f"C4 {kind.lower()} '{name}' needs a technology")
    classes = ["comp", "c4-element"]
    if kind == "Person":
        classes.append("c4-person")
    if external:
        classes.append("c4-external")
    silhouette = node_shape(shape, name, ic, technology=technology, infer_resources=kind in {
        "Container", "Container instance", "Infrastructure node", "Deployment node",
    })
    ic = shape_icon(silhouette, ic)
    shape_attr, outline = shape_outline(silhouette)
    image = f'<div class="ic">{icon(ic, 20)}</div>' if ic else ""
    tech = f'<div class="c4-tech">{escape(technology)}</div>' if technology else ""
    items = "".join(f"<li>{escape(detail)}</li>" for detail in details)
    attributes = f'<ul class="c4-details">{items}</ul>' if items else ""
    return (
        f'<div class="{" ".join(classes)}" id="{escape(cid)}"{shape_attr}>{outline}{image}<div class="txt">'
        f'<div class="c4-type">{escape(kind)}</div><div class="nm">{escape(name)}</div>'
        f'<div class="sub">{escape(description)}</div>{tech}{attributes}</div></div>'
    )


def boundary(cid, kind, name, inner, description="", ic=None, *, external=False):
    """A typed, nesting boundary for scope or a deployment node."""
    classes = "c4-boundary c4-external" if external else "c4-boundary"
    image = icon(ic, 19) if ic else ""
    summary = f'<p>{escape(description)}</p>' if description else ""
    return (
        f'<section class="{classes}" id="{escape(cid)}"><div class="c4-bhead">{image}<div>'
        f'<div class="c4-type">{escape(kind)}</div><h2>{escape(name)}</h2>{summary}</div></div>{inner}</section>'
    )


def relationship(source, target, action, technology="", *, step=None, **routing):
    """A directed, labelled relationship with an optional protocol and step number."""
    if not action.strip():
        raise ValueError("A C4 relationship needs an action label")
    if routing.get("both") or routing.get("noarrow"):
        raise ValueError("C4 relationships use a single direction")
    label = f"{step}. {action}" if step is not None else action
    if technology:
        label += f"\n{technology}"
    return edge(source, target, l=label, **routing)


def diagram_key(text, icons=()):
    """Explain the visible notation, including any named glyphs and cloud marks."""
    items = "".join(f"<span>{icon(mark, 15)}{escape(label)}</span>" for mark, label in icons)
    glyphs = f'<div class="c4-icons">{items}</div>' if items else ""
    return f'<style>{_css()}</style><aside class="c4-key"><h2>Diagram key</h2><p>{escape(text)}</p>{glyphs}</aside>'


def render_view(name, view, scope, body, edges, *, key, icons=(), width=1200, **options):
    """Render a scoped C4 view with its own diagram key."""
    return render(name, f"C4 {escape(view)} · {escape(scope)}", "", body + diagram_key(key, icons),
                  edges, width=width, **options)
