"""Import the 1981 Ultima DOS 3.3 preservation conversion under BASIC.SYSTEM."""

import re
from pathlib import Path

from disks import dos_catalog, read_disk

PROGRAM = {
    "ULTIMA", "PIC.ULTIMATUM", "INIT DISPLAY", "OUT MOVE", "TWN MOVE", "CAS MOVE",
    "DNG MOVE 1", "SPA MOVE", "SET1", "SET2", "SET3", "SET4", "SET5", "ULTSHAPES",
    "DRAW 64.OBJ", "OUT.SHAPES", "TWN.CAS.SHAPES", "SPA.SHAPES", "NEAR.OBJ",
    "STAR.OBJ", "FGT3", "FIRE",
}
PLAYER = {
    "TIME MACHINE", "MONDAIN", "FLASH!", "BTWN", "BCAS", "BEVERY", "BTERRA0",
    "BTERRA1", "BTERRA2", "BTERRA3", "TWN.PIC", "CAS.PIC",
}
DRIVE_ARG = re.compile(rb',D";(?:\xE2\(25\)|D)')
DOS_NAME = re.compile(rb'"\x04?(?:BLOAD|BSAVE|BRUN|RUN) ([A-Z0-9.! ]+)')


def file_name(name):
    return name.replace(" ", ".").replace("!", "")


def patch_commands(line):
    line = DRIVE_ARG.sub(b'"', line)
    line = re.sub(rb',D[12](?=")', b'', line)
    line = line.replace(b'\xE7(13)\xC8\xE7(4)', b'\xE7(4)')
    return DOS_NAME.sub(lambda m: m[0][:m.start(1)-m.start()] +
                        file_name(m[1].decode("ascii")).encode("ascii"), line)


def patch_line(name, number, line):
    if name == "ULTIMA" and number == 10:
        # The floppy intro sets COUT to a DOS-backed sound hook.
        return b"\xB2"
    if name == "INIT DISPLAY":
        if number == 70:
            return b'\xBA:\xBA"         1-GENERATE NEW CHARACTER":\xBA"         2-CONTINUE PREVIOUS GAME"'
        if number == 120:
            return line.split(b":\xAD", 1)[0] + b":\xAB170"
        if number in (140, 150, 160, 220, 230):
            return b"\xB2"
        if number == 240:
            return line.replace(b"BLOAD BEVERY", b"BLOAD BASE/BEVERY")
        if number == 720:
            # Restore the map templates only after character confirmation.
            copy_maps = (b':\x81J\xD00\xC13:\xBAD$;"BLOAD BASE/BTERRA";J:'
                         b'\xBAD$;"BSAVE BTERRA";J;",A$1000,L$1000":\x82')
            return line.split(b':\xBAD$;"RENAME', 1)[0] + copy_maps
        if number == 760:
            return line[line.index(b"TIME"):]
        if number in (960, 10160, 10240):
            return b"\xB1"
        if number == 10000:
            return line.split(b':\xBAD$;"BLOAD BTERRA"', 1)[0] + b':\xADNAME$\xD0""\xC450'
        if number == 10070:
            # The game writes saves from the outdoor map.
            return b'\xBAD$;"BLOAD BTERRA";FA'
    if name == "OUT MOVE":
        if number == 980:
            return b"\xAB985"
        if number == 990:
            return line.split(b":\xAD", 1)[0] + b":\xB1"
        if number == 3610:
            return line.replace(b"L7681", b"L7680")
    if number == 0 and line == b"\xA5\xAB9900":
        # BASIC.SYSTEM reports ProDOS errors through Applesoft.
        return b"\xB2"
    if number in (50000, 51000) and name in {"OUT MOVE", "TWN MOVE", "CAS MOVE"}:
        return b"\xB1"
    return line


def patch_basic(name, data):
    length = int.from_bytes(data[:2], "little")
    program = data[2:2 + length]
    offset = 0
    output = bytearray()
    while program[offset:offset + 2] != b"\0\0":
        if offset + 4 >= len(program):
            raise ValueError(f"Truncated Ultima I program: {name}")
        end = program.index(0, offset + 4)
        number = int.from_bytes(program[offset + 2:offset + 4], "little")
        line = patch_commands(patch_line(name, number, program[offset + 4:end]))
        successor = 0x0801 + len(output) + 4 + len(line) + 1
        output.extend(successor.to_bytes(2, "little") + program[offset + 2:offset + 4])
        output.extend(line + b"\0")
        offset = end + 1
    return output + b"\0\0"


def import_ultima1_1981(program: Path, player: Path, target: Path, basic_system: bytes):
    target.mkdir()
    (target / "BASE").mkdir()
    (target / "BASIC.SYSTEM#FF2000").write_bytes(basic_system)
    for source, names in ((program, PROGRAM), (player, PLAYER)):
        missing = set(names)
        for name, file_type, data in dos_catalog(read_disk(source)):
            if name not in names:
                continue
            missing.remove(name)
            base = "STARTUP" if name == "ULTIMA" else file_name(name)
            if file_type == 2:
                filename = base + "#FC0801"
                payload = patch_basic(name, data)
            elif file_type == 4:
                address = int.from_bytes(data[:2], "little")
                length = int.from_bytes(data[2:4], "little")
                filename = f"{base}#06{address:04X}"
                payload = data[4:4 + length]
                if not length or len(payload) != length:
                    raise ValueError(f"Invalid Ultima I binary: {name}")
                if name == "BEVERY":
                    # The byte at $9600 is outside the game's variable area.
                    # BASIC.SYSTEM starts its file buffer on that page.
                    payload = payload[:0x1E00]
            else:
                raise ValueError(f"Unexpected Ultima I file type: {name}")
            (target / filename).write_bytes(payload)
            if name == "BEVERY" or name.startswith("BTERRA"):
                (target / "BASE" / filename).write_bytes(payload)
        if missing:
            raise ValueError(f"Missing Ultima I files: {sorted(missing)}")
