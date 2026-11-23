"""Move the 1989 Ultima II Trilogy disks into ProDOS directories."""

from pathlib import Path

from disks import dos_to_prodos

# The game passes absolute volume names inline to the MI.SYSTEM prefix
# routine. The HDV aliases have the same lengths, so the call sites, return
# addresses, and branch displacements stay the same.
DISKS = (
    (1, "program", "ULTIMA2", "PRGM"),
    (2, "player master", "PLAYER", "PLY"),
    (3, "scenario disk copy utility", "GALACTIC", "GALAC"),
)


def replace_path(data, offset, original, replacement):
    expected = original + b"\0"
    if data[offset:offset + len(expected)] != expected or len(original) != len(replacement):
        raise ValueError(f"Unexpected Ultima II prefix at offset 0x{offset:04X}")
    data[offset:offset + len(original)] = replacement


def import_ultima2(source: Path, target: Path, work: Path, run):
    for number, label, original, alias in DISKS:
        filename = f"Ultima II (4am crack) disk {number} - {label}.dsk"
        disk = work / f"U2-{number}.po"
        disk.write_bytes(dos_to_prodos(source / filename))
        run("EXTRACTVOLUME", disk, target, "--quiet")
        (target / original).rename(target / alias)
    # Those system files boot their own floppy or run a disk-copy utility.
    (target / "PRGM/PRODOS#FF2000").unlink()
    (target / "GALAC/PRODOS#FF2000").unlink()
    (target / "GALAC/STARTUP#060800").unlink()

    bios = target / "PRGM/BIOS.SUBS#069700"
    data = bytearray(bios.read_bytes())
    replace_path(data, 0x4E6, b"/PLAYER", b"/U8/PLY")
    replace_path(data, 0x522, b"/GALACTIC", b"/U8/GALAC")
    bios.write_bytes(data)

    create = target / "PRGM/CREATE#066000"
    data = bytearray(create.read_bytes())
    replace_path(data, 0x6, b"/PLAYER", b"/U8/PLY")
    replace_path(data, 0x56D, b"/ULTIMA2", b"/U8/PRGM")
    # After saving the player, try the program directory immediately.
    # The original disk prompt remains available if that prefix fails.
    if data[0x521:0x524] != bytes.fromhex("20 06 97") or data[0x576:0x578] != bytes.fromhex("B0 A9"):
        raise ValueError("Unexpected Ultima II post-creation disk prompt")
    data[0x521:0x524] = bytes.fromhex("4C 6A 65")
    data[0x577] = 0xAC
    create.write_bytes(data)
