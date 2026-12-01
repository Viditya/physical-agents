"""Create the printable KALKI board map and full-scale marker pages."""
from pathlib import Path
import sys
from reportlab.lib.colors import black, white, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kalki-field"))
from field_board import REF, REF_SIZE, TARGET_ID, TARGET_SIZE, make_tag

OUT = Path(__file__).resolve().parent.parent / "KALKI_Hardware_Handoff_and_Markers.pdf"
W, H = A4


def text(c, x, y, value, size=10, bold=False):
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    c.setFillColor(black)
    c.drawString(x, y, value)


def marker(c, marker_id, side_mm, x, y):
    pixels = make_tag(marker_id, 600)
    cell = side_mm * mm / 6
    c.setFillColor(white)
    c.rect(x, y, side_mm * mm, side_mm * mm, fill=1, stroke=0)
    c.setFillColor(black)
    for row in range(6):
        for col in range(6):
            tile = pixels[row * 100:(row + 1) * 100, col * 100:(col + 1) * 100]
            if tile.mean() < 128:
                c.rect(x + col * cell, y + (5 - row) * cell, cell, cell, fill=1, stroke=0)
    c.setDash(1, 2)
    c.setStrokeColor(HexColor("#707070"))
    c.rect(x - 12 * mm, y - 12 * mm, side_mm * mm + 24 * mm, side_mm * mm + 24 * mm, fill=0, stroke=1)
    c.setDash()
    c.setStrokeColor(black)
    c.setLineWidth(.6)
    c.line(x, y + side_mm * mm + 14 * mm, x + 13 * mm, y + side_mm * mm + 14 * mm)
    c.line(x + 13 * mm, y + side_mm * mm + 14 * mm, x + 9 * mm, y + side_mm * mm + 17 * mm)
    c.line(x + 13 * mm, y + side_mm * mm + 14 * mm, x + 9 * mm, y + side_mm * mm + 11 * mm)
    text(c, x, y - 18 * mm, f"ID {marker_id}  |  black square {side_mm} mm", 12, True)
    text(c, x, y - 25 * mm, "Print at Actual Size / 100%. Do not fit to page.", 9)
    # calibration ruler
    rx, ry = x, y - 39 * mm
    c.setStrokeColor(black)
    c.setLineWidth(1)
    c.line(rx, ry, rx + 50 * mm, ry)
    for i in range(0, 51, 10):
        c.line(rx + i * mm, ry, rx + i * mm, ry + (4 if i % 10 == 0 else 2) * mm)
        if i % 10 == 0:
            text(c, rx + i * mm - 1.5 * mm, ry - 5 * mm, str(i), 7)
    text(c, rx + 55 * mm, ry - 2 * mm, "mm", 8)


def page_map(c):
    text(c, 22 * mm, H - 25 * mm, "KALKI camera inspection board", 20, True)
    text(c, 22 * mm, H - 35 * mm, "Assembly map and physical acceptance instructions", 11)
    text(c, 22 * mm, H - 50 * mm, "Board plane is 1000 mm × 1000 mm. Coordinates are marker-center millimetres", 10)
    text(c, 22 * mm, H - 57 * mm, "from the upper-left corner. This page is a diagram, not a scale template.", 10)
    bx, by, bs = 24 * mm, 112 * mm, 120 * mm
    c.setStrokeColor(black); c.setLineWidth(1); c.rect(bx, by, bs, bs, fill=0, stroke=1)
    def pt(x, y): return bx + x / 1000 * bs, by + (1000 - y) / 1000 * bs
    for mid, (x, y) in REF.items():
        px, py = pt(x, y); c.setFillColor(black); c.rect(px - 5 * mm, py - 5 * mm, 10 * mm, 10 * mm, fill=1, stroke=0)
        text(c, px + 7 * mm, py - 2 * mm, f"ref {mid} ({x},{y})", 8)
    c.setFillColor(HexColor("#E4F0FF")); c.rect(*pt(250, 750), 500 / 1000 * bs, 500 / 1000 * bs, fill=1, stroke=0)
    c.setFillColor(HexColor("#FFD9D9")); c.rect(*pt(760, 440), 150 / 1000 * bs, 150 / 1000 * bs, fill=1, stroke=0)
    c.setStrokeColor(HexColor("#3266AA")); c.rect(*pt(250, 750), 500 / 1000 * bs, 500 / 1000 * bs, fill=0, stroke=1)
    c.setStrokeColor(HexColor("#B03030")); c.rect(*pt(760, 440), 150 / 1000 * bs, 150 / 1000 * bs, fill=0, stroke=1)
    text(c, bx, by - 8 * mm, "Upper-left origin", 8)
    text(c, bx + 44 * mm, by + 56 * mm, "workspace", 9, True)
    text(c, bx + 84 * mm, by + 56 * mm, "restricted", 9, True)
    text(c, 22 * mm, 82 * mm, "Mounting", 12, True)
    mount = [
        "1. Print pages 2–6 at 100% and verify each ruler reads 50 mm.",
        "2. Keep the dotted quiet margin and orientation arrow.",
        "3. Mount refs 0–3 coplanar at the four listed centers.",
        "4. Attach ID 7 to the test object, coplanar with the board.",
        "5. Rigidly mount a rectified camera with the whole plane visible.",
    ]
    for i, s in enumerate(mount): text(c, 22 * mm, 74 * mm - i * 6 * mm, s, 8.5)
    text(c, 22 * mm, 39 * mm, "Physical acceptance", 12, True)
    accept = [
        "Valid clear target → three frames RECORD_EVIDENCE.",
        "Restricted, removed target, removed reference → HOLD with the reason.",
        "Stop camera for ≥1.25 s → CAMERA_TIMEOUT. Keep motion disabled.",
    ]
    for i, s in enumerate(accept): text(c, 22 * mm, 32 * mm - i * 5.5 * mm, s, 8.5)
    text(c, 22 * mm, 12 * mm, "Software boundary: /camera/image_rect_color → /kalki/inspection/evidence", 8, True)


c = Canvas(str(OUT), pagesize=A4)
page_map(c); c.showPage()
for marker_id, side, label in [(0, REF_SIZE, "Reference marker 0"), (1, REF_SIZE, "Reference marker 1"), (2, REF_SIZE, "Reference marker 2"), (3, REF_SIZE, "Reference marker 3"), (TARGET_ID, TARGET_SIZE, "Target marker 7")]:
    text(c, 22 * mm, H - 25 * mm, label, 18, True)
    text(c, 22 * mm, H - 35 * mm, "Keep the entire dotted quiet margin and the top orientation arrow.", 10)
    marker(c, marker_id, side, 65 * mm, 115 * mm)
    c.showPage()
c.save()
print(OUT)
