"""Size and place rendered diagrams in Word and PowerPoint.

    from embed import fit, add_to_pptx, add_to_docx
    w_in, h_in = fit("out/arch.png", "docx-portrait")          # inches that fit the box, aspect kept
    add_to_pptx(prs.slides[0], "out/arch.png", box=(0.5, 1.2, 12.3, 5.8))   # left, top, width, height (in)
    add_to_docx(document, "out/arch.png", "docx-portrait")      # python-docx
For docx-js (Node), use px_for_docxjs(png, target) -> {width, height} in pixels for ImageRun.transformation.
"""
import struct

# usable content boxes in inches (width, height) — typical margins
BOXES = {
    "docx-portrait": (7.0, 8.9),    # Letter/A4 portrait, ~0.75in side margins, room for a caption
    "docx-landscape": (9.5, 6.3),
    "a4-portrait": (6.7, 9.3),
    "pptx-full": (12.3, 5.9),       # 16:9 slide under a title bar
    "pptx-half": (6.0, 5.9),        # one column of a two-column slide
    "pptx-blank": (13.33, 7.5),     # entire 16:9 slide, no title
}


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    w, h = struct.unpack(">II", head[16:24])
    return w, h


def fit(path, box="docx-portrait"):
    """Largest (width_in, height_in) that fits the box while keeping aspect ratio."""
    bw, bh = BOXES[box] if isinstance(box, str) else box
    w, h = png_size(path)
    s = min(bw / w, bh / h)
    return round(w * s, 3), round(h * s, 3)


def px_for_docxjs(path, box="docx-portrait", dpi=96):
    w_in, h_in = fit(path, box)
    return {"width": int(w_in * dpi), "height": int(h_in * dpi)}


def add_to_docx(document, path, box="docx-portrait", caption=None):
    """python-docx: append a centred picture (and optional italic caption)."""
    from docx.shared import Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    w_in, _ = fit(path, box)
    document.add_picture(path, width=Inches(w_in))
    document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if caption:
        p = document.add_paragraph()
        r = p.add_run(caption)
        r.italic = True
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return w_in


def add_to_pptx(slide, path, box=(0.5, 1.3, 12.3, 5.9)):
    """python-pptx: place a picture centred inside box=(left, top, width, height) in inches."""
    from pptx.util import Inches
    left, top, bw, bh = box
    w_in, h_in = fit(path, (bw, bh))
    return slide.shapes.add_picture(path, Inches(left + (bw - w_in) / 2), Inches(top + (bh - h_in) / 2),
                                    Inches(w_in), Inches(h_in))


def printed_pt(css_px, canvas_width_px, box="docx-portrait"):
    """Printed size in pt of text that is css_px in a diagram whose canvas is canvas_width_px wide."""
    bw = BOXES[box][0] if isinstance(box, str) else box[0]
    return css_px * bw * 72 / canvas_width_px


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        for b in ("docx-portrait", "docx-landscape", "pptx-full"):
            print(p, b, fit(p, b))
