"""Capture two AY chips and pack their timer ticks for the launcher player."""


class MusicMemory:
    """64 KB workspace with two slot-4 Mockingboard AY buses."""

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
                if register > 13:
                    raise ValueError(f"Unexpected AY register {register}")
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
    raise ValueError(f"Music routine ${address:04X} stalled at ${cpu.pc:04X}")


class PacketStream:
    """One-byte delays, optional VIA T1 latch, and ordered AY writes."""

    def __init__(self):
        self.data = bytearray()
        self.block = bytearray()
        self.delay = 0
        self.period = None

    def _packet(self, writes, period):
        count = len(writes) // 2
        if len(writes) % 2 or count > 127:
            raise ValueError("Invalid number of AY writes in a tick")
        packet = bytearray((self.delay, count))
        if period != self.period:
            packet[1] |= 0x80
            packet.extend(period.to_bytes(2, "little"))
            self.period = period
        packet.extend(writes)
        # Reserve the last byte for a continuation ($FE) or end marker ($FF).
        if len(self.block) + len(packet) >= 512:
            self.data.extend((self.block + b"\xFE").ljust(512, b"\0"))
            self.block.clear()
        self.block.extend(packet)
        self.delay = 0

    def tick(self, period, writes):
        if writes or period != self.period or self.delay == 253:
            self._packet(writes, period)
        self.delay += 1

    def finish(self):
        if self.period is None:
            raise ValueError("Empty AY track")
        # The player starts the next pass one tick after the final packet.
        if self.delay > 1:
            self.delay -= 1
            self._packet(b"", self.period)
        return bytes(self.data + (self.block + b"\xFF").ljust(512, b"\0"))
