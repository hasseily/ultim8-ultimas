"""Record Stones from the supplied April 1988 Ultima V music driver."""

from hashlib import sha256
from pathlib import Path

from py65.devices.mpu65c02 import MPU


FILES = (
    ("MUFF#060000", 0x2000, "2462eb85420017cf7fe12fbf457eb3a677cd8113efba6ce1d16738f4c99576f1"),
    ("MUIN#067F00", 0x6800, "c6e9d9d64ac832619e31f5509b576a30414d4a3370bdff5427836a5079c47fa2"),
    ("MUDI#066000", 0x6000, "b326008ec2b56ea464d57e849b441ac5360ec0c3f53f1be80125f5fad3e8f420"),
    ("MUDR#066E00", 0x6E00, "a68e69319920a0f42202ed97505e83681261d94e562ac360408863d40dc8fecc"),
)


class MusicMemory:
    """The driver's auxiliary workspace and two Mockingboard AY buses."""

    def __init__(self):
        self.ram = bytearray(0x10000)
        self.port_a = [0, 0]
        self.ay_address = [0, 0]
        self.writes = bytearray()
        self.chips_with_volume = set()

    def __getitem__(self, address):
        # The host calls the IRQ entry once per timer tick.
        return 0x40 if address == 0xC40D else self.ram[address]

    def __setitem__(self, address, value):
        chip = (address >> 7) & 1
        if address in (0xC401, 0xC481):
            self.port_a[chip] = value
        if address in (0xC400, 0xC480):
            if value & 7 == 7:
                self.ay_address[chip] = self.port_a[chip]
            if value & 7 == 6:
                register = self.ay_address[chip]
                if register > 10:
                    raise ValueError("Unexpected AY register in Ultima V music")
                data = self.port_a[chip]
                self.writes.extend((chip * 16 + register, data))
                if 8 <= register <= 10 and data:
                    self.chips_with_volume.add(chip)
        self.ram[address] = value


def call(cpu, address, end=0xE000):
    cpu.pc = address
    cpu.stPushWord(0xDFFF)
    for _ in range(100_000):
        if cpu.pc == end:
            return
        if cpu.memory[cpu.pc] == 0:
            break
        cpu.step()
    raise ValueError(f"Ultima V music routine ${address:04X} stalled at ${cpu.pc:04X}")


def record_stones(program: Path) -> bytes:
    memory = MusicMemory()
    cpu = MPU(memory=memory)
    # MUSIC loads MUIN's instrument envelopes at $6800, overriding the file's
    # $7F00 address. MUDR fetches each envelope relative to $6800.
    for filename, address, expected in FILES:
        data = (program / filename).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Unexpected Ultima V music source: {filename}")
        memory.ram[address:address + len(data)] = data

    # MUSIC's selector maps S at index 6 to driver song 5. Set up one
    # stereo card in slot 4, then supply the MUFF directory and full volume.
    memory.ram[0x0360] = 2
    memory.ram[0x0364] = 1
    call(cpu, 0x6000)
    memory.ram[0x84:0x86] = b"\x00\x20"
    memory.ram[0x83] = 0xFF
    # Stop at the initializer's wait for a real IRQ. We supply those ticks.
    call(cpu, 0x71B8, end=0x7266)
    cpu.stPopWord()
    memory.ram[0x80] = 5

    stream = bytearray()
    block = bytearray()
    delay = 0
    previous_period = None
    for _ in range(10_000):
        memory.writes.clear()
        call(cpu, 0x6E03)
        period = memory.ram[0x6E31:0x6E33]
        if memory.writes or period != previous_period or delay == 253:
            count = len(memory.writes) // 2
            if count > 22:
                raise ValueError("Too many AY writes in an Ultima V music tick")
            packet = bytearray((delay, count))
            if period != previous_period:
                packet[1] |= 0x80
                packet.extend(period)
            packet.extend(memory.writes)
            # Keep whole packets in one block. $FE requests the next block,
            # and $FF marks the end of the tune.
            if len(block) + len(packet) >= 512:
                stream.extend((block + b"\xFE").ljust(512, b"\0"))
                block.clear()
            block.extend(packet)
            previous_period = period
            delay = 0
        if memory.ram[0x80] == memory.ram[0x82] == 0:
            if memory.chips_with_volume != {0, 1}:
                raise ValueError("Missing AY volume changes in Ultima V Stones")
            return bytes(stream + (block + b"\xFF").ljust(512, b"\0"))
        delay += 1
    raise ValueError("Ultima V Stones did not reach the end of the track")


def write_stones(program: Path, system: Path) -> None:
    (system / "STONES#06BD00").write_bytes(record_stones(program))
