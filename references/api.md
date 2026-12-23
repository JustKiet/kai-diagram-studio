# diagram.py API reference

Contents: 1 Rendering and outputs · 2 Layout primitives · 2b Edge-first boards · 3 Boxes · 4 Connectors · 5 Patterns · 6 Legends and themes · 7 Mermaid · 8 Custom CSS

For C4 cards, boundaries, relationships and keys, see [C4 diagram guidance](c4.md). Icon parameters accept a Lucide name, a bundled cloud key or a local SVG/PNG `Path`. See [Diagram icons](icons.md) for keys and examples, and [Node shapes](node-shapes.md) for the `shape=` parameter shared by `comp()` and `c4.element()`.

All builders return **HTML strings**; compose them with `row`, `col` and `grid`, then pass the result to `render`.

---

## 1 Rendering and outputs

```python
res = render(name, title, subtitle, body, edges=(), legend=(), width=1000, scale=2,
             out_dir="diagrams_out", target=None, legend_labels=None, formats=("png", "svg", "drawio"),
             lint=True, header=True, quiet=False)
```

| Arg | Meaning |
|---|---|
| `name` | File stem → `<out_dir>/<name>.png`; HTML source kept in `<out_dir>/src/` for debugging |
| `title`, `subtitle` | Header (rule, title, grey subtitle). Make the title the claim and the subtitle the evidence. `header=False` omits it (e.g. slide already has a title) |
| `body` | HTML from the builders |
| `edges` | List of `edge(...)` dicts |
| `legend` | Keys to show. Lines: `key sync async egress auth data opt warn`. Board regions: `rg-zone rg-deep rg-outside rg-white rg-group rg-frame`. Classic zones: `z-public z-dmz z-private z-cloud` |
| `width` | Canvas width in CSS px — **the legibility lever** (see sizing reference) |
| `scale` | Device pixel ratio; 2 gives crisp print. PNG width = `width × scale` |
| `target` | `docx-portrait`, `docx-landscape`, `a4-portrait`, `pptx-full`, `pptx-half` → reports printed text size and warns |
| `formats` | Any of `png`, `svg`, `drawio`, `pdf` (see below) |

Returns `{"png", "html", "warnings", "min_text_px", "min_text_pt", "size_px", "height_in", ["svg"], ["drawio"], ["pdf"]}`.

### Outputs

| Format | What you get |
|---|---|
| `png` | Raster at `width × scale` px. Best for Word and slides |
| `svg` | The same drawing as vector shapes and text, Hanken Grotesk embedded. Colours sit in role classes, so under `prefers-color-scheme: dark` the plan theme switches to its night palette (web pages, GitHub, docs sites). Classic SVGs stay light |
| `drawio` | Uncompressed draw.io XML. Regions become containers (move a zone and its boxes come with it), boxes become editable shapes with their text, cylinders/hexagons/notes map to draw.io shapes, connectors are attached to their boxes with the same anchors and waypoints, labels keep their position, and the accent tape is a second edge under the key arrow. Fonts load from Google Fonts in draw.io |
| `pdf` | Vector PDF of the canvas for print |

The SVG and draw.io files are built from one `scene()` snapshot of the rendered page, so they match the PNG box for box. Things CSS can draw but the exporters approximate: box shadows and gradients are dropped, and a non-uniform border (e.g. only a left rule) becomes separate strips.

`doctor()` prints the environment; `find_icons("keyword")` searches icons.

---

## 2 Layout primitives

```python
row(*items, gap=14, style="")        # flex row; children stretch to equal height
col(*items, gap=14, style="")        # flex column
grid(*cells, cols=3, row_gap=40, col_gap=40, template=None, style="")   # CSS grid; template="1fr 1.4fr 1fr"
cell(r, c, html, span=1, rspan=1, align="center", valign="center")      # place html in grid row r, column c
```

- Use `style="flex:1"` on children to share width; `style="width:240px"` to fix it.
- `grid` columns use `minmax(0,1fr)` so long content cannot push the grid past the canvas.
- `cell(..., valign="start")` top-aligns (used for ERD cards of different heights).
- Empty grid cells are fine and useful: they create routing lanes.

---

## 2b Edge-first boards

Use a board whenever arrows cross between zones. Every zone shares one grid, so two boxes in the same row line up and the arrow between them is straight, with its label in the gutter between the zones.

```python
board(*items, cols, regions=(), col_gap=24, row_gap=26, gutters=None, row_gutters=None, row_min=None, style="")
at(r, c, html, span=1, rspan=1, align="stretch", valign="center")      # place html in board row r, column c (1-based)
region(rid, label="", cols=1, rows=None, kind="zone", tone="", tag="", sub="", pad=None)
```

| Arg | Meaning |
|---|---|
| `cols` | One width per logical column: px ints, or CSS such as `"1fr"` / `"auto"` |
| `gutters` | `{k: px}` gap after logical column `k`. Give 90–130 where labelled arrows cross between zones |
| `row_gutters` | `{k: px}` gap after row `k` |
| `row_min` | Minimum row height in px |
| `at(..., align=)` | `stretch` (fill the column, default), `start`, `center`, `end` |
| `at(..., valign=)` | `center` (default: keeps same-row arrows straight), `start`, `end`, `stretch` (with `style="height:100%"` on the box, e.g. a proxy that spans rows) |
| `region cols`, `rows` | An int or `(first, last)`, inclusive. `rows=None` spans every row |
| `region kind` | `zone` flat plane, label top-left, `tag` top-right · `band` a zone used as a strip (control plane) · `group` deeper plane for a tier · `frame` dashed outline with the label at the bottom (an enforcement boundary: supervisor, VPC, policy perimeter) |
| `region tone` | `""` default · `deep` darker plane · `outside` white, dashed: the world outside your control · `white` white with an ink outline: an external provider · `light` (groups only) |
| `region sub` | A second caption line under the label (adds 18 px of top padding) |
| `region pad` | `(top, right, bottom, left)` to override the kind's padding |

Region padding is added to the gaps for you, nested regions stack their padding, and siblings that start or end on the same line are padded alike so their edges align. Regions must nest or stay apart: a partial overlap raises `ValueError`. When two regions cover the same cells, the one declared first is the outer one.

```python
body = board(
    at(1, 1, comp("repo", "", "Repo on host", "main and your branches")),
    at(1, 2, comp("ws", "", "Workspace copy", "kept on stop")),
    at(1, 3, comp("proxy", "", "Egress proxy", "allow list")),
    at(1, 4, comp("api", "", "Model API", "")),
    cols=[170, 160, 140, 140],
    regions=[region("host", "Your machine", cols=1, tag="trusted"),
             region("sbx", "Sandbox", cols=(2, 3), tag="untrusted"),
             region("net", "Internet", cols=4, tone="outside")],
    gutters={1: 100, 3: 80})
edges = [edge("ws", "repo", fs="left", ts="right", t="key", l="commits only"),
         edge("proxy", "api", fs="right", ts="left", l="allowed")]
```

---

## 3 Boxes

```python
comp(cid, icon, name, sub="", cls="", tags=None, style="")
```
The workhorse component box. `icon` is a Lucide name (`""` for none). `tags=["FastAPI","Redis"]` adds pills.
`cls` (combinable, space-separated):

| cls | Use |
|---|---|
| *(none)* | Normal component |
| `key` | Dark fill — the one or two components the diagram is about |
| `primary` | Accent fill for the focal element, outcome, or active state |
| `cloud` | External cloud or provider service (pairs with `z-cloud`) |
| `actor` | Person or external role (rounded) |
| `dec` | Decision in a flowchart (hexagon) |
| `warn` | Failure / fallback outcome |
| `term`, `muted` | Terminal or pass-through state (grey) |
| `ghost` | Optional / out-of-scope (dashed) |

```python
zone(zid, label, inner, cls="z-private", style="", inner_style="", ic=None)
```
Trust boundary, dashed. `cls`: `z-public`, `z-dmz`, `z-private`, `z-cloud`, `z-plain`. `ic="lock"` puts an icon before the label.

```python
group(gid, label, inner, style="", inner_style="")
```
Solid logical grouping (tier, lane, subsystem). Children flow in a wrapping row; pass `inner_style="flex-direction:column"` to stack, or `"flex-wrap:nowrap"` to keep one line.

```python
note(text, style="")      # callout under a diagram (ink rule in plan, amber in classic)
badge(text, kind)         # inline tag: primary | cloud | neutral | warn (plan keeps them ink, never accent)
```

---

## 4 Connectors

```python
edge(f, to, fs="bottom", ts="top", t="sync", l=None, **options)
```

| Option | Meaning |
|---|---|
| `f`, `to` | Element ids (any element with an id: comp, group, zone, subnet, entity...) |
| `fs`, `ts` | Side leaving `f` / entering `to`: `top`, `bottom`, `left`, `right` |
| `ff`, `tf` | Position along that side, 0–1. Unset, two boxes whose facing sides overlap by 10 px or more share one straight line (through the centre of the smaller box, kept inside the overlap); otherwise 0.5. Set them to separate several edges on one side |
| `snap` | `False` turns off the shared-line snap and uses 0.5 |
| `t` | Style: `sync` (solid), `async` (dashed), `egress` (long dash), `auth` (dotted), `data` (grey), `opt` (grey dashed: optional or conditional), `warn` (red dashed in plan, amber in classic), `key` (the claim's path: accent tape under the line; use once) |
| `l` | Label; `"\n"` for two lines. In the plan theme labels sit on a halo of the ground colour, beside the line |
| `lt` | Label position along the path, 0–1. Unset in the plan theme, the label goes on the longest run that is clear of boxes and of zones the edge only passes through (classic: the midpoint) |
| `lside` | Plan theme: which side of the line the label sits on, `above`/`below` on a horizontal run or `right`/`left` on a vertical one. Unset, it tries above/right first and keeps whichever side collides less with other wires, labels and boxes |
| `lx`, `ly` | Label offset in px (e.g. `ly=-14` lifts it above a horizontal line) |
| `mx` | x of the vertical segment for side→side routes (absolute canvas px) |
| `my` | y of the horizontal segment for top/bottom routes |
| `pts` | Explicit waypoints `[[x, y], ...]`; accepts tokens `"x1" "x2" "y1" "y2"` (start/end coordinates), `"b+N"` (N px below the lower of both boxes), `"t-N"`, `"r+N"`, `"l-N"` |
| `straight` | Direct diagonal line (rarely right) |
| `both` | Arrowheads at both ends |
| `noarrow` | No arrowhead |

Routing rules applied automatically:
- vertical side → vertical side: down, across at `my` (midpoint), down;
- horizontal → horizontal: across, up/down at `mx`, across;
- mixed (e.g. `fs="right", ts="top"`): an L-shape.

Recipes:
```python
edge("a", "b", fs="right", ts="left")                                   # side by side
edge("lb", "api", fs="right", ts="left", mx=262)                        # own lane in a known gap
edge("x", "y", fs="bottom", ts="bottom", pts=[["x1","b+26"],["x2","b+26"]])  # run underneath everything between
edge("d", "no", fs="right", ts="bottom", l="No", lt=0.3)                # decision branch up into a box
edge("s", "t", fs="right", ts="left", ff=0.3, tf=0.3, l="1 : n")        # ERD link in the header band
```
To find absolute `mx`: canvas padding is 34px left; a column of width W starts at 34 + W; put `mx` in the middle of the gap. On a board you rarely need `mx`/`my`: put the two ends in one row or column instead.

---

## 5 Patterns

```python
chip(title, sub="")                                   # module tile
svc(sid, icon, name, chips, cols=1, cls="", style="") # service with module chips; cls key | primary
node(nid, icon, name, specs=(), runs="", cls="", style="")   # infra card: specs=["8 vCPU","32 GB","RAID 10"]
subnet(sid, title, inner, sub="", style="")           # network segment around node()s
entity(eid, name, desc, fields)                       # ERD card; field = (name, type[, "PK"|"FK"|note[, highlight]])
ladder(layers, final=None) -> (html, edges)           # numbered stages with outcome column
    # layer = (id, name, desc, badge_text, badge_kind, outcome_text, "warn"|"muted", emphasise_bool)
bands(items, cols=4)                                  # security bands: (id, icon, title, sub, [(name, desc)...])
timeline(weeks, rows, milestones=(), label_width=210, unit="W")
    # row = (label, sublabel, [(start, end, text, kind)]); kind phase|sprint|track|lane|muted
    # row label "---" makes a section divider using sublabel as its title
    # milestone = (week, short_label)
```

---

## 6 Legends and themes

```python
render(..., legend=["key", "sync", "warn", "rg-frame"],
       legend_labels={"key": "The only way back into your repo", "rg-frame": "Enforcement boundary"})
set_theme()                                    # reset to plan (the default)
set_theme("classic")                           # the earlier indigo look with Lucide icons ("neutral" is an alias)
set_theme("plan", accent="#E4002B")            # brand accent, everything else unchanged
set_theme({"base": "classic", "primary": "#E4002B", "cloud": "#FF9900"})
```
Plan keys: `font font_file mono bg ink muted plane plane2 soft accent on_accent hazard night`, where `night` is a dict of the dark-mode overrides used by the SVG (`bg ink muted plane plane2 soft hazard`). Classic keys: `font font_file primary ink ink2 body muted rule tint tint2 warn warn_bg cloud cloud_bg cloud_border ink_accent light_bar mid_bar zone_private_border`. Both themes also carry `style` (`plan`/`classic`), `icons` (show Lucide glyphs) and `labels` (`halo`/`box`). Call `set_theme` before building HTML; keep one theme per document set.

---

## 7 Mermaid

```python
mermaid(name, code, title, subtitle="", width=1150, natural=False, footer="", out_dir="diagrams_out", target=None)
```
Renders with the theme's colours and font, inside the standard header frame. Use for **sequence diagrams**. `natural=True` keeps Mermaid's intrinsic size (otherwise it is fitted to the width). Always `participant X as Label`; use `<br/>` inside labels for two lines. `autonumber` works well. `footer=note(...)` adds a callout.

---

## 8 Custom CSS

`add_css("...")` appends CSS for the rest of the process — for bespoke classes or slide-sized fonts:
```python
add_css(".comp .nm{font-size:22px} .comp .sub{font-size:17px} .elabel{font-size:17px}")
```
In the plan theme, colours are CSS variables (`--bg --ink --muted --plane --plane2 --soft --accent --on-accent --hazard`); use them in custom CSS so the SVG export can switch to dark mode. Existing class names you can target: `.board .cellw`, `.rg .rl .rt` (board regions, label and tag), `.comp .nm .sub .ic .tags .tag`, `.zone .zl`, `.grp .gl`, `.chip`, `.svc .hdr`, `.node .h .spec .runs`, `.ent .eh td`, `.lyr .num`, `.band .lab .ctl`, `.tl .bar .lab .wk .ms`, `.note`, `.legend`, `.elabel` (connector labels).
