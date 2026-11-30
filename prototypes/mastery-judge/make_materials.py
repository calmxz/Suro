"""PROTOTYPE. Cut the two test materials out of the OpenStax textbook PDF.

Usage: python make_materials.py <path to Economics2e PDF>
"""
import pathlib
import sys

from pypdf import PdfReader, PdfWriter

HERE = pathlib.Path(__file__).parent
RANGES = {"short": (56, 61), "long": (55, 100)}  # PDF page numbers, inclusive

reader = PdfReader(sys.argv[1])
for name, (first, last) in RANGES.items():
    writer = PdfWriter()
    for i in range(first - 1, last):
        writer.add_page(reader.pages[i])
    out = HERE / "materials" / (name + ".pdf")
    with open(out, "wb") as f:
        writer.write(f)
    print("[OK]", out.name, last - first + 1, "pages", out.stat().st_size // 1024, "KB")
