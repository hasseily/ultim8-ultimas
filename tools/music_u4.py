"""Record the distinct pieces on the Ultima IV Apple II program disk."""

from hashlib import sha256
from pathlib import Path

from py65.devices.mpu6502 import MPU

from disks import dos_catalog, read_disk
from music_stream import MusicMemory, PacketStream, call


PROGRAM_SHA256 = "e4ec43dad0e3f113e052ae0a9d2488fbe1779e7c7692d60b4612aff7838c57a3"

# The banks share the scores for combat and shrines. T/C share shopping,
# and O/D share the fanfare. Bank B has four additional short pieces.
TRACKS = (
    ("Wanderer", "MUSO", 1),
    ("Towne", "MUST", 1),
    ("Castle", "MUSC", 1),
    ("Dungeon", "MUSD", 1),
    ("Combat", "MUSO", 2),
    ("Shrines", "MUSO", 3),
    ("Shopping", "MUST", 4),
    ("Rule Britannia", "MUSB", 1),
    ("Fanfare of Lord British", "MUSO", 4),
    ("British Fragment 1", "MUSB", 2),
    ("British Fragment 2", "MUSB", 3),
    ("British Fragment 3", "MUSB", 4),
    ("British Fragment 4", "MUSB", 5),
)


def record_song(installer: bytes, driver: bytes, bank: bytes, selector: int) -> bytes:
    memory = MusicMemory()
    ram = memory.ram
    cpu = MPU(memory=memory)
    # BOOT loads MBSI at $8000 and MBSM at $F000. MBSI relocates the
    # driver into text-page RAM and $FD00 before SEL loads a score at $F000.
    ram[0x8000:0x8000 + len(installer)] = installer
    ram[0xF000:0xF000 + len(driver)] = driver
    ram[0x80:0x84] = bytes((4, 3, 0, 0))  # One stereo board in slot 4.
    call(cpu, 0x8000)
    if not cpu.p & cpu.CARRY or ram[0x04F1] != 6:
        raise ValueError("Ultima IV did not initialize six music channels")

    ram[0xF000:0xF000 + len(bank)] = bank
    ram[0x84:0x86] = b"\x00\xF0"
    ram[0x80:0x82] = bytes((selector, 0))  # Stop at the end of one pass.
    call(cpu, 0x0400)
    stream = PacketStream()
    period = int.from_bytes(ram[0x0458:0x045A], "little")
    for _ in range(10_000):
        # $0500 (IRQ) advances the score and sends changes to the AYs.
        # T1 has already reloaded when the IRQ sets the next latch value.
        call(cpu, 0xFD00)
        call(cpu, 0x0580)
        stream.tick(period, memory.writes)
        memory.writes.clear()
        period = int.from_bytes(ram[0x0458:0x045A], "little")
        if ram[0x82] == 0:
            if memory.chips_with_volume != {0, 1}:
                raise ValueError("Ultima IV did not play both AY chips")
            return stream.finish()
    raise ValueError(f"Ultima IV selector {selector} did not finish")


def write_u4_music(source: Path, output: Path) -> list[tuple[str, str]]:
    image = read_disk(source / "Ultima IV (4am crack) side A - Program.dsk")
    if sha256(image).hexdigest() != PROGRAM_SHA256:
        raise ValueError("Unexpected Ultima IV program disk")
    files = {}
    for name, kind, data in dos_catalog(image):
        if kind == 4 and name.startswith("M\x01"):
            size = int.from_bytes(data[2:4], "little")
            files[name.replace("\x01", "")] = data[4:4 + size]

    tracks = []
    for number, (title, bank, selector) in enumerate(TRACKS, 1):
        music = record_song(files["MBSI"], files["MBSM"], files[bank], selector)
        basename = f"U4.{number:02d}"
        (output / f"{basename}#06BD00").write_bytes(music)
        tracks.append((title, basename))
    return tracks
