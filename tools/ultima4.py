"""Import the supplied Ultima IV disks into qkumba's ProDOS layout."""

from hashlib import sha256
from pathlib import Path

from disks import BLOCK_SIZE, dos_catalog, find_entry, read_disk
TRACK_EOF = 0xFFFF
ALLOCATION_MARKER = b"\xA5"
HD_LOADER_SHA = "7c63f47bc0ef63505c88a0e013a9371a5d17a06941842d2d9db0fea4c887ee5d"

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


def patch_loader(original: bytes, driver: bytes) -> bytes:
    """Keep the four relocation sources and the directory buffer in place."""
    hook = 0x08A2 - 0x088E
    if (sha256(original).hexdigest() != HD_LOADER_SHA
            or not hook < len(driver) <= hook + 0x1000 - 0x0DD0):
        raise ValueError("Unexpected Ultima IV loader or driver length")
    data = bytearray(original)
    data[0x8E:0xA2] = driver[:hook]
    return bytes(data).ljust(0x0DD0 - 0x0800, b"\0") + driver[hook:]


def import_ultima4(source: Path, target: Path, sector_reader: bytes, driver: bytes) -> dict[str, bytes]:
    loader = target / "U4#060800"
    loader.write_bytes(patch_loader(loader.read_bytes(), driver))
    tracks = {}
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
            # The port seeks with a 16-bit EOF. Its last sector has one
            # implicit zero byte, which the sector hook supplies.
            if track_file.stat().st_size != TRACK_EOF or image[TRACK_EOF] != 0:
                raise ValueError(f"Unexpected Ultima IV TRACK0 size or tail: {folder}")
            tracks[folder] = image[:TRACK_EOF]
            track_file.write_bytes(stage_track(tracks[folder]))
        if entries:
            raise ValueError(f"Unexpected Ultima IV port files in {folder}: {sorted(entries)}")
    patch_sector_reader(target / "BOOT" / "S.UBS#060800", sector_reader)
    return tracks


def patch_sector_reader(path: Path, patch: bytes) -> None:
    data = bytearray(path.read_bytes())
    offset = 0x0A7F - 0x0800
    expected = bytes.fromhex(
        "A9 00 8D EB B7 8D F0 B7 A5 E0 8D EC B7 A5 E1 "
        "8D ED B7 A5 E3 8D F1 B7 A5 E2 8D F4 B7 A9 AD 85 4E "
        "8D 5D BD A9 9B AD 2C BF A9 E8 A0 B7 20 B5 B7 A9 00 85 48 B0 CB 60"
    )
    if len(patch) != len(expected) or data[offset:offset + len(expected)] != expected:
        raise ValueError(f"Unexpected Ultima IV sector reader: {path}")
    data[offset:offset + len(expected)] = patch
    path.write_bytes(data)


def staged_block(block: bytes) -> bytes:
    # The port's raw reader skips sparse blocks and leaves old bytes in the
    # sector buffer. Make Cadius allocate zero-filled blocks as well.
    return block if any(block) else ALLOCATION_MARKER + block[1:]


def stage_track(payload: bytes) -> bytes:
    return b"".join(staged_block(payload[i:i + BLOCK_SIZE])
                    for i in range(0, len(payload), BLOCK_SIZE))


def finish_tracks(path: Path, tracks: dict[str, bytes]) -> None:
    """Restore zero-filled sectors after Cadius assigns their physical blocks."""
    with path.open("r+b") as image:
        root = find_entry(image, 2, "ULTIMA.IV")
        if root[0] >> 4 != 0xD:
            raise ValueError("Expected the Ultima IV ProDOS directory")
        game_dir = int.from_bytes(root[17:19], "little")
        for folder, source in tracks.items():
            side = find_entry(image, game_dir, folder)
            if side[0] >> 4 != 0xD:
                raise ValueError(f"Expected the Ultima IV ProDOS directory: {folder}")
            entry = find_entry(image, int.from_bytes(side[17:19], "little"), "TRACK0")
            eof = int.from_bytes(entry[21:24], "little")
            if entry[0] >> 4 != 2 or eof != len(source):
                raise ValueError(f"Expected a ProDOS sapling for {folder}/TRACK0")
            index_block = int.from_bytes(entry[17:19], "little")
            image.seek(index_block * BLOCK_SIZE)
            index = image.read(BLOCK_SIZE)
            used_blocks = {0, index_block}
            for logical, offset in enumerate(range(0, eof, BLOCK_SIZE)):
                block = index[logical] + (index[logical + 256] << 8)
                if block in used_blocks:
                    raise ValueError(f"Missing or repeated block in {folder}/TRACK0: {logical}")
                used_blocks.add(block)
                original = source[offset:offset + BLOCK_SIZE]
                staged = staged_block(original)
                image.seek(block * BLOCK_SIZE)
                if image.read(len(staged)) != staged:
                    raise ValueError(f"Unexpected block data in {folder}/TRACK0: {logical}")
                if staged != original:
                    image.seek(block * BLOCK_SIZE)
                    image.write(original)
