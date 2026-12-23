---
name: diagram-studio
description: Create technical diagrams for documents, slides and architecture reviews, as PNG, theme-aware SVG (light and dark), editable draw.io files and vector PDF from one Python spec. Default look is a quiet "floor plan" (flat zone planes, square ink boxes, one yellow accent, verb-labelled arrows in the gutters); the earlier indigo look stays available as the classic theme. Supports all C4 views plus system architecture, trust zones, sandboxes and enforcement boundaries, network topology, security layers, sequences, process and data flows, data residency, state machines, ERDs, pipelines and timelines. Use for document-ready diagrams, draw.io diagrams people can keep editing, C4 notation and diagram galleries. Includes an edge-first grid layout, cloud marks, and geometry and legibility checks.
---

# Diagram Studio

Diagrams here are **HTML laid out with CSS, rendered by headless Chromium**. CSS grid/flex positions every box, so boxes never overlap; connectors are routed in the browser from the real rendered positions, so they always attach; and every render runs a **lint** that reports the defects that make diagrams look amateur. You write Python that returns HTML strings, never coordinates.

One spec produces every output: `png` (2× raster), `svg` (fonts embedded, follows the reader's light/dark setting), `drawio` (editable: zones become containers, boxes stay movable, arrows stay attached) and `pdf` (vector).

Open [the gallery](examples/gallery/index.html) to inspect all patterns and download each output. Start from the matching example in `examples/gallery.py` or `examples/c4_gallery.py`.

## Setup (once per session)

```bash
python3 <skill>/scripts/diagram.py --doctor        # checks Playwright/Chromium, mmdc, font, icons
python3 <skill>/examples/gallery.py --list          # show example keys
python3 <skill>/examples/gallery.py --out diagrams --strict           # regenerate the gallery (plan theme)
python3 <skill>/examples/gallery.py --out diagrams --theme classic    # the same gallery in the classic look
```
```python
import sys; sys.path.insert(0, "<skill>/scripts")
from diagram import *            # board, region, at, comp, edge, render, mermaid, set_theme, ...
```
If Playwright is missing from the Python that runs the scripts, either install it there (`pip install playwright` then `python3 -m playwright install chromium`) or run scripts with `uv run --with playwright python script.py`. Sequence diagrams use Mermaid CLI (`mmdc`). The plan theme bundles its font (Hanken Grotesk). Icon slots take a Lucide name, a cloud key such as `logo-azure` or `aws-rds`, or a `Path` to a local SVG/PNG; the plan theme hides generic Lucide glyphs but keeps provider logos. See [cloud icons](references/icons.md).

## The method (why the plan look reads well)

1. **Title is the claim, subtitle is the evidence.** "Only commits come back from the sandbox", not "Sandbox architecture". If you can't state the claim, you don't know what to draw yet.
2. **Decide the arrows before the boxes.** List the edges, then mark the one or two that carry the claim. Those get the accent; everything else stays ink.
3. **Lay out edge-first with `board()`.** All zones share one grid. Put the two ends of every important arrow in the **same row (or column)** so the arrow is straight, and give the columns where labelled arrows cross between zones a wide gutter (`gutters={k: 90-130}`). Bent crossings between zones are the main thing that makes a diagram look generated.
4. **Regions carry the trust story.** `zone` = an area you control (flat plane), `tone="outside"` = the world you don't (dashed), `tone="white"` = an external provider, `group` = a tier inside a zone, `frame` = an enforcement boundary (dashed outline, label at the bottom), `band` = a horizontal strip such as a control plane.
5. **One accent.** Use `t="key"` (yellow tape under the arrow) or `cls="primary"` on one box, not both, and not on several things. Red (`t="warn"`, `cls="warn"`) is only for failure or blocked paths.
6. **Every arrow says a verb**, in lower case, sitting in a gutter: `uploads`, `injects keys`, `denied`. Labels are placed automatically on the longest clear run outside the boxes; move them with `lt`/`lside` only when the lint asks.
7. **Render with a `target`, read the lint, look at the PNG.** Fix until `✓ lint clean` or every remaining warning is a conscious choice. The lint checks geometry, not meaning: a box in the wrong zone only shows up when you look.

## Workflow

1. **Lock names first when drawing a set.** Write a short glossary of component names and use it verbatim in every diagram, table and paragraph. A figure that says "Kong" while the prose says "APISIX" is the most common credibility killer in proposals.
2. **Pick the pattern** from the table below and open the matching gallery function.
3. **Pick the canvas width from where the image will go** (sizing table below). This decides legibility; decide it before laying out.
4. **Lay out.** For anything with zones and cross-zone arrows use `board()` + `region()` + `at()` (see `layered` and [the API](references/api.md#2b-edge-first-boards)). For single-zone patterns (`ladder`, `bands`, `timeline`, ERD cards) the older `row` / `col` / `grid` + `cell` builders are fine. Give every connector endpoint an `id`. See [node shapes](references/node-shapes.md) for silhouettes.
5. **Add connectors** with `edge(...)` (`fs`/`ts` = from/to side). Within a board, leave `ff`/`tf` unset so overlapping boxes snap to one straight line; set them only to separate two arrows on one side.
6. **Render** with `target=` and the formats you need (default `png`, `svg`, `drawio`; add `pdf` for print).
7. **Look at the PNG** (view it). For crops use PIL `Image.crop`.
8. **For a set**, run `scripts/contact_sheet.py out/*.png -o sheet.png` and check the set looks like one family.
9. **Embed** with `scripts/embed.py` (`fit()` for docx/pptx boxes). Keep the Python sources so diagrams can be regenerated; hand the `.drawio` to people who want to keep editing.

## Choosing a pattern

For C4, read [the C4 reference](references/c4.md) and start from `examples/c4_gallery.py`. Use the title to identify the view and scope, give element types, responsibilities and technologies, label directed relationships, and include a key that explains the actual notation.

| C4 view | Example key |
|---|---|
| System context | `c4_context` |
| Container | `c4_containers` |
| Component | `c4_components` |
| Code | `c4_code` |
| System landscape | `c4_landscape` |
| Dynamic | `c4_dynamic` or `c4_dynamic_sequence` |
| Deployment | `c4_deployment` |

| Diagram | Pattern | Gallery | Notes |
|---|---|---|---|
| Architecture with trust boundaries, sandboxes, control planes | `board()` with `region()`s: outside → DMZ/host → private/sandbox → provider; `group` tiers and `frame` boundaries inside | `layered` | Shared rows keep crossings straight; only the claim's arrow gets `t="key"` |
| Service modules | `svc` + `chip` | `components` | Number the request path on edges ("1", "2") |
| Deployment / infrastructure | `subnet` + `node` with spec pills | `deployment` | Connect subnet→subnet, not VM→VM, to avoid spaghetti |
| Data flow | labelled actors, processes, stores and data transfers | `data_flow` | Name the data that each edge carries |
| Data residency | zones + data stores and controls | `residency` | Show where data stays and what can cross |
| Decision flowchart | `grid` 3 columns: main path centre, branches left/right; `cls="dec"` decisions | `flow` | Yes/No labels on edges; failures `cls="warn"` |
| State machine | `grid` with `cls="term"` terminal states, one emphasised live state | `states` | Give every transition its own exit side/offset |
| Layered checks | `ladder()` | `layers` | Returns `(html, edges)` |
| Event pipeline | `comp` stages with queue and asynchronous edges | `pipeline` | Show buffering and transformation |
| Security / defence in depth | `bands()` | `security` | Mark unknowns as `TBC` rather than inventing products |
| ERD / data model | `entity()` cards on a 4-column `grid` | `erd` | Cardinality on edges ("1 : n"); split >10 entities into domains |
| Sequence diagram | `mermaid()` with `sequenceDiagram` | `sequence` | Mermaid is good at this; use `participant`, never `actor` |
| Roadmap / timeline / Gantt image | `timeline()` | `roadmap` | Generate it from the same data as the project plan |

**Do not** use Mermaid for state diagrams, flowcharts or ERDs destined for documents: its layouts collide labels and it shrinks wide ERDs to unreadable sizes. Hand-lay them with `grid` + `cell` or `board`.

## Sizing: canvas width decides legibility

Printed text size = `css_px × page_width_in × 72 ÷ canvas_width_px`. The lint prints the smallest text in points when you pass `target=`.

| Destination (`target=`) | Content width | Canvas width to use | Minimum printed text |
|---|---|---|---|
| Word portrait (`docx-portrait`) | 7.0 in | **1000** (≤ 1100) | 5.5 pt (aim 6+) |
| Word landscape page (`docx-landscape`) | 9.5 in | 1150–1400 | 5.5 pt |
| Full 16:9 slide (`pptx-full`) | 12.3 × 5.9 in | **1200–1300**, raise fonts, shape ≈ 2.2 : 1 | 11 pt |
| Half slide (`pptx-half`) | 6.0 × 5.9 in | 700–800, raise fonts, roughly square | 11 pt |

For slides, text must be ~2× larger than for documents: use fewer boxes (≤ 10), raise sizes with `add_css(".comp .nm{font-size:22px} .comp .sub{font-size:17px} .elabel{font-size:17px}")`, render with `header=False` when the slide has a title, and **shape the diagram to the slide** (a single row becomes a thin banner; the lint warns `BANNER`). A nearly square diagram cannot be rescued by a landscape page; reduce or split it (the lint warns `TOO TALL`). Details and embedding code: `references/sizing-and-embedding.md`.

## Visual language (plan theme)

- **Planes, not outlines.** Zones are flat concrete planes; deeper planes mean "inside". Dashed outline = outside your control or an enforcement boundary. No drop shadows, no rounded cards, no gradients.
- **Boxes are square with a thin ink stroke.** `cls="key"` fills a box with ink for the component the diagram is about; `cls="primary"` fills it with the accent (counts as the one accent). `actor` is a pill, `ghost` is dashed, `term`/`muted` are grey, `warn` is red text and outline.
- **Line types mean one thing each** (`t=`): `sync` request, `async` queue/job, `egress` leaves your network, `auth` SSO/identity, `data` internal data access, `opt` optional/conditional, `warn` failure or blocked path, `key` the path the claim is about (accent tape). Legend only the types you used.
- Use a cylinder for a database, a bucket for object storage, and separate outlines for queues, streams and caches; keep ordinary services square. Explain silhouettes in the key.
- Name each relationship for the action or data it carries (`publishes ingestion jobs`, `reads document metadata`). The lint cannot judge whether `uses` says enough.
- Around 6–15 boxes per diagram. More than that → split (overview + detail, or by domain).

## Reading the lint

| Warning | Usual fix |
|---|---|
| `BENT CROSSING` | An arrow turns while crossing between zones: put both ends in the same `board` row (or column) |
| `LABEL ON BORDER` | A label straddles a zone edge: widen that gutter (`gutters=` / `row_gutters=`) or shorten the label |
| `ONE ACCENT` | More than one `key` edge or `primary` box: keep the one that carries the claim |
| `LINE THROUGH BOX` | Rearrange so connected boxes are adjacent, or route with `mx`/`my`/`pts` (`["x1","b+24"]` runs below both boxes) |
| `LINE THROUGH LABEL` | An arrow crosses a zone/boundary caption: move the endpoint (`ff`/`tf`), shorten the caption, or move the tag |
| `SHARED LANE` | Two connectors on one line: give one a distinct `mx`/`my` or different `ff`/`tf` |
| `LABEL ON BOX` | `lt=0.3` (slide along), `lside="below"` (other side), shorter text, or a wider gap |
| `CLIPPED` | Text wider than its box: shorten, drop an annotation, or widen the column |
| `OVERFLOW` | Content wider than the canvas: narrow `cols`, smaller gutters, or a wider canvas |
| `LEGIBILITY` / `TOO TALL` | Canvas too wide or too tall for the target: narrow it, split it, or move to a landscape page / full slide |

The full defect catalogue is in `references/pitfalls.md`; read it when a diagram looks wrong and the lint is silent.

## Themes

`plan` is the default: Hanken Grotesk, ink on white, concrete planes, safety-yellow accent, hazard red, and a night palette that the SVG switches to under `prefers-color-scheme: dark`. `set_theme("classic")` restores the earlier look (indigo, Lucide icons, rounded cards, dashed zones); `neutral` is an alias for it. Override colours with `set_theme("plan", accent="#E4002B")`. Keep one theme per document set. Theme keys are listed in [the API](references/api.md#6-legends-and-themes).

## Reference files

- `references/api.md`: every function, parameter and connector option, including `board`/`region`/`at`, outputs and theme keys. Read it when writing anything beyond the gallery.
- `references/node-shapes.md`: choosing outlines, labelling resources, fixed-size layouts.
- `references/c4.md`: scope, notation and review guidance for each C4 view.
- `references/icons.md`: cloud mark keys, product icon sources and local assets.
- `references/sizing-and-embedding.md`: legibility maths, landscape pages in Word, python-docx, docx-js and python-pptx embedding, vector PDF output.
- `references/pitfalls.md`: defects seen in practice and how to fix them, including Mermaid and export limits.
- `examples/gallery.py`: renders every gallery entry and its downloads. `python3 gallery.py --out diagrams flow erd` renders a subset.
