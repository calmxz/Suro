"""A JPEG with only the parts that draw its picture, so that no hidden data leaves the server."""

import re

END, SCAN = 0xD9, 0xDA
# The tables, the frame, and the scans. Each other block is dropped, also one that nobody knows.
DRAWING = {*range(0xC0, 0xD0), SCAN, 0xDB, 0xDC, 0xDD}
# These two blocks say how to read the colors. Each has a fixed size, with no room for more.
COLOR_BLOCKS = {0xE0: (b"JFIF\0", 16), 0xEE: (b"Adobe", 14)}
# In the data of a scan, a zero or the number of a restart follows each FF that is no marker.
MARKER = re.compile(rb"\xff[^\x00\xd0-\xd7\xff]")


def bare_jpeg(jpeg: bytes) -> bytes:
    """The JPEG without its hidden data. The data of the picture stays byte for byte.

    It raises ValueError for a JPEG that it does not understand.
    """
    kept = [jpeg[:2]]
    at = 2
    while jpeg[at : at + 1] == b"\xff":
        # A marker can have more than one FF before it.
        while jpeg[at + 1 : at + 2] == b"\xff":
            at += 1
        marker = int.from_bytes(jpeg[at + 1 : at + 2])
        if marker == END:
            return b"".join([*kept, jpeg[at : at + 2]])
        size = int.from_bytes(jpeg[at + 2 : at + 4])
        if size < 2:
            break
        end = at + 2 + size
        if marker == SCAN:
            following = MARKER.search(jpeg, end)
            if following is None:
                break
            end = following.start()
        name, fixed_size = COLOR_BLOCKS.get(marker, (b"", 0))
        if marker in DRAWING or (size == fixed_size and jpeg.startswith(name, at + 4)):
            kept.append(jpeg[at:end])
        at = end
    raise ValueError("This JPEG has a part that is not a block, or no end.")
