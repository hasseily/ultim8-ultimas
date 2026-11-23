"""Import the supplied Ultima IV disks into qkumba's ProDOS layout."""

from pathlib import Path

from disks import dos_catalog, read_disk

SIDES = {
    "A": ("Program", "BOOT"),
    "B": ("Towne", "TOWNE"),
    "C": ("Britannia", "BRITANNIA"),
    "D": ("Underworld", "UNDERWORLD"),
}

# Use the port's loader, ProDOS I/O and relocated game modules. Preserve
# the supplied data, character files, and gameplay modules outside that set.
PORT_FILES = {
    ("BOOT", "I.NIT"),
    ("BOOT", "S.UBS"),
    ("BOOT", "N.EWGAME"),
    ("BOOT", "U.LT4"),
    ("BRITANNIA", "HELP"),
}


def import_ultima4(source: Path, target: Path) -> None:
    for side, (label, folder) in SIDES.items():
        image = read_disk(source / f"Ultima IV (4am crack) side {side} - {label}.dsk")
        destination = target / folder
        entries = {p.name.split("#")[0].upper(): p for p in destination.glob("*#*")}
        for name, file_type, data in dos_catalog(image):
            name = name.replace(chr(1), ".").replace("@", ".")
            path = entries.pop(name, None)
            if file_type != 4 or path is None:
                raise ValueError(f"Unexpected Ultima IV file: {folder}/{name}")
            if (folder, name) in PORT_FILES:
                continue
            length = int.from_bytes(data[2:4], "little")
            if length != path.stat().st_size or len(data) < length + 4:
                raise ValueError(f"Unexpected Ultima IV file length: {folder}/{name}")
            path.write_bytes(data[4:4 + length])
        if side != "A":
            track_file = entries.pop("TRACK0")
            track_file.write_bytes(image[:track_file.stat().st_size])
        if entries:
            raise ValueError(f"Unexpected Ultima IV port files in {folder}: {sorted(entries)}")
