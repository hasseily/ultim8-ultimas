"""Extract and adapt the supplied DOS 3.3 edition of Akalabeth."""

from pathlib import Path

from disks import dos_catalog, read_disk


def prodos_startup():
    # The DOS startup installed a floppy reset vector and modified DOS
    # entry points at $03D0. Use the original title program as the first
    # stage under BASIC.SYSTEM and leave the ProDOS vectors alone.
    statements = bytes.fromhex("89 3A 97 3A 9C 3A BA") + b'"\x04RUN AKA0"'
    address = 0x0801
    successor = address + 4 + len(statements) + 1
    return successor.to_bytes(2, "little") + b"\x0A\x00" + statements + b"\0\0\0"


def patch_game(program):
    # AKA6 uses all main memory through $BFFF. The original detaches DOS
    # with PR#0 and IN#0 before that memory is reused. Under BASIC.SYSTEM
    # also turn off the trace flag that its output hook had been hiding.
    patched = bytearray()
    offset = 0
    found = False
    while program[offset:offset + 2] != b"\0\0":
        end = program.index(0, offset + 4)
        line = program[offset + 2:end]
        if line[:2] == b"\x04\x00":
            if line[2:] != bytes.fromhex("8A 30 3A 8B 30"):
                raise ValueError("Unexpected Akalabeth I/O initialization")
            line += bytes.fromhex("3A 9C")   # :NOTRACE
            found = True
        next_address = 0x0801 + len(patched) + 2 + len(line) + 1
        patched.extend(next_address.to_bytes(2, "little") + line + b"\0")
        offset = end + 1
    if not found:
        raise ValueError("Missing Akalabeth I/O initialization")
    return patched + b"\0\0"


def import_akalabeth(source: Path, target: Path, basic_system: bytes) -> None:
    target.mkdir()
    (target / "BASIC.SYSTEM#FF2000").write_bytes(basic_system)
    remaining = {"AKALABETH", *(f"AKA{i}" for i in range(7))}
    for name, file_type, data in dos_catalog(read_disk(source)):
        if name not in remaining:
            raise ValueError(f"Unexpected Akalabeth file: {name}")
        remaining.remove(name)
        if file_type == 2:
            length = int.from_bytes(data[:2], "little")
            payload = data[2:2 + length]
            filename = f"{name}#FC0801"
        elif file_type == 4:
            address = int.from_bytes(data[:2], "little")
            length = int.from_bytes(data[2:4], "little")
            payload = data[4:4 + length]
            filename = f"{name}#06{address:04X}"
        else:
            raise ValueError(f"Unsupported DOS file type: {file_type}")
        if len(payload) != length or not length:
            raise ValueError(f"Invalid Akalabeth file length: {name}")
        if name == "AKALABETH":
            filename = "STARTUP#FC0801"
            payload = prodos_startup()
        elif name == "AKA6":
            payload = patch_game(payload)
        (target / filename).write_bytes(payload)
    if remaining:
        raise ValueError(f"Incomplete Akalabeth catalog: {sorted(remaining)}")
