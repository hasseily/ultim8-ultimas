"""Pack the HGR menu header and import the Ultima II bitmap font."""

from itertools import groupby
from pathlib import Path

from PIL import Image


ASSETS = Path(__file__).resolve().parents[1] / "assets"
FALLBACK_FONT = ASSETS / "menu-font.txt"
MENU_HEADER = ASSETS / "menu-header.png"


def load_fallback_font():
    lines = (line.partition("#")[0].strip()
             for line in FALLBACK_FONT.read_text(encoding="ascii").splitlines())
    glyphs = [bytes.fromhex(line) for line in lines if line]
    if len(glyphs) != 95 or any(len(glyph) != 8 or max(glyph) > 0x7F for glyph in glyphs):
        raise ValueError(f"Expected 95 7-by-8 ASCII glyphs in {FALLBACK_FONT}")
    return b"".join(glyphs)


def load_ultima2_font(source):
    htxt = source.read_bytes()
    if len(htxt) != 256 * 8:
        raise ValueError(f"Expected 256 8-byte glyphs in Ultima II's {source}")
    # HTXT assigns printable ASCII to high-bit codes. Clear the HGR phase bit.
    font = bytearray(row & 0x7F for row in htxt[0xA0 * 8 : 0xFF * 8])
    fallback = load_fallback_font()
    # The game uses these ASCII positions for screen symbols or leaves them blank.
    for char in "@\\^_`{|}~":
        offset = (ord(char) - 32) * 8
        font[offset : offset + 8] = fallback[offset : offset + 8]
    return font


def pack_header():
    packed = bytearray()
    with Image.open(MENU_HEADER) as header:
        if header.mode != "1" or header.size != (280, 42):
            raise ValueError(f"Expected a 280x42 monochrome bitmap in {MENU_HEADER}")
        pixels = header.load()
        for y in range(header.height):
            row = (sum(1 << bit for bit in range(7) if pixels[x + bit, y])
                   for x in range(0, header.width, 7))
            # HGR monochrome leaves bit 7 free. Use it to mark blank runs.
            for visible, group in groupby(row, key=bool):
                run = bytes(group)
                packed.extend(run if visible else bytes((0x80 | len(run),)))
    return packed


def write_menu_art(folder, ultima2_font):
    (folder / "menu-font.bin").write_bytes(load_ultima2_font(ultima2_font))
    (folder / "menu-header.bin").write_bytes(pack_header())
