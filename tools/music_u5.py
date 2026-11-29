"""Record the 15 selections from Ultima V's April 1988 Play Music screen."""

from hashlib import sha256
from pathlib import Path

from py65.devices.mpu65c02 import MPU

from music_stream import MusicMemory, PacketStream, call


FILES = (
    ("MUFF#060000", 0x2000, "2462eb85420017cf7fe12fbf457eb3a677cd8113efba6ce1d16738f4c99576f1"),
    ("MUIN#067F00", 0x6800, "c6e9d9d64ac832619e31f5509b576a30414d4a3370bdff5427836a5079c47fa2"),
    ("MUDI#066000", 0x6000, "b326008ec2b56ea464d57e849b441ac5360ec0c3f53f1be80125f5fad3e8f420"),
    ("MUDR#066E00", 0x6E00, "a68e69319920a0f42202ed97505e83681261d94e562ac360408863d40dc8fecc"),
)


class PhasorMemory(MusicMemory):
    """Capture the native slot-4 transactions used by Ultima V's driver."""

    def __init__(self):
        super().__init__()
        self.selected_chip = [None, None]
        self.ay_address = [0] * 4

    def __getitem__(self, address):
        return 0x40 if address == 0xC41D else self.ram[address]

    def __setitem__(self, address, value):
        self.ram[address] = value
        if address in (0xC411, 0xC481):
            self.port_a[int(address == 0xC481)] = value
        elif address in (0xC410, 0xC480) and value & 7 in (6, 7):
            via = int(address == 0xC480)
            # MUDR latches and writes one chip at a time. The primary AY
            # has /CS on bit 4, and the second AY on the same VIA uses bit 3.
            selector = value & 0x18
            if selector not in (0x08, 0x10):
                raise ValueError("Unexpected Ultima V Phasor chip select")
            chip = via if selector == 0x08 else via + 2
            data = self.port_a[via]
            if value & 7 == 7:
                self.selected_chip[via] = chip
                self.ay_address[chip] = data
            else:
                register = self.ay_address[chip]
                if self.selected_chip[via] != chip or register > 13:
                    raise ValueError("Unexpected Ultima V Phasor register write")
                self.writes.extend((chip * 16 + register, data))
                if 8 <= register <= 10 and data:
                    self.chips_with_volume.add(chip)


def record_song(driver, number, phasor=False):
    memory = PhasorMemory() if phasor else MusicMemory()
    memory.ram[:] = driver
    cpu = MPU(memory=memory)
    # MUSIC's device table stores the PSG count and the slot 4 device ID.
    # MUDI selects native mode for device F (6) and assigns twelve voices.
    memory.ram[0x0360] = 4 if phasor else 2
    memory.ram[0x0364] = 6 if phasor else 1
    call(cpu, 0x6000)
    memory.ram[0x84:0x86] = b"\x00\x20"
    memory.ram[0x83] = 0xFF
    # Stop at the initializer's wait for a real IRQ. We supply those ticks.
    call(cpu, 0x71B8, end=0x7266)
    cpu.stPopWord()
    memory.ram[0x80] = number

    stream = PacketStream()
    for _ in range(30_000):
        call(cpu, 0x6E03)
        period = int.from_bytes(memory.ram[0x6E31:0x6E33], "little")
        # The first tick also carries MUDR's initial mixer and volume writes.
        # Later ticks contain only the changes to those starting registers.
        stream.tick(period, memory.writes)
        memory.writes.clear()
        if memory.ram[0x80] == memory.ram[0x82] == 0:
            # All native scores use the two secondary chips. The original
            # three-voice selections leave the primary right chip silent.
            expected_chips = {0, 2, 3} if phasor else {0, 1}
            if not expected_chips.issubset(memory.chips_with_volume):
                raise ValueError(f"Missing AY volume in Ultima V track {number}")
            return stream.finish()
    raise ValueError(f"Ultima V track {number} did not finish")


def write_u5_music(program: Path, output: Path):
    # MUSIC loads MUIN at $6800, the address used by MUDR for the envelopes.
    driver = bytearray(0x10000)
    for filename, address, expected in FILES:
        data = (program / filename).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Unexpected Ultima V music source: {filename}")
        driver[address:address + len(data)] = data
    menu = (program / "MUSIC#068000").read_bytes()
    if sha256(menu).hexdigest() != "8570a9c86bdfea8cf121c857f97177cbfbc0b6b32c50a69b880c2e2f74abdc90":
        raise ValueError("Unexpected Ultima V music menu")
    mockingboard_tracks = []
    phasor_tracks = []
    # Each 33-byte row at $918B has a title, $E0, and an instrument name.
    # MUSIC maps these rows to driver selectors 1..15 in display order.
    for number in range(1, 16):
        start = 0x118B + 33 * (number - 1)
        raw = menu[start:start + 33].split(b"\xE0")[0]
        title = bytes(c & 0x7F for c in raw).decode("ascii")
        for prefix, tracks, native in (("U5", mockingboard_tracks, False),
                                       ("P5", phasor_tracks, True)):
            basename = f"{prefix}.{number:02d}"
            (output / f"{basename}#06BD00").write_bytes(record_song(driver, number, native))
            tracks.append((title, basename))
    return mockingboard_tracks, phasor_tracks
