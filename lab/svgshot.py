"""Screenshot an exported SVG in Chromium, light and dark (prefers-color-scheme)."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from diagram import _chromium

with sync_playwright() as p:
  b = p.chromium.launch(executable_path=_chromium())
  for svg in [Path(a).resolve() for a in sys.argv[1:]]:
    for scheme in ("light", "dark"):
        pg = b.new_page(color_scheme=scheme, device_scale_factor=1)
        pg.goto(svg.as_uri())
        pg.wait_for_timeout(400)
        out = svg.with_name(svg.stem + f".svg-{scheme}.png")
        pg.locator("svg").first.screenshot(path=str(out))
        print(out)
  b.close()
