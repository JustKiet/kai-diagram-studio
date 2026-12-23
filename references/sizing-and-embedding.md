# Sizing and embedding

1 Legibility maths · 2 Choosing canvas width · 3 Word (python-docx, docx-js, landscape pages) · 4 PowerPoint (python-pptx) · 5 PDF / markdown / HTML

## 1 Legibility maths

A diagram is designed in CSS pixels on a canvas `W` px wide and then scaled to fit a page or slide `P` inches wide:

```
printed_pt = css_px × P × 72 ÷ W
```

The library's smallest text is ~11.5 px (tags, connector labels, ERD badges); component names are 14 px, subtitles 12.5 px.

| Canvas W | On 7.0 in (Word portrait) | On 9.5 in (Word landscape) | On 12.3 in (full slide) |
|---|---|---|---|
| 1000 | 11.5 px → 5.8 pt; names 7.1 pt | 7.9 pt | 10.2 pt |
| 1150 | 5.0 pt | 6.8 pt | 8.9 pt |
| 1400 | 4.1 pt | 5.6 pt | 7.3 pt |

Word body text is 10–11 pt; diagram text at 6–7 pt reads comfortably in print, 5.5 pt is the floor. Slides are viewed from a distance: aim for ≥ 11 pt, which means **bigger fonts, not just a narrower canvas** (see section 4).

**Height matters too.** A figure also has to fit the page height (≈ 8.9 in on a portrait page after caption, ≈ 6.3 in on landscape, ≈ 5.9 in under a slide title). A nearly square diagram is limited by height on landscape pages and by width on portrait pages — a landscape page does not help it. Reduce content or split it.

`render(..., target="docx-portrait")` prints the smallest text in points and `height_in`, the height it will occupy at full width.

## 2 Choosing canvas width

- Word portrait: **1000 px**. Up to 1100 if content demands, accepting ~5.3 pt small text.
- Word landscape page: 1150–1400 px, with the aspect ratio wider than ~1.5 : 1.
- Full slide: **1200–1300 px** with fonts raised via `add_css` (names 22 px, subs 17 px, labels 17 px): 17 px at 1250 px ≈ 12 pt on a 12.3 in slide. Shape it to the content box (≈ 2.2 : 1, e.g. 1250 × 570) — two rows or stacked zones, not one long row.
- Mermaid sequence diagrams: 1000–1150 px; they grow vertically, so give them a full portrait page.

## 3 Word

Fit helper:
```python
sys.path.insert(0, "<skill>/scripts"); from embed import fit, add_to_docx, px_for_docxjs
fit("out/arch.png", "docx-portrait")        # -> (width_in, height_in) within 7.0 × 8.9 in
```

**python-docx**
```python
from docx import Document
doc = Document()
add_to_docx(doc, "out/arch.png", "docx-portrait", caption="Figure 1 — High-level architecture")
```

**docx-js (Node)** — `ImageRun` wants pixels at 96 dpi:
```js
const { width, height } = /* from python: px_for_docxjs(png, "docx-portrait") */ { width: 672, height: 520 };
new Paragraph({ alignment: AlignmentType.CENTER, children: [ new ImageRun({ type: "png", data: fs.readFileSync(png),
  transformation: { width, height }, altText: { title, description: title, name: "fig" } }) ] });
```
Compute the box in JS directly: portrait content 10080 DXA = 672 px wide; landscape 13680 DXA = 912 px; available height ≈ 880 px portrait, ≈ 610 px landscape. Scale = `min(maxW / pngW, maxH / pngH)`.

For a landscape figure in a portrait document, start a new section on the next page, set its orientation and page dimensions to landscape, and fit the image to that section's margins. Start another portrait section for any text that follows.

Numbering figures: generate the figure list in reading order (build section 1 before section 3) and avoid hard-coding "Figure 7" in prose unless you verify it after the build.

## 4 PowerPoint

**python-pptx**
```python
from pptx import Presentation
from pptx.util import Inches
from embed import add_to_pptx
prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
s = prs.slides.add_slide(prs.slide_layouts[6])
add_to_pptx(s, "out/arch.png", box=(0.5, 1.3, 12.3, 5.9))   # centred inside the box, aspect kept
```
Slide-ready diagrams:
```python
add_css(".comp .nm{font-size:22px} .comp .sub{font-size:17px} .elabel{font-size:17px} .zone .zl,.grp .gl{font-size:18px}")
render("arch_slide", "", "", body, edges, width=1250, header=False, target="pptx-full")   # warns BANNER / LEGIBILITY if mis-shaped
```
Drop the diagram's own header (`header=False`) when the slide has a title. Keep ≤ 10 boxes on a slide; split a document diagram into two slides rather than shrinking it.

## 5 PDF, markdown, HTML

- `render(..., formats=("png", "pdf"))` also writes a **vector PDF** of the canvas — ideal for print or for LaTeX.
- Markdown / HTML: reference the PNG; it is 2× resolution, so set `width` to half its pixel width for crisp display.
- Open the HTML source in `out/src/` in a browser to debug layout. If you specify a custom `font_file`, the HTML references that local file.
