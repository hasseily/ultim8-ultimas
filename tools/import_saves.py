"""Build the importer's list of persistent game files and check the HDV layout."""

from pathlib import Path

from disks import find_entry
from ultima3 import SCENARIOS


# Ultima II saves the changed MAP and MON files for the current area as well
# as PLAYER. The Player and Galactic disks reuse some numbers for other maps.
PLAYER_MAPS = "00 03 10 11 15 20 21 22 23 24 25 30 31 32 33 34 35 40 41 45"
GALACTIC_MAPS = "10 15 20 30 32 40 41 44 45 50 60 61 70 71 80 81 82 85 90 92 93"


def map_files(numbers, map_prefix, monster_prefix):
    files = []
    for number in numbers.split():
        files.append((f"{map_prefix}.{number}", 4096, 0x1000))
        files.append((f"{monster_prefix}.{number}", 256, 0x4D00))
    return files


# Each record gives the ProDOS basename, byte count and auxiliary type.
# Every save file in these editions is a ProDOS BIN file.
BIN = 0x06
FILE_GROUPS = {
    "u1_original": [
        ("BEVERY", 7680, 0x7800),
        *((f"BTERRA{i}", 4096, 0x1000) for i in range(4)),
    ],
    "u1_remake": [("U1.VARS", 458, 0x7E6D)],
    "u2_player": [("PLAYER", 256, 0x4E00)],
    "u2_player_maps": map_files(PLAYER_MAPS, "MAP", "MON"),
    "u2_galactic_maps": map_files(GALACTIC_MAPS, "MAP", "MON"),
    "trilogy_player_maps": map_files(PLAYER_MAPS, "AP", "ON"),
    "trilogy_galactic_maps": map_files(GALACTIC_MAPS, "AP", "ON"),
    # ULT3 saves both the Sosaria map and its object list. BOOT also writes
    # the roster when characters join or leave the active party.
    "exodus": [
        ("PRTY", 16, 0x00E0), ("PLRS", 256, 0x4000), ("ROST", 1280, 0x9500),
        ("SOSA", 4096, 0x1000), ("SOSM", 256, 0x4F00),
    ],
    # U.LT4 saves TLST before entering a location and reloads it when leaving.
    "u4": [
        ("PRTY", 32, 0), ("ROST", 512, 0xEC00),
        ("LIST", 256, 0xEE00), ("TLST", 256, 0xEE00),
    ],
    # ENTER.PLAY restores the saved lists. The surface and underworld each
    # have their own working TLIST. MUPARMS is the local sound-card setup.
    "u5": [
        ("PRTY.DATA", 48, 0), ("ROSTER", 1024, 0x8000),
        ("LIST", 512, 0x0E00), ("SLIST", 512, 0x0E00), ("TLIST", 512, 0x0E00),
    ],
    "u5_underworld": [("TLIST", 512, 0x0E00)],
}


def dos_ultima2(directory):
    player = f"{directory}/P"
    return [(player, "u2_player"), (player, "u2_player_maps"),
            (f"{directory}/G", "u2_galactic_maps")]


# Indexed by the launcher's edition selector. Akalabeth has no disk save.
SAVE_EDITIONS = [
    [("U1.1981", "u1_original")],
    [("ULTIMA.I", "u1_remake")],
    dos_ultima2("U2.REV3"),
    [("PLY", "u2_player"), ("PLY/M", "trilogy_player_maps"),
     ("GALAC/M", "trilogy_galactic_maps")],
    dos_ultima2("U2.DHGR"),
    *[[(f"{directory}/ULTIMA3", "exodus")] for directory in ("ULTIMA.III", *SCENARIOS)],
    [("ULTIMA.IV/BRITANNIA", "u4")],
    [("ULTIMA.V/BRITANNIA", "u5"), ("ULTIMA.V/UNDERWORLD", "u5_underworld")],
]


def write_import_manifest(path: Path) -> None:
    directories = dict.fromkeys(directory for edition in SAVE_EDITIONS for directory, _ in edition)
    labels = {name: f"import_dir_{i}" for i, name in enumerate(directories)}
    lines = ["import_editions:"]
    for i in range(len(SAVE_EDITIONS)):
        lines.append(f"    .word import_groups_{i}")
    for i, edition in enumerate(SAVE_EDITIONS):
        lines.append(f"import_groups_{i}:")
        for directory, group in edition:
            lines.append(f"    .word {labels[directory]}, import_files_{group}")
        lines.append("    .word 0")
    for directory, label in labels.items():
        lines.append(f'{label}: .asciiz "{directory}"')
    for group, files in FILE_GROUPS.items():
        lines.append(f"import_files_{group}:")
        for name, length, auxiliary in files:
            lines.append(f"    .word {length}, ${auxiliary:04X}")
            lines.append(f'    .byte ${BIN:02X}, "{name}", 0')
        lines.append("    .word 0")
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def verify_import_layout(path: Path) -> None:
    """Ensure every file the importer expects is present with the correct metadata."""
    with path.open("rb") as image:
        for edition in SAVE_EDITIONS:
            for directory, group in edition:
                block = 2
                for component in directory.split("/"):
                    entry = find_entry(image, block, component)
                    if entry[0] >> 4 != 0xD:
                        raise ValueError(f"Expected a directory in {directory}: {component}")
                    block = int.from_bytes(entry[17:19], "little")
                for name, length, auxiliary in FILE_GROUPS[group]:
                    entry = find_entry(image, block, name)
                    if (entry[0] >> 4 not in (1, 2) or entry[16] != BIN
                            or int.from_bytes(entry[21:24], "little") != length
                            or int.from_bytes(entry[31:33], "little") != auxiliary):
                        raise ValueError(f"Unexpected save file layout: {directory}/{name}")
