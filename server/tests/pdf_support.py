"""Builds the PDFs that the tests give to Suro."""

import io

from pypdf import PdfReader, PdfWriter


def pdf_from(objects: list[bytes]) -> bytes:
    """A PDF of these objects, numbered from 1. The first one is the catalog."""
    pdf = b"%PDF-1.7\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(pdf)
    pdf += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    pdf += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return pdf + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref,
    )


def pdf_stream(data: bytes, entries: bytes = b"") -> bytes:
    return b"<< %s /Length %d >>\nstream\n%s\nendstream" % (entries, len(data), data)


# The contents of pages that Suro cannot read, or that are empty.
PICTURE = b"q 100 0 0 100 0 0 cm /Im1 Do Q"
DRAWING = b"/Fm1 Do"  # A line, inside a form.
BROKEN = b"BT /F2 12 Tf 20 100 Td (ABCDEFGHIJKLMNOPQRSTUVWXYZ) Tj ET"  # Private-use characters.
EMPTY = b""
# The text "Cells make energy." with a NUL and a lone surrogate after "Cells".
NUL_AND_SURROGATE = (
    b"BT /F1 12 Tf 20 100 Td (Cells) Tj /F3 12 Tf (AB) Tj /F1 12 Tf ( make energy.) Tj ET"
)

# Every page has the same resources, as in many real PDFs, and uses only some of them.
_SHARED = [
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    # A map from A to Z to the private-use characters from U+E000.
    pdf_stream(
        b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Broken def "
        b"1 begincodespacerange <00> <FF> endcodespacerange 1 beginbfrange <41> <5A> <E000> "
        b"endbfrange endcmap CMapName currentdict /CMap defineresource pop end end"
    ),
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 4 0 R >>",
    pdf_stream(
        b"PICTURE",
        b"/Type /XObject /Subtype /Image /Width 7 /Height 1 /ColorSpace /DeviceGray "
        b"/BitsPerComponent 8",
    ),
    pdf_stream(b"0 0 m 100 100 l S", b"/Type /XObject /Subtype /Form /BBox [0 0 200 200]"),
    # A map from A to NUL, and from B to a lone surrogate.
    pdf_stream(
        b"1 begincodespacerange <00> <FF> endcodespacerange "
        b"2 beginbfchar <41> <0000> <42> <D800> endbfchar"
    ),
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 8 0 R >>",
    b"<< /Font << /F1 3 0 R /F2 5 0 R /F3 9 0 R >> /XObject << /Im1 6 0 R /Fm1 7 0 R >> >>",
]


def text_page(text: str) -> bytes:
    """The contents of a page that writes this ASCII text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return b"BT /F1 12 Tf 20 100 Td (%s) Tj ET" % escaped.encode("ascii")


def make_pdf(
    pages: int | list[str | bytes] = 3, *, algorithm: str | None = None, user_password: str = ""
) -> bytes:
    """A PDF of pages of 200 x 200 points. A page is a text, or the contents of a page."""
    if isinstance(pages, int):
        pages = [f"Page {n} says that cells make energy from food." for n in range(1, pages + 1)]
    first_page = 3 + len(_SHARED)
    kids = b" ".join(b"%d 0 R" % (first_page + 2 * n) for n in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(pages)),
        *_SHARED,
    ]
    for page in pages:
        contents = text_page(page) if isinstance(page, str) else page
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources 10 0 R "
            b"/Contents %d 0 R >>" % (len(objects) + 2)
        )
        objects.append(pdf_stream(contents))
    pdf = pdf_from(objects)
    if not algorithm:
        return pdf
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf)))
    writer.encrypt(user_password=user_password, owner_password="owner", algorithm=algorithm)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()
