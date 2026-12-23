"""The sample form: one itemized claim sheet with a drawn table and checkboxes, the same file for everyone.

generate_data.py calls build_samples() before the media pack. The claim packs in documents/claims/ list their items as
lines of text; this page prints them in a ruled table and has boxes to check, for Lesson 9.5's layout run. It is a
sample, not a claim: it names no traveler, booking or claim, and no table of the data mentions it.

Like every Nexa Air PDF it is written uncompressed in reportlab's invariant mode with the standard Helvetica font, so
it is identical on every computer.
"""
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

SHEET = "itemized-claim-sheet.pdf"
ITEMS = (("Suitcase repair, wheel", 1, 65), ("Suitcase repair, handle", 1, 55), ("Garment bag", 1, 90),
         ("Shirt", 2, 35))                                    # item, quantity, price of one in US dollars
KINDS = (("Damaged", True), ("Delayed", False), ("Pilfered", False), ("Lost", False))      # kind of claim, checked?
RECEIPTS = (("Yes", True), ("No", False))                                                  # receipts attached, checked?

GRAPHITE = (0x2E / 255, 0x34 / 255, 0x40 / 255)
COPPER = (0xC8 / 255, 0x74 / 255, 0x3A / 255)
LEFT, RIGHT = 54, letter[0] - 54
COLUMNS = (LEFT, 300, 380, 465, RIGHT)                        # the table's vertical lines
ROW = 28                                                      # the height of a table row, in points


def usd(amount):
    return f"${amount:,.2f}"


def table_rows():
    """The table as printed: a header row, one row per item, and the total."""
    rows = [("Item", "Quantity", "Price", "Amount")]
    rows += [(item, str(n), usd(price), usd(n * price)) for item, n, price in ITEMS]
    return rows + [("Total", "", "", usd(sum(n * price for _, n, price in ITEMS)))]


def _table(c, top, rows):
    bottom = top - ROW * len(rows)
    c.setFillGray(0.92)
    c.rect(LEFT, top - ROW, RIGHT - LEFT, ROW, stroke=0, fill=1)
    c.setFillColorRGB(*GRAPHITE)
    c.setLineWidth(1)
    for i in range(len(rows) + 1):
        c.line(LEFT, top - ROW * i, RIGHT, top - ROW * i)
    for x in COLUMNS:
        c.line(x, top, x, bottom)
    for i, row in enumerate(rows):
        y = top - ROW * i - 18
        c.setFont("Helvetica-Bold" if i in (0, len(rows) - 1) else "Helvetica", 11)
        c.drawString(COLUMNS[0] + 8, y, row[0])
        for right_line, text in zip(COLUMNS[2:], row[1:]):
            c.drawRightString(right_line - 8, y, text)
    return bottom


def _boxes(c, y, choices):
    """One row of checkboxes, each with its label; a checked box holds a cross."""
    for i, (label, ticked) in enumerate(choices):
        x = LEFT + 110 * i
        c.setLineWidth(1.2)
        c.rect(x, y - 2, 13, 13)
        if ticked:
            c.setLineWidth(1.8)
            c.line(x + 2.5, y + 0.5, x + 10.5, y + 8.5)
            c.line(x + 2.5, y + 8.5, x + 10.5, y + 0.5)
        c.setFont("Helvetica", 11)
        c.drawString(x + 20, y, label)


def _heading(c, y, text):
    c.setFont("Helvetica-Bold", 13)
    c.drawString(LEFT, y, text)


def build_samples(data_dir):
    """Write <data_dir>/samples/itemized-claim-sheet.pdf, one letter page, and return its path."""
    path = Path(data_dir) / "samples" / SHEET
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=letter, invariant=1, pageCompression=0)
    c.setTitle("Itemized Claim Sheet (sample form)")
    c.setAuthor("Nexa Air")
    c.setFillColorRGB(*GRAPHITE)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(LEFT, 742, "nexa air")
    c.setStrokeColorRGB(*COPPER)
    c.setLineWidth(1.5)
    c.line(LEFT, 734, RIGHT, 734)
    c.setStrokeColorRGB(*GRAPHITE)

    c.setFont("Helvetica-Bold", 22)
    c.drawString(LEFT, 692, "Itemized Claim Sheet")
    c.setFont("Helvetica-Bold", 12)
    c.setFillColorRGB(*COPPER)
    c.drawString(LEFT, 670, "SAMPLE FORM, NOT A CLAIM")
    c.setFillColorRGB(*GRAPHITE)

    _heading(c, 624, "Kind of claim")
    _boxes(c, 598, KINDS)
    _heading(c, 552, "Items claimed")
    c.setFont("Helvetica", 11)
    c.drawString(LEFT, 534, "One row for each item. Prices and amounts are in US dollars.")
    bottom = _table(c, 518, table_rows())
    _heading(c, bottom - 42, "Receipts attached")
    _boxes(c, bottom - 68, RECEIPTS)
    c.showPage()
    c.save()
    return path
