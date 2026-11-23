"""Import Ultima V 12-Apr-1988 with qkumba's hard-drive I/O adaptation."""

from hashlib import sha256
from pathlib import Path
from shutil import copyfile

from disks import dos_to_prodos

SIDES = (
    ("1A", "Program", "ULTIMA5", None, 0),
    ("1B", "Dungeon", "DUNGEON", "TRACK9", 10),
    ("2A", "Britannia", "BRITANNIA", "TRACK2", 17),
    ("2B", "Underworld", "UNDERWORLD", "TRACK2", 17),
    ("3A", "Towne", "TOWNE", "TRACK8", 11),
    ("3B", "Dwelling", "DWELLING", "TRACKC", 7),
    ("4A", "Castle", "CASTLE", "TRACK9", 10),
    ("4B", "Keep", "KEEP", "TRACKA", 9),
)

# These spans cover the speed/slot initialization, block reads, prefix routing,
# and raw track-file lookup. The range guard checks that the two known builds
# have the same DOS code everywhere else.
DOS_PATCH_SPANS = (
    (0x00D0, 0x0102), (0x04E6, 0x04ED), (0x0536, 0x0584),
    (0x0663, 0x0692), (0x07CA, 0x07D1), (0x0C96, 0x0CFC),
)
APR_DOS_SHA = "221e5db5a95547193f06aea363c55960d02f1e43311a6c6e367ebcaeed0268ae"
HD_DOS_SHA = "8a2ad8f8fe258fdfcf2eb63123a2bc28888373b3b803df8809f063dc2e38a170"
APR_TRANSFER_SHA = "d1ee4126fae31ed2222017edf62255d695533bf7cdd36dfc2648398949541a21"


def patch_dos(april, reference):
    if sha256(april).hexdigest() != APR_DOS_SHA or sha256(reference).hexdigest() != HD_DOS_SHA:
        raise ValueError("Ultima V DinkeyDOS does not match the supported source and port")
    patched = bytearray(april)
    for start, end in DOS_PATCH_SPANS:
        patched[start:end] = reference[start:end]
    if patched != reference:
        raise ValueError("Unexpected changes outside Ultima V DinkeyDOS patch spans")
    return patched


def patch_transfer(path: Path, reader: bytes) -> None:
    data = bytearray(path.read_bytes())
    if sha256(data).hexdigest() != APR_TRANSFER_SHA or not 0 < len(reader) <= 0x83CF - 0x8188:
        raise ValueError("Unexpected Ultima V transfer overlay or reader length")
    data[0x188:0x188 + len(reader)] = reader
    # Enter the new reader after the original transfer heading at $8E41.
    data[0xE41:0xE44] = bytes.fromhex("4C 88 81")
    path.write_bytes(data)


def import_ultima5(source: Path, target: Path, reference: Path, work: Path, run,
                   transfer_reader: bytes):
    target.mkdir()
    for side, label, volume, track_file, track_count in SIDES:
        filename = f"Ultima V v12-APR-88 (4am crack) disk {side} - {label}.dsk"
        disk = dos_to_prodos(source / filename)
        ordered = work / f"U5-{side}.po"
        ordered.write_bytes(disk)
        run("EXTRACTVOLUME", ordered, target, "--quiet")
        folder = target / volume
        if not (folder / "_FileInformation.txt").is_file():
            raise ValueError(f"Ultima V side {side} did not extract as {volume}")
        if track_file:
            # The maps and dialogues outside the disk catalog occupy the tail
            # of the physical disk. The port assigns it a virtual track range.
            (folder / f"{track_file}#000000").write_bytes(disk[-track_count * 4096:])

    for loader in ("LOADER.SYSTEM#FF0000", "U5#060800"):
        copyfile(reference / loader, target / loader)
    dinkey = Path("ULTIMA5/DINKEYDOS#FF2000")
    dest = target / dinkey
    dest.write_bytes(patch_dos(dest.read_bytes(), (reference / dinkey).read_bytes()))

    temp = target / "ULTIMA5/TEMP.SUBS#061580"
    data = bytearray(temp.read_bytes())
    # This call bypasses DinkeyDOS's jump table on the floppy. Route the
    # world-map track reads through the hard-drive handler at $DA96.
    if data[0x183:0x186] != bytes.fromhex("20 24 D0"):
        raise ValueError("Unexpected Ultima V world-map read call")
    data[0x184:0x186] = bytes.fromhex("96 DA")
    temp.write_bytes(data)

    patch_transfer(target / "ULTIMA5/TRANSFER#068000", transfer_reader)
