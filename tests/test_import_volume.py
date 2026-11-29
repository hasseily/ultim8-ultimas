"""Exercise the physical-unit reader against both same-name U8 release images."""

from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import unittest

from py65.devices.mpu65c02 import MPU


ROOT = Path(__file__).resolve().parents[1]
MLI = 0xBF00
BOOT_UNIT = 0x70
SOURCE_UNIT = 0xF0


def word(buffer, offset):
    return int.from_bytes(buffer[offset:offset + 2], "little")


def entry_offset(disk, path):
    block = 2
    for name in path.split("/"):
        while block:
            base = block * 512
            for offset in range(base + 4, base + 474, 39):
                length = disk[offset] & 15
                if disk[offset + 1:offset + 1 + length] == name.encode():
                    break
            else:
                block = word(disk, base + 2)
                continue
            block = word(disk, offset + 17)
            break
        else:
            raise AssertionError(f"Missing test fixture file: {path}")
    return offset


class VolumeReaderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "reader.s").write_text(
                '.setcpu "65C02"\n.macpack longbranch\nMLI = $BF00\n'
                'import_boot_unit: .byte $70\n.include "import_volume.inc"\n',
                encoding="ascii")
            run(["ca65", "-g", "-I", str(ROOT / "src"), "reader.s"], cwd=work, check=True)
            run(["ld65", "-t", "none", "--start-addr", "0x6000", "-Ln", "labels",
                 "-o", "reader.bin", "reader.o"], cwd=work, check=True)
            cls.rom = (folder / "reader.bin").read_bytes()
            cls.labels = {name.removeprefix("."): int(value, 16) for _, value, name in
                          map(str.split, (folder / "labels").read_text().splitlines())}
        cls.boot = (ROOT / "releases/U8Ultima-1.0.1.hdv").read_bytes()
        cls.source = (ROOT / "releases/U8Ultima-1.0.hdv").read_bytes()

    def setUp(self):
        self.mem = bytearray(65536)
        self.mem[0x6000:0x6000 + len(self.rom)] = self.rom
        self.cpu = MPU(memory=self.mem)
        self.disk = bytearray(self.source)
        self.devices = {BOOT_UNIT: self.boot, SOURCE_UNIT: self.disk}
        self.reads = []
        self.io_error = 0

    def call(self, routine, a, x=0):
        cpu, mem = self.cpu, self.mem
        cpu.pc, cpu.a, cpu.x, cpu.sp = self.labels[routine], a, x, 0xFF
        cpu.stPushWord(0xDFFF)
        for _ in range(100_000):
            if cpu.pc == 0xE000:
                return cpu.a if cpu.p & cpu.CARRY else 0
            if cpu.pc != MLI:
                cpu.step()
                continue
            ret = cpu.stPopWord() + 1
            self.assertEqual(mem[ret], 0x80, "source reader must only issue READ_BLOCK")
            params = word(mem, ret + 1)
            unit, buffer, block = mem[params + 1], word(mem, params + 2), word(mem, params + 4)
            self.assertEqual(mem[params], 3)
            self.assertNotEqual(unit, BOOT_UNIT)
            self.reads.append(block)
            payload = self.devices[unit][block * 512:(block + 1) * 512]
            self.assertEqual(len(payload), 512)
            if self.io_error:
                cpu.a, cpu.p = self.io_error, cpu.p | cpu.CARRY
            else:
                mem[buffer:buffer + 512] = payload
                cpu.a, cpu.p = 0, cpu.p & ~cpu.CARRY
            cpu.pc = ret + 3
        self.fail(f"{routine} stalled at ${cpu.pc:04X}")

    def open(self, path):
        data = path.encode("ascii")
        self.mem[0x1800:0x1801 + len(data)] = bytes([len(data)]) + data
        return self.call("iv_open", 0, 0x18)

    def test_duplicate_names_and_sparse_roster(self):
        self.assertEqual(self.call("iv_probe", BOOT_UNIT | 1), 0x4B)
        self.assertFalse(self.reads)
        self.assertEqual(self.call("iv_probe", SOURCE_UNIT | 1), 0)
        self.assertEqual(self.open("/U8/ULTIMA.IV/BRITANNIA/PRTY"), 0)
        self.assertEqual(self.call("iv_read", 0), 0)
        # These bytes are $88,$9E on the boot disk, $91,$91 on the source.
        self.assertEqual(self.mem[0x9800:0x9802], b"\x91\x91")
        self.assertEqual(self.call("iv_read", 1), 0x4C)

        self.assertEqual(self.open("U3.EGYPT/ULTIMA3/ROST"), 0)
        self.assertEqual(word(self.mem, self.labels["iv_eof"]), 1280)
        before = len(self.reads)
        self.assertEqual(self.call("iv_read", 0), 0)
        self.assertEqual(self.mem[0x9800:0x9A00], bytes(512))
        self.assertEqual(len(self.reads), before)
        self.assertEqual(self.disk, self.source)

    def test_missing_or_damaged_source(self):
        self.assertEqual(self.call("iv_probe", SOURCE_UNIT), 0)
        self.assertEqual(self.open("NO.DIR/SAVE"), 0x44)
        self.assertEqual(self.open("ULTIMA.IV/NO.FILE"), 0x46)
        self.io_error = 0x27
        self.assertEqual(self.open("ULTIMA.IV/BRITANNIA/PRTY"), 0x27)
        self.io_error = 0
        # Make the second root directory block point to itself.
        second = word(self.disk, 2 * 512 + 2) * 512
        self.disk[second + 2:second + 4] = (second // 512).to_bytes(2, "little")
        self.assertEqual(self.open("NO.FILE"), 0x4B)
        self.disk[2 * 512 + 0x24] = 14   # Invalid entries per block.
        self.assertEqual(self.call("iv_probe", SOURCE_UNIT), 0x4B)

    def test_bad_file_metadata_and_index(self):
        self.assertEqual(self.call("iv_probe", SOURCE_UNIT), 0)
        party = "ULTIMA.IV/BRITANNIA/PRTY"
        offset = entry_offset(self.disk, party)
        # A seedling cannot contain 513 bytes, and must have a key block.
        self.disk[offset + 21:offset + 24] = (513).to_bytes(3, "little")
        self.assertEqual(self.open(party), 0x4B)
        self.disk[offset + 21:offset + 24] = (32).to_bytes(3, "little")
        self.disk[offset + 17:offset + 19] = bytes(2)
        self.assertEqual(self.open(party), 0x4B)

        roster = "U3.EGYPT/ULTIMA3/ROST"
        index = word(self.disk, entry_offset(self.disk, roster) + 17)
        for invalid in (2, index, len(self.disk) // 512):
            self.disk[index * 512] = invalid & 255
            self.disk[index * 512 + 256] = invalid >> 8
            self.assertEqual(self.open(roster), 0)
            self.assertEqual(self.call("iv_read", 0), 0x4B)


if __name__ == "__main__":
    unittest.main()
