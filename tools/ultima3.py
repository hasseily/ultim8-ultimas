"""Extract player disks and Ultimore scenarios for the Ultima III ProDOS engine."""

from pathlib import Path

from disks import BLOCK_SIZE, find_entry
from woz import read_woz2_disk

SCENARIOS = {
    "U3.EGYPT": "Egypt",
    "U3.PIRATE": "Pirate World",
    "U3.SLAVELORDS": "Slavelords",
    "U3.SPACESHIP": "Spaceship Crash",
}

# Byte offsets in a DOS-order Player disk and lengths of the content files.
# The last tracks on the Ultimore disks contain ECS editor files. The game
# reads its runtime maps and text from the ranges below.
PLAYER_FILES = {
    "END": (0x0300, 704),
    "SHP0": (0x1B00, 960),
    "SHP1": (0x1900, 320),
    "SHP2": (0x1500, 960),
    "SHP3": (0x1100, 960),
    "SHP4": (0x0E00, 768),
    "SHP5": (0x0C00, 448),
    "SHP6": (0x0800, 960),
    "SHP7": (0x0600, 288),
    "SHNE": (0x2300, 560),
    "PRTY": (0x3600, 16),
    "PLRS": (0x3700, 256),
    "ROST": (0x3800, 1280),
    "SOSM": (0x3D00, 256),
    "SOSA": (0x3E00, 4096),
    "MONZ": (0x4E00, 256),
    "MAPZ": (0x4F00, 4096),
}
for number, letter in enumerate("ABCDEFGHIJKL"):
    start = 0x16400 - number * 0x1200
    PLAYER_FILES.update({f"TLK{letter}": (start, 256),
                         f"MON{letter}": (start + 256, 256),
                         f"MAP{letter}": (start + 512, 4096)})
for number, letter in enumerate("MNOPQRS"):
    start = 0x9500 - number * 0x900
    PLAYER_FILES.update({f"TLK{letter}": (start, 256),
                         f"MAP{letter}": (start + 256, 2048)})


ROSTER_ALLOCATION_MARKER = b"\xA5"


def import_ultima3_player(source: Path, target: Path) -> bool:
    image = read_woz2_disk(source)
    if b"THIS IS A PLAYER DISK." not in bytes(byte & 0x7F for byte in image[:256]):
        raise ValueError(f"Expected an Ultima III player disk: {source}")
    files = target / "ULTIMA3"
    roster_staged = False
    for name, (start, length) in PLAYER_FILES.items():
        paths = list(files.glob(name + "#*"))
        if len(paths) != 1 or paths[0].stat().st_size != length:
            raise ValueError(f"Unexpected Ultima III port layout for {name}")
        data = image[start:start + length]
        if name == "ROST" and not any(data[BLOCK_SIZE:]):
            # A seedling only describes the first block. Force Cadius to
            # create a sapling for an otherwise empty roster tail.
            data = data[:-1] + ROSTER_ALLOCATION_MARKER
            roster_staged = True
        paths[0].write_bytes(data)
    return roster_staged


def clear_roster_marker(image_path: Path, folder: str) -> None:
    with image_path.open("r+b") as image:
        directory = 2
        for name in (folder.upper(), "ULTIMA3"):
            entry = find_entry(image, directory, name)
            if entry[0] >> 4 != 0xD:
                raise ValueError(f"Expected ProDOS directory: {folder}/{name}")
            directory = int.from_bytes(entry[17:19], "little")
        entry = find_entry(image, directory, "ROST")
        length = PLAYER_FILES["ROST"][1]
        eof = int.from_bytes(entry[21:24], "little")
        if entry[0] >> 4 != 2 or eof != length:
            raise ValueError(f"Expected ProDOS roster sapling: {folder}")
        index_block = int.from_bytes(entry[17:19], "little")
        image.seek(index_block * BLOCK_SIZE)
        index = image.read(BLOCK_SIZE)
        last_block, offset = divmod(length - 1, BLOCK_SIZE)
        block = index[last_block] | index[last_block + 256] << 8
        position = block * BLOCK_SIZE + offset
        image.seek(position)
        if not block or block == index_block or image.read(1) != ROSTER_ALLOCATION_MARKER:
            raise ValueError(f"Missing roster allocation marker: {folder}")
        image.seek(position)
        image.write(b"\0")


def label_ultimore(target: Path, scenario: str) -> None:
    """Show the selected scenario in the ProDOS engine's opening and options."""
    boot = target / "ULTIMA3/BOOT#061000"
    data = bytearray(boot.read_bytes())

    def game_text(text: str) -> bytes:
        return bytes(char | 0x80 for char in text.encode("ascii"))

    def replace(address: int, old: bytes, new: bytes) -> None:
        offset = address - 0x1000
        if len(new) != len(old) or data[offset:offset + len(old)] != old:
            raise ValueError(f"Unexpected Ultima III BOOT bytes at ${address:04X}")
        data[offset:offset + len(new)] = new

    # Center the title inside the existing 36-cell stripe.
    stripe = b"\x9B\x9C" * 14
    title = game_text(f"ULTIMORE: {scenario.upper()}")
    left = (36 - len(title)) // 2
    right = 36 - left - len(title)
    replace(0x1164,
            stripe[:13] + b"\x1D" + game_text("ULTIMA III") + b"\x1F" + stripe[1:14],
            stripe[:left] + b"\x1D" + title + b"\x1F" + stripe[1:right + 1])

    for address, old, new in (
        (0x126C, "FROM THE DEPTHS OF HELL...", "ULTIMORE"),
        (0x1292, "...HE COMES FOR VENGEANCE!", scenario.upper()),
    ):
        replace(address, game_text(old), game_text(new.center(len(old))))

    boot.write_bytes(data)
