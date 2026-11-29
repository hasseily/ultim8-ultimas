"""Record the ten tunes in Ultima III's Mockingboard driver."""

from hashlib import sha256
from pathlib import Path

from py65.devices.mpu65c02 import MPU

from music_stream import MusicMemory, PacketStream, call


MBS_SHA256 = "b0a18b973b3c0f0760066b96b07ee4940cce893f53ad613acd0568a4923b0c0f"
# BOOT's demo selector at $133B uses these ten MBS entries. Entry zero
# mutes the chip. Entries 9 and 12 through 15 contain the same silent score.
TRACKS = (
    (1, "Wanderer"),
    (2, "Towne"),
    (3, "Lord British's Castle"),
    (4, "Dungeons"),
    (5, "Combat"),
    (6, "Shopping"),
    (7, "Exodus' Castle"),
    (8, "Rule Britannia"),
    (10, "Alive"),
    (11, "Ambrosia"),
)


def record_song(driver: bytes, number: int) -> bytes:
    memory = MusicMemory()
    memory.ram[0x9A00:0x9A00 + len(driver)] = driver
    cpu = MPU(memory=memory)
    cpu.a = 4                   # Slot 4.
    cpu.x = 1                   # Three voices on the first AY.
    call(cpu, 0x9A00)
    # MBS starts with a pending switch to silence. Service it before the
    # selection, as the game does while it waits for a key at the title.
    call(cpu, 0x9ACF)
    period = int.from_bytes(memory.ram[0xC404:0xC406], "little")
    memory.ram[0xB0] = number
    stream = PacketStream()
    for _ in range(10_000):
        call(cpu, 0x9ACF)       # Tick routine called by the $9ABC IRQ handler.
        # The original score has three voices on one chip. Send the same
        # registers to the second chip to center the sound on stereo cards.
        right = memory.writes.copy()
        right[::2] = bytes(reg + 0x10 for reg in right[::2])
        stream.tick(period, memory.writes + right)
        memory.writes.clear()
        # At the end, MBS switches to the follow-up song in $B1 (silence).
        if memory.ram[0xB0] == 0:
            if memory.chips_with_volume != {0}:
                raise ValueError(f"No AY volume in Ultima III track {number}")
            return stream.finish()
    raise ValueError(f"Ultima III track {number} did not finish")


def write_u3_music(source: Path, output: Path) -> list[tuple[str, str]]:
    driver = (source / "ULTIMA3/MBS#069A00").read_bytes()
    if sha256(driver).hexdigest() != MBS_SHA256:
        raise ValueError("Unexpected Ultima III Mockingboard driver")
    tracks = []
    for number, title in TRACKS:
        basename = f"U3.{number:02d}"
        (output / f"{basename}#06BD00").write_bytes(record_song(driver, number))
        tracks.append((title, basename))
    return tracks
