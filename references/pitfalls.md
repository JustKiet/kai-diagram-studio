# Pitfalls and fixes

Every entry here happened in real use. The lint catches the geometric ones; the rest need your eyes.

## Layout and routing

| Symptom | Cause | Fix |
|---|---|---|
| A connector runs through an unrelated box | Connected boxes aren't adjacent; the router takes the direct orthogonal path | Rearrange lanes so talking boxes are neighbours. Otherwise `mx`/`my`, or `pts=[["x1","b+24"],["x2","b+24"]]` to go underneath |
| Two connectors merge into one line | Both use the default midpoint lane in the same gap | Give each a distinct `mx` (or `my`), ~15 px apart; or separate their anchors with `ff`/`tf` |
| Crossed lines between two tiers | Order of boxes in one tier doesn't match the tier it connects to | Reorder the lower tier so each box sits under the one that uses it |
| Label hides the arrowhead / sits on a box | Short gap; label centred on the path | `ly=-14` to lift it above, `lt=0.3` to slide it, shorten it, or widen the gap |
| Several transitions leave a state from the same point, labels stacked | Same side and default anchor | Different sides (`fs="right"` vs `"bottom"`) or `ff=0.25` / `ff=0.75`; labels on the horizontal run with `lt` |
| Content clipped at the right edge | Fixed widths add up to more than the canvas | Reduce widths, use `flex:1`, or `grid` (its `minmax(0,1fr)` columns can't overflow) |
| Text cut inside ERD cards | A key-column annotation widens the column; `overflow:hidden` on the card | Drop the annotation (explain it in a note), shorten type names (`vector` not `vector(1024)`), or widen canvas |
| Lines drawn in the wrong place entirely | Layout depended on a CSS class that isn't defined (e.g. a div with class `grid` but no `display:grid`) | Use `grid()` (it sets `display:grid` inline); check any custom class is registered with `add_css` |
| A component is outside the zone it runs in | Laid out in a separate column for convenience | Put it inside the zone; on residency/boundary diagrams this is a factual error, not a style issue |
| Big empty areas | A tall column next to short ones | Balance columns, move a note or legend into the gap, or let a component span rows (`cell(..., rspan=2)`) |
| An arrow between zones has a dog-leg (`BENT CROSSING`) | Each zone was laid out on its own, so the two ends sit at different heights | Use one `board()` for all zones and put both ends in the same row; for an unavoidable change of row, make the crossing vertical (same column) instead |
| A label sits half on a zone edge (`LABEL ON BORDER`) | The gutter between the zones is narrower than the label | `gutters={k: 110}` for that column gap (or `row_gutters`), or a shorter verb |
| An arrow strikes through a zone or boundary caption (`LINE THROUGH LABEL`) | A top-down arrow enters a region right where its label and caption sit | Move both ends with the same `ff`/`tf` past the caption, shorten the caption, or move the `tag` to the other side |
| Two arrows between the same pair look like one | Snap puts both on the shared line | Give them explicit `ff=tf=0.3` and `ff=tf=0.7` (upload / commits back), which also turns off the snap |
| A row of boxes is uneven inside a region that spans rows | `valign` defaults to `center` | `at(..., rspan=4, valign="stretch")` with `style="height:100%"` on the box for a tall box such as a proxy |
| A key label disappears in the dark SVG | The label colour is the colour drawn on the accent | Use theme roles (`T["ink"]`) for label colours, never `on_accent` |

## Content and consistency

- **Names drift between diagrams and prose.** Lock a glossary first; regenerate diagrams when a name changes. Never edit a PNG by hand.
- **Legend misused.** A "HTTPS request/response" legend on a process flowchart is wrong — process steps aren't network calls. Omit the legend for process flows.
- **Every arrow type in the legend should appear in the diagram**, and vice versa.
- **Inventing specifics.** When a detail isn't decided (secrets store, encryption standard), write "TBC" in the box rather than naming a product.
- **Too many boxes.** Above ~15, split (by domain, by tier, or overview + detail).
- **Accent everywhere.** Yellow on a badge, a milestone and the key arrow means the reader can't tell what matters. The plan theme keeps badges and milestones ink and the lint warns `ONE ACCENT`; spend the accent on the one path or box the title is about.
- **A title that only names the diagram.** "Sandbox architecture" tells the reader nothing; "Only commits come back from the sandbox" tells them what to check.

## Icons and fonts

- Unknown icon name → a square appears and the library prints a hint; use `find_icons("keyword")`.
- If you ever inline raw SVG files, never regex-replace `width=` without guarding against `stroke-width=` — it turns icons into filled squares. (The bundled `icon()` builds SVG from geometry and avoids this.)
- Fonts: the theme's `font_file` is loaded with `@font-face`; if it isn't found the browser falls back silently and text metrics change. `--doctor` shows the font path.

## SVG and draw.io exports

- **CSS-only effects don't export.** Box shadows, gradients and pseudo-element decorations (`::before`/`::after`) are not part of the snapshot; plain fills, borders, rotation and `text-transform` are.
- **Custom colours outside the theme don't switch in dark mode.** Only theme roles (`--ink`, `--plane`, ...) are mapped to the night palette; a hard-coded `#3366FF` stays the same in both modes. Use the CSS variables in `add_css`.
- **draw.io shows a fallback font** until it can reach Google Fonts; the layout is computed for Hanken Grotesk, so offline it can look slightly wider. Install the font locally for offline editing.
- **Mermaid parts export as one picture.** A Mermaid sequence inside a diagram becomes an embedded image in draw.io rather than editable shapes.
- To check a `.drawio` without opening the app, run it through draw.io's own XML repair and normalisation (from `@drawio/mcp`): a clean export needs no repairs and no changed cells.

## Mermaid

- **Use it for sequence diagrams only.** State diagrams: labels collide with edges and aliased states (`S: Label with spaces`) can render empty. Flowcharts: too tall or too wide for a page. ERDs: fitted to page width they shrink to ~3–4 pt text.
- `actor X` renders its label white-on-white with the dark theme → use `participant X as Label`.
- Global font-weight overrides on Mermaid SVG make text wider than Mermaid measured → clipped labels in boxed layouts. The library applies weight tweaks to sequence diagrams only.
- If `mmdc` can't find Chrome, the library writes a puppeteer config with the detected `executablePath`; `--doctor` shows which binary it found.

## Documents

- **Figure numbers in prose go stale** when sections are generated out of order. Build in reading order and verify references after the build.
- **docx-js bookmarks** all get `w:id="1"`; renumber them after saving (see sizing reference) to avoid Word's repair prompt.
- **Near-square diagrams** don't benefit from landscape pages; they're height-limited there. Split or simplify instead.
