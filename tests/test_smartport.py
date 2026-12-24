"""Exercise both SmartPort patches and the original block routines in py65."""

from io import BytesIO
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
import unittest

from py65.devices.mpu65c02 import MPU

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from disks import find_entry
import ultima4
import ultima5


def word(data, offset):
    return int.from_bytes(data[offset:offset + 2], "little")


class DriverCases:
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as work:
            source = ROOT / f"src/{cls.name.lower()}_driver.s"
            run(["ca65", "-o", "driver.o", source], cwd=work, check=True)
            run(["ld65", "-t", "none", "-o", "driver.bin", "driver.o"], cwd=work, check=True)
            cls.driver = (Path(work) / "driver.bin").read_bytes()
        disk = (ROOT / "releases/U8Ultima-1.0.2.hdv").read_bytes()

        def block(n):
            return disk[n * 512:(n + 1) * 512]

        def read_file(entry):
            data = block(word(entry, 17))
            if entry[0] >> 4 == 2:
                data = b"".join(block(lo + 256 * hi) for lo, hi in zip(data[:256], data[256:]))
            return data[:word(entry, 21)]

        image = BytesIO(disk)
        cls.directory = word(find_entry(image, 2, cls.folder), 17)
        cls.original = read_file(find_entry(image, cls.directory, cls.name))
        cls.loader = cls.port.patch_loader(cls.original, cls.driver)
        if cls.name == "U5":
            program = word(find_entry(image, cls.directory, "ULTIMA5"), 17)
            cls.dos = read_file(find_entry(image, program, "DINKEYDOS"))

    def prepare(self, device, vector, unit=4, dispatch=0xC70D, original=False):
        mem = self.mem = bytearray(65536)
        cpu = self.cpu = MPU(memory=mem)
        loader = self.original if original else self.loader
        mem[0x800:0x800 + len(loader)] = loader
        i = device >> 4
        addr = 0xBF10 + 2 * i
        mem[addr:addr + 2] = vector.to_bytes(2, "little")
        mem[0xC7FF] = 0x0A
        if vector in (0xFD08, 0xFCE6):
            base = 0xFD6E if vector == 0xFD08 else 0xFD51
            mem[base + i] = dispatch & 255
            mem[base + 15 + i] = dispatch >> 8
            mem[0xD6EF + i] = unit
        mem[0xFDFF] = 0xF0  # ProDOS 8 v2.0.3, read as a ROM offset by 1.0.2
        cpu.sp = 0xFF
        self.enter(device)

    def until(self, pc):
        for _ in range(4000):
            if self.cpu.pc == pc:
                return
            self.cpu.step()
        self.fail(f"Expected ${pc:04X}, ended at ${self.cpu.pc:04X}")

    def test_release_jumps_inside_prodos_instead_of_calling_smartport(self):
        self.prepare(0xC0, 0xFD08, original=True)
        # Drive 1 at the same logical slot also uses the remapper.
        self.mem[0xBF18:0xBF1A] = b"\x08\xFD"
        self.install()
        self.issue(1)
        self.until(0xFDF0)

    def test_direct_slot_keeps_drive_bit_in_devadr_index(self):
        for device in (0x70, 0xF0):
            with self.subTest(device=device):
                self.prepare(device, 0xC70A)
                self.install()
                self.issue(1)
                self.until(0xC70A)
                self.assertEqual(self.mem[0x42:0x48], bytes([1, device, 0, 0xD6, 0x99, 0x1E]))

    def test_remapped_read_and_write_survive_takeover(self):
        for vector, device, unit in ((0xFD08, 0xC0, 4), (0xFCE6, 0x40, 3)):
            with self.subTest(vector=vector):
                self.prepare(device, vector, unit)
                self.install()
                for cmd, error in ((1, 0), (2, 0x2B), (2, 0)):
                    self.issue(cmd)
                    self.until(0xC70D)
                    cpu = self.cpu
                    inline = cpu.stPopWord() + 1
                    self.assertEqual(self.mem[inline], cmd)
                    p = word(self.mem, inline + 1)
                    self.assertEqual(self.mem[p:p + 7], bytes([3, unit, 0, 0xD6, 0x99, 0x1E, 0]))
                    cpu.pc = inline + 3
                    cpu.a = error
                    cpu.p = cpu.p | cpu.CARRY if error else cpu.p & ~cpu.CARRY
                    self.until(0x20AE)
                    self.assertEqual(cpu.sp, 0xFF)
                    self.assertEqual((cpu.a, bool(cpu.p & cpu.CARRY)), (error, bool(error)))

    def test_remapped_slot_and_unit_come_from_the_selected_device(self):
        # The other drive at the same logical slot has a different mapping.
        self.prepare(0xC0, 0xFD08, unit=6, dispatch=0xC55A)
        self.mem[0xBF18:0xBF1A] = b"\x08\xFD"
        self.mem[0xFD6E + 4], self.mem[0xFD7D + 4] = 0x0D, 0xC7
        self.mem[0xD6EF + 4] = 3
        self.mem[0xC5FF] = 0x57
        self.install()
        if self.name == "U5":
            self.assertEqual(self.cpu.x, 0x50)
        self.issue(1)
        self.until(0xC55A)
        self.assertEqual(self.mem[0x43], 6)

    def test_unknown_driver_and_bad_tables_stop_before_takeover(self):
        for vector, unit, entry in ((0xFD00, 4, 0xC70D), (0xFD08, 0, 0xC70D),
                                    (0xFCE6, 4, 0xC70A), (0xFCE6, 4, 0xFE0D)):
            with self.subTest(vector=vector, unit=unit, entry=entry):
                self.prepare(0xC0, vector, unit, entry)
                self.until(0xFDED)  # first character of the error message

    def test_patch_requires_known_loader_and_fits_in_reserved_space(self):
        self.assertLessEqual(len(self.loader), self.limit)
        with self.assertRaises(ValueError):
            self.port.patch_loader(self.original[:-1], self.driver)
        with self.assertRaises(ValueError):
            self.port.patch_loader(self.original, self.driver + bytes(self.limit))


class U4DriverTest(DriverCases, unittest.TestCase):
    folder, name, port, limit = "ULTIMA.IV", "U4", ultima4, 2048

    def enter(self, device):
        self.mem[0x0AAF] = device
        self.cpu.stPush(device & 0x70)
        self.cpu.pc = 0x088E

    def install(self):
        # Run all four page copies including the one that overwrites DEVADR.
        self.until(0xB9AD)
        self.assertEqual(self.cpu.y, 0)
        self.assertEqual(self.cpu.stPopWord(), 0x08C1)
        self.assertEqual(self.cpu.sp, 0xFF)
        self.mem[0x0800:0x1000] = bytes(2048)
        self.mem[0xFC00:0xFE00] = bytes(512)

    def issue(self, command):
        self.mem[0x42] = command
        self.mem[0x44:0x46] = b"\x00\xD6"
        self.cpu.a, self.cpu.x = 0x1E, 0x99
        self.cpu.stPushWord(0x20AD)
        self.cpu.pc = 0xBFB8


class U5DriverTest(DriverCases, unittest.TestCase):
    folder, name, port, limit = "ULTIMA.V", "U5", ultima5, 512

    def enter(self, device):
        self.mem[0x8F8:0x8FA] = self.directory.to_bytes(2, "little")
        self.mem[0x2000:0x3200] = self.dos
        self.cpu.stPush(device)
        self.cpu.stPush(device & 0x70)
        self.cpu.pc = 0x08C4

    def install(self):
        self.until(0x2000)
        self.assertEqual(self.cpu.sp, 0xFF)
        self.assertEqual(self.mem[0x20A4], self.directory & 255)
        self.assertEqual(self.mem[0x20A8], self.directory >> 8)
        # DinkeyDOS replaces the language card contents. No further
        # access to the ProDOS unit or dispatch tables is possible.
        self.mem[0xD000:0xE000] = self.mem[0x2200:0x3200]
        self.mem[0xFC00:0xFE00] = bytes(512)

    def issue(self, command):
        self.mem[0x70:0x72] = b"\x99\x1E"
        self.mem[0x75:0x78] = bytes([0, 0xD6, command])
        self.cpu.stPushWord(0x20AD)
        self.cpu.pc = 0xD363
