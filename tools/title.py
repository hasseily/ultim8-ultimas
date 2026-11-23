"""Render the archive's original 320x200 Super Hi-Res title."""

from PIL import Image, ImageDraw, ImageFont

PALETTE = (
    0x012, 0x124, 0x235, 0x346, 0x457, 0x568, 0x679, 0x89A,
    0x131, 0x252, 0x363, 0x653, 0x975, 0xDB7, 0xFED, 0xFFF,
)


def title_screen():
    image = Image.new("P", (320, 200))
    image.putpalette([((color >> shift) & 15) * 17
                      for color in PALETTE for shift in (8, 4, 0)])
    draw = ImageDraw.Draw(image)
    for row in range(134):
        draw.line((0, row, 319, row), fill=1 + row // 27)

    draw.ellipse((221, 68, 249, 96), fill=13)
    draw.polygon([(0, 123), (46, 91), (81, 122), (128, 86), (151, 104),
                  (190, 92), (218, 115), (275, 88), (319, 115),
                  (319, 160), (0, 160)], fill=3)
    draw.polygon([(0, 134), (28, 120), (57, 129), (108, 119), (164, 134),
                  (204, 115), (254, 132), (290, 112), (319, 126),
                  (319, 169), (0, 169)], fill=2)
    draw.polygon([(0, 151), (48, 138), (98, 147), (165, 127), (209, 134),
                  (244, 148), (284, 139), (319, 146), (319, 199),
                  (0, 199)], fill=8)
    draw.polygon([(147, 131), (153, 131), (163, 145), (145, 155), (149, 162),
                  (175, 168), (177, 180), (188, 184), (170, 184), (163, 172),
                  (138, 166), (134, 154), (157, 144)], fill=11)

    # The keep and towers sit on the ridge above the road.
    draw.rectangle((132, 106, 173, 132), fill=0)
    for x, y, width in ((125, 100, 12), (144, 88, 18), (169, 97, 12)):
        draw.rectangle((x, y, x + width, 131), fill=0)
        for crenel in range(x, x + width, 5):
            draw.rectangle((crenel, y - 4, crenel + 2, y), fill=0)
        draw.line((x + 3, y + 7, x + 3, y + 11), fill=12)
    draw.line((151, 84, 151, 73), fill=0)
    draw.polygon([(151, 74), (165, 78), (151, 80)], fill=13)
    draw.rectangle((148, 123, 153, 132), fill=11)

    for x in (22, 37, 54, 66, 246, 268, 288, 303):
        y = 133 + (x * 7) % 24
        draw.rectangle((x, y, x + 1, y + 14), fill=0)
        draw.polygon([(x, y - 7), (x - 5, y + 9), (x + 6, y + 9)], fill=0)

    draw.rectangle((7, 7, 312, 192), outline=12)
    draw.rectangle((10, 10, 309, 189), outline=11)
    for x in (7, 312):
        for y in (7, 192):
            draw.polygon([(x, y - 4), (x + 4, y), (x, y + 4), (x - 4, y)],
                         fill=13)
    draw.text((161, 29), "ULTIM8 ULTIMAS", font=ImageFont.load_default(30),
              fill=0, anchor="mt")
    draw.text((160, 28), "ULTIM8 ULTIMAS", font=ImageFont.load_default(30),
              fill=14, anchor="mt")
    small = ImageFont.load_default(11)
    draw.text((160, 60), "THE APPLE II COLLECTION", font=small, fill=13, anchor="mt")
    draw.rectangle((101, 171, 218, 184), fill=0)
    draw.text((160, 173), "PRESS ANY KEY", font=small, fill=14, anchor="mt")
    return image


def encode_shr(image):
    pixels = iter(image.tobytes())
    bitmap = bytes((left << 4) | right for left, right in zip(pixels, pixels))
    palette = b"".join(color.to_bytes(2, "little") for color in PALETTE)
    return bitmap + bytes(0x100) + palette + bytes(15 * 32)
