"""Build the Ultim8 HGR wordmark and import the Ultima II bitmap font."""

from pathlib import Path

from PIL import Image, ImageDraw


FALLBACK_FONT = Path(__file__).resolve().parents[1] / "assets/menu-font.txt"


# Draw the wordmark at pixel scale, including the serifs and sloping stems.
WORDMARK = {
    "U": ("###...###", ".#.....#.", ".#.....#.", ".#.....#.", ".#.....#.",
          ".#.....#.", ".#.....#.", ".##...##.", "..#####..", "...###..."),
    "L": ("#####....", "..##.....", "..##.....", "..##.....", "..##.....",
          "..##.....", "..##.....", "..##....#", "..##...##", "#########"),
    "T": ("#########", "#..##...#", "...##....", "...##....", "...##....",
          "...##....", "...##....", "...##....", "...##....", ".######.."),
    "I": ("#######", "..##...", "..##...", "..##...", "..##...",
          "..##...", "..##...", "..##...", "..##...", "#######"),
    "M": ("###.....###", ".###...###.", ".###...###.", ".#.##.##.#.",
          ".#.##.##.#.", ".#..###..#.", ".#..###..#.", ".#...#...#.",
          ".#.......#.", "###.....###"),
    "8": ("..#####..", ".##...##.", ".##...##.", "..##.##..", "...###...",
          "..#####..", ".##...##.", ".##...##.", ".##...##.", "..#####.."),
}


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


def make_logo(font):
    # Twenty-four HGR bytes, centered inside the reserved corner areas.
    logo = Image.new("1", (168, 36))
    draw = ImageDraw.Draw(logo)
    word = "ULTIM8"
    width = sum((len(WORDMARK[char][0]) + 2) * 2 for char in word) - 4
    left = (logo.width - width - 5) // 2
    for char in word:
        glyph = WORDMARK[char]
        for y, row in enumerate(glyph):
            for x, pixel in enumerate(row):
                if pixel == "#":
                    px, py = left + x * 2 + (9 - y) // 2, y * 2
                    draw.rectangle((px, py, px + 1, py + 1), fill=1)
        left += (len(glyph[0]) + 2) * 2
    draw.line((11, 29, 44, 29), fill=1)
    draw.line((123, 29, 156, 29), fill=1)
    for index, char in enumerate("ULTIMAS"):
        offset = (ord(char) - 32) * 8
        for y, bits in enumerate(font[offset:offset + 8]):
            for x in range(7):
                if bits & (1 << x):
                    draw.point((48 + index * 11 + x, 25 + y), fill=1)
    return bytes(sum(1 << bit for bit in range(7) if logo.getpixel((x + bit, y)))
                 for y in range(logo.height) for x in range(0, logo.width, 7))


def write_menu_art(folder, ultima2_font):
    font = load_ultima2_font(ultima2_font)
    (folder / "menu-font.bin").write_bytes(font)
    (folder / "menu-logo.bin").write_bytes(make_logo(font))
