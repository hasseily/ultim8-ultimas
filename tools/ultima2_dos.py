"""Extract the two DOS Ultima II editions and attach a ProDOS I/O layer."""

from pathlib import Path
import re

from disks import dos_catalog, read_disk

EDITIONS = {
    "U2.REV3": (
        "Ultima II - rev 3 (1982)",
        "Ultima II rev. 3 (4am crack) - disk 1 - program master.dsk",
        "Ultima II rev. 3 (4am crack) - disk 2 - player master.dsk",
        "Ultima II rev. 3 (4am crack) - disk 3 - galactic disk.dsk",
        1,
    ),
    "U2.DHGR": (
        "Ultima II - Beastie DHGR",
        "Ultima II DHR Boot.dsk",
        "Ultima II DHR Player.dsk",
        "Ultima II DHR Galactic.dsk",
        0,
    ),
}


def import_ultima2_dos(source: Path, target: Path, loader: bytes, labels: dict):
    folder, boot, player, galactic, vtoc = EDITIONS[target.name]
    target.mkdir()
    (target / "LOADER.SYSTEM#FF2000").write_bytes(loader)
    for subdir, filename in zip(("B", "P", "G"), (boot, player, galactic)):
        output = target / subdir
        output.mkdir()
        for name, file_type, data in dos_catalog(read_disk(source / folder / filename), vtoc):
            length = int.from_bytes(data[2:4], "little")
            address = int.from_bytes(data[:2], "little")
            if file_type != 4 or not length or len(data) < length + 4:
                raise ValueError(f"Invalid Ultima II file: {filename}/{name}")
            if name == "COPYIT":
                continue
            prodos = name.replace(" ", ".").replace("!", "")
            if not re.fullmatch(r"[A-Z][A-Z0-9.]{0,14}", prodos):
                raise ValueError(f"Invalid Ultima II ProDOS name: {prodos}")
            path = output / f"{prodos}#06{address:04X}"
            path.write_bytes(data[4:4 + length])

    def change(path, address, before, after):
        file = target / path
        data = bytearray(file.read_bytes())
        expected = bytes.fromhex(before)
        offset = address - int(file.name[-4:], 16)
        if data[offset:offset + len(expected)] != expected or len(after) != len(expected):
            raise ValueError(f"Unexpected Ultima II bytes at {path} 0x{address:04X}")
        data[offset:offset + len(expected)] = after
        file.write_bytes(data)

    def op(opcode, label):
        address = labels[label] if isinstance(label, str) else label
        return bytes((opcode, address & 255, address >> 8))

    # Preserve the original binary offsets for self-modifying filenames.
    change("B/STD.SUBS.OBJ#064000", 0x402C, "68 85 FE", op(0x4C, "inline"))
    change("B/CREATE#066000", 0x65BA, "68 85 FE", op(0x4C, "inline"))
    change("B/CREATE#066000", 0x6003, "A2 06 A0 0C 20 65",
           op(0x20, "enter_player") + op(0x4C, 0x6032))
    change("B/CREATE#066000", 0x655D, "20 58 FC", op(0x4C, 0x65A6))
    change("B/ULTIMA.II.OBJ#065000", 0x5003,
           "A0 0C A2 0A 20 8A" if vtoc else "A0 0C A2 1F 20 8A",
           op(0x20, "enter_player") + op(0x4C, 0x502F))
    change("B/ULTIMA.II.OBJ#065000", 0x5073, "4C 00 50", op(0x4C, "boot_game"))

    for side in ("P", "G", "B"):
        name = f"{side}/STARS.OBJ#068900"
        if not (target / name).is_file():
            continue
        prompt = "20 2C 40 A8 C9 CE" if vtoc else "20 2C 40 A8 C9 EE"
        change(name, 0x8FD4, prompt,
               op(0x20, "enter_player") + op(0x4C, 0x8FF7))
        change(name, 0x9002, prompt,
               op(0x20, "enter_galactic") + op(0x4C, 0x9027))

    if vtoc:
        change("B/HELLO#066000", 0x66F8, "68 85 FE", op(0x4C, "inline"))
        change("B/HELLO#066000", 0x63CC, "C3 CF D0 D9 C9 D4",
               bytes(c | 0x80 for c in b"CREATE"))
    else:
        change("B/HELLO#066000", 0x672A, "68 85 06", op(0x4C, "inline"))
        change("B/HELLO#066000", 0x601D, "20 EA 03", bytes.fromhex("EA EA EA"))
        for address in (0x6207, 0x6626, 0x663D, 0x666C):
            change("B/HELLO#066000", address, "2C 8B C0", bytes.fromhex("2C 83 C0"))
        change("B/HELLO#066000", 0x647D, "8D 8B C0", bytes.fromhex("8D 83 C0"))
        for address in (0x66C8, 0x66CB):
            change("B/HELLO#066000", address, "2C 89 C0", bytes.fromhex("2C 81 C0"))
        change("B/EXTERNAL#060300", 0x0332, "8D 8B C0 8D 8B C0",
               bytes.fromhex("8D 83 C0 8D 83 C0"))
        change("B/HELLO#066000", 0x66FF, "2C 89 C0 2C 89 C0",
               op(0x20, "preserve_lc") + bytes.fromhex("EA EA EA"))
        change("B/HELLO#066000", 0x6716, "2C 8A C0", op(0x20, "activate_lc"))
