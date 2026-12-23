"""Semantic node silhouettes shared by Diagram Studio and C4 cards."""

import re


# Each outline uses the same 100×100 coordinates that Chromium uses for anchor lookup.
SHAPES = {
    "database": (
        "M0 6 C0 3 21 0 50 0 C79 0 100 3 100 6 V94 C100 97 79 100 50 100 C21 100 0 97 0 94 Z",
        "M0 6 C0 9 21 11 50 11 C79 11 100 9 100 6",
    ),
    "object-storage": (
        "M0 6 Q50 -6 100 6 L94 96 Q50 104 6 96 Z",
        "M0 6 Q50 12 100 6",
    ),
    "queue": (
        "M8 0 H92 C97 0 100 13 100 50 C100 87 97 100 92 100 H8 C3 100 0 87 0 50 C0 13 3 0 8 0 Z",
        "M8 0 C3 19 3 81 8 100 M92 0 C97 19 97 81 92 100",
    ),
    "stream": ("M5 0 H100 L95 100 H0 Z", ""),
    "cache": ("M4 0 H100 V86 H96 V100 H0 V14 H4 Z", "M4 2 V86 H96"),
    "document": ("M0 0 H91 L100 23 V100 H0 Z", "M91 0 V23 H100"),
    "decision": ("M13 0 H87 L100 50 L87 100 H13 L0 50 Z", ""),
    "terminal": ("M13 0 H87 C94 0 100 22 100 50 C100 78 94 100 87 100 H13 C6 100 0 78 0 50 C0 22 6 0 13 0 Z", ""),
}

RESOURCE_NAMES = {
    "object-storage": re.compile(r"\b(minio|blob storage|object storage|amazon s3|s3 bucket|cloud storage bucket)\b", re.I),
    "queue": re.compile(r"\b(rabbitmq|amazon sqs|aws sqs|service bus queue|(?:message |task |job |work )queues?)\b|[\w]+_queue\b", re.I),
    "stream": re.compile(r"\b(redis streams?|redis live events|kafka topics?|(?:event|message) streams?)\b", re.I),
    "database": re.compile(r"\b(postgres(?:ql)?|pgvector|mysql|sqlite|cockroachdb|dynamodb|mongodb|databases?|sql store)\b", re.I),
    "cache": re.compile(r"\b(redis cache|memcached|cache|cached data)\b", re.I),
}
RESOURCE_ICONS = {
    "aws-rds": "database", "database": "database", "aws-sqs": "queue", "list-ordered": "queue",
}
FALLBACK_GLYPHS = {"database": "database", "object-storage": "archive", "queue": "list-ordered",
                   "stream": "waves", "cache": "zap", "document": "file-text"}


def node_shape(shape, name, ic, *, technology="", classes="", infer_resources=True):
    """Use explicit notation first and infer only from identifiable resource names."""
    if shape is not None:
        if shape != "card" and shape not in SHAPES:
            raise ValueError(f"Unknown node shape {shape!r}. Choose card or {', '.join(SHAPES)}.")
        return shape
    styles = classes.split()
    if "term" in styles:
        return "terminal"
    if "dec" in styles and str(name).rstrip().endswith("?"):
        return "decision"
    if not infer_resources:
        return "card"
    signals = f"{name} {technology}"
    matches = [key for key, pattern in RESOURCE_NAMES.items() if pattern.search(signals)]
    if not matches and isinstance(ic, str):
        return RESOURCE_ICONS.get(ic, "card")
    return matches[0] if len(matches) == 1 else "card"


def shape_icon(shape, ic):
    """Substitute a specific glyph for placeholders while preserving explicit assets."""
    if shape in FALLBACK_GLYPHS and ic in ("box", "database", "layers-3"):
        return FALLBACK_GLYPHS[shape]
    return ic


def shape_outline(shape):
    if shape == "card":
        return "", ""
    frame, detail = SHAPES[shape]
    extra = f'<path class="outline-detail" d="{detail}"/>' if detail else ""
    return (f' data-node-shape="{shape}"',
            '<svg class="node-outline" viewBox="0 0 100 100" preserveAspectRatio="none" '
            f'aria-hidden="true" focusable="false"><path class="outline-frame" d="{frame}"/>{extra}</svg>')


def shape_css(theme):
    return f"""
.comp[data-node-shape], .comp.c4-element[data-node-shape] {{
  isolation:isolate; background:transparent; border-color:transparent; box-shadow:none;
  padding:var(--shape-pad-top, 10px) var(--shape-pad-inline, 12px) var(--shape-pad-bottom, 10px);
}}
.comp.c4-element[data-node-shape].c4-external {{ background:transparent; border-color:transparent; }}
.comp > .node-outline {{ position:absolute; width:100%; height:100%; top:0; left:0; z-index:-1;
  overflow:visible; pointer-events:none; fill:none; stroke:var(--shape-edge, #94a3b8); stroke-width:1.35; stroke-linejoin:round; }}
.node-outline path {{ vector-effect:non-scaling-stroke; }}
.node-outline .outline-frame {{ fill:var(--shape-fill, #fff); }}
.node-outline .outline-detail {{ stroke-opacity:.7; }}
.comp:is(.ghost,.c4-external) > .node-outline .outline-frame {{ stroke-dasharray:4 3; }}
.comp[data-node-shape="database"] {{ --shape-fill:#f5f6ff; --shape-edge:#727eb9; --shape-pad-top:12px; --shape-pad-bottom:8px; }}
.comp[data-node-shape="object-storage"] {{ --shape-fill:#edf9f7; --shape-edge:#3b8275; --shape-pad-top:12px;
  --shape-pad-bottom:8px; --shape-pad-inline:17px; }}
.comp[data-node-shape="queue"] {{ --shape-fill:#f8f4fc; --shape-edge:#8567a2; --shape-pad-inline:17px; }}
.comp[data-node-shape="stream"] {{ --shape-fill:#eff8ff; --shape-edge:#527c9d; --shape-pad-inline:18px; }}
.comp[data-node-shape="cache"] {{ --shape-fill:#fff7e9; --shape-edge:#a97330; --shape-pad-top:13px; --shape-pad-inline:19px; }}
.comp[data-node-shape="document"] {{ --shape-fill:#f1f8ff; --shape-edge:#527c9d; --shape-pad-inline:19px; }}
.comp[data-node-shape="decision"] {{ --shape-fill:{theme['warn_bg']}; --shape-edge:{theme['warn']}; --shape-pad-inline:24px; }}
.comp[data-node-shape="terminal"] {{ --shape-fill:#f4f5f7; --shape-edge:#8f9baa; --shape-pad-inline:18px; }}
.comp.key[data-node-shape] {{ --shape-fill:{theme['ink']}; --shape-edge:{theme['ink_accent']}; }}
.comp.primary[data-node-shape] {{ --shape-fill:{theme['primary']}; --shape-edge:{theme['primary']}; }}
.comp.warn[data-node-shape] {{ --shape-fill:{theme['warn_bg']}; --shape-edge:{theme['warn']}; }}
"""
