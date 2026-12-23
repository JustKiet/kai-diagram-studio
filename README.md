# kai-diagram-studio

The `diagram-studio` agent skill. It turns a Python spec into technical diagrams for documents, slides and architecture reviews, exported as PNG, as an SVG that follows the reader's light or dark setting, as an editable draw.io file, and as vector PDF.

The default look is the "plan" theme: flat zone planes, square ink boxes, one yellow accent and verb labels in the gaps between zones. `set_theme("classic")` gives the earlier indigo look. [`SKILL.md`](SKILL.md) describes the method and the workflow.

## Draw manually in draw.io

Save [Diagram-Studio-Plan.xml](assets/Diagram-Studio-Plan.xml) locally. In draw.io, choose **File → Open Library from → Device** and select the XML file. Drag shapes from the sidebar and double-click labels to edit them. Keep the file to reopen the library on another device.

Start with a zone, drop services into it, then drag an arrow’s endpoints onto the shapes. The **key arrow** highlights its label. For the full yellow stripe, drag in **Highlighted flow** and edit the two connected nodes. If the font looks different offline, install [Hanken Grotesk](assets/fonts/HankenGrotesk.ttf).

Run `python scripts/drawio_library.py` to rebuild the library after changing Plan styles. The generator uses the Python standard library and the local diagram modules.

## Layout

| Path | What it is |
|---|---|
| `SKILL.md` | Skill entry point: method, workflow, pattern table, lint guide |
| `scripts/diagram.py` | Engine: layout builders (`board`, `region`, `at`, `comp`, ...), connector routing, lint, `render()` |
| `scripts/ds_export.py` | SVG (light/dark) and draw.io exporters, both built from one snapshot of the rendered page |
| `scripts/c4.py`, `node_shapes.py`, `embed.py`, `contact_sheet.py` | C4 notation, resource silhouettes, Word/PowerPoint embedding, contact sheets |
| `references/` | API reference, C4, icons, node shapes, sizing and embedding, pitfalls |
| `examples/gallery.py`, `c4_gallery.py` | One runnable example per diagram type |
| `examples/gallery/` | Pre-rendered gallery (`index.html`) with PNG, PDF, SVG and draw.io downloads |
| `assets/` | Hanken Grotesk font (OFL), Lucide icons, cloud marks (see `LICENSES.md`) |
| `lab/` | Benchmark: `anatomy.py` rebuilds the hand-drawn reference in `lab/reference/` with the engine. `before/` holds the classic layered example; `after/` holds the benchmark output |

## Use it as a skill

Agents load skills from `~/.agents/skills/<name>/`. This folder is a copy of `~/.agents/skills/diagram-studio`, taken on 2026-12-05. To make this folder the live copy, replace that directory with a symlink:

```bash
mv ~/.agents/skills/diagram-studio ~/.agents/skills/diagram-studio.bak
ln -s ~/Coding/kai-diagram-studio ~/.agents/skills/diagram-studio
```

## Quick start

Chromium runs through Playwright. If your Python doesn't have it, use `uv run --with playwright`:

```bash
uv run --with playwright python examples/gallery.py --list
uv run --with playwright python examples/gallery.py --out diagrams layered          # one example, all formats
uv run --with playwright python examples/gallery.py --out diagrams --theme classic  # whole gallery, old look
uv run --with playwright python lab/anatomy.py                                      # benchmark into lab/after
uv run --with playwright python lab/svgshot.py lab/after/sandbox_anatomy.svg        # screenshot an SVG, light and dark
```

## Known gaps

- `sequence` and `c4_dynamic_sequence` need the Mermaid CLI (`npm install -g @mermaid-js/mermaid-cli`). Without it the gallery skips them and keeps their previous (classic) renders.
- Each SVG embeds the full 132 KB font, so the pre-rendered gallery is about 11 MB. Subsetting the font would shrink it.
- The `.drawio` files were checked with draw.io's own XML repair and normalisation (from `@drawio/mcp`), not opened in the draw.io app.
