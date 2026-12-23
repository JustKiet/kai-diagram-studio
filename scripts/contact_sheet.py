"""Tile many PNGs into one image for a single visual QA pass.
    python contact_sheet.py diagrams_out/*.png -o sheet.png [--cols 4] [--thumb 520]"""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("files", nargs="+"); ap.add_argument("-o", "--out", default="contact_sheet.png")
ap.add_argument("--cols", type=int, default=4); ap.add_argument("--thumb", type=int, default=520)
a = ap.parse_args()
ims = []
for f in a.files:
    im = Image.open(f).convert("RGB"); im.thumbnail((a.thumb, a.thumb)); ims.append((Path(f).stem, im))
cw, ch = a.thumb + 20, a.thumb + 50
rows = (len(ims) + a.cols - 1) // a.cols
S = Image.new("RGB", (a.cols * cw, rows * ch), "white"); d = ImageDraw.Draw(S)
for i, (n, im) in enumerate(ims):
    x, y = (i % a.cols) * cw + 10, (i // a.cols) * ch + 10
    d.text((x, y), n, fill="#111827")
    S.paste(im, (x, y + 20))
S.save(a.out); print(a.out, S.size)
