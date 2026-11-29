"""Run the assembled journal/replay engine with injectable ProDOS I/O faults."""

from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import unittest

from py65.devices.mpu65c02 import MPU


ROOT = Path(__file__).resolve().parents[1]
JOURNAL = "/U8/IMPORT.STATE"
HERO = "/U8/GAME/HERO"
MAP = "/U8/GAME/MAP"
HARNESS = """
.setcpu "65C02"
.macpack longbranch
MLI = $BF00
IV_DATA = $9800
import_boot_unit: .byte $70
iv_unit: .byte $F0
iv_open: rts
iv_read: rts
iv_aux: .word 0
iv_type: .byte 6
iv_eof: .res 3
boot_only: clc
boot_restore: rts
.include "import_copy.inc"
import_editions: .word groups
groups: .word directory, files, 0
directory: .asciiz "GAME"
files: .word 4, 0
    .byte 6, "HERO", 0
    .word 1025, 0
    .byte 6, "MAP", 0
    .word 0
"""


class TransactionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "test.s").write_text(HARNESS, encoding="ascii")
            run(["ca65", "-g", "-I", str(ROOT / "src"), "test.s"], cwd=work, check=True)
            run(["ld65", "-t", "none", "--start-addr", "0x6000", "-Ln", "labels",
                 "-o", "test.bin", "test.o"], cwd=work, check=True)
            cls.code = (folder / "test.bin").read_bytes()
            cls.labels = {name.removeprefix("."): int(address, 16) for _, address, name in
                          map(str.split, (folder / "labels").read_text().splitlines())}

    def setUp(self):
        self.source = {HERO: b"SAVE", MAP: bytes(range(205)) * 5}
        self.dest = {name: bytearray(len(data)) for name, data in self.source.items()}
        self.dest[JOURNAL] = bytearray(512)
        self.fail_write = None
        self.space = 100
        self.target_writes = []
        self.reboot()

    def reboot(self):
        self.mem = bytearray(65536)
        self.mem[0x6000:0x6000 + len(self.code)] = self.code
        self.cpu = MPU(memory=self.mem)
        self.refs = {}

    def number(self, addr, length=2):
        return int.from_bytes(self.mem[addr:addr + length], "little")

    def put_number(self, addr, value, length=2):
        self.mem[addr:addr + length] = value.to_bytes(length, "little")

    def path(self, address):
        size = self.mem[address]
        return self.mem[address + 1:address + 1 + size].decode("ascii")

    def mli(self, command, p):
        m = self.mem
        if command in (0xC4, 0xC8):  # GET_FILE_INFO and OPEN
            path = self.path(self.number(p + 1))
            m[0xBF30] = 0x70
            if path == "/U8" and command == 0xC4:
                self.put_number(p + 5, 200)
                self.put_number(p + 8, 200 - self.space)
                return 0
            if path not in self.dest:
                return 0x46
            if command == 0xC4:
                m[p + 3:p + 7] = bytes((0xC3, 6, 0, 0))
                # MAP has one unused block in its sapling; replay needs space.
                self.put_number(p + 8, 3 if path == MAP else 1)
            else:
                self.assertNotIn(path, [name for name, _ in self.refs.values()])
                ref = next(i for i in range(1, 9) if i not in self.refs)
                self.refs[ref] = (path, 0)
                m[p + 5] = ref
            return 0

        ref = m[p + 1]
        path, mark = self.refs[ref]
        data = self.dest[path]
        if command == 0xCC:
            del self.refs[ref]
        elif command == 0xCE:
            mark = self.number(p + 2, 3)
            self.assertLessEqual(mark, len(data))
            self.refs[ref] = (path, mark)
        elif command == 0xD0:
            del data[self.number(p + 2, 3):]
        elif command == 0xD1:
            self.put_number(p + 2, len(data), 3)
        elif command in (0xCA, 0xCB):
            address = self.number(p + 2)
            size = self.number(p + 4)
            if command == 0xCA:
                self.assertLessEqual(mark + size, len(data))
                m[address:address + size] = data[mark:mark + size]
            else:
                if path == self.fail_write:
                    # A device can fail after writing part of a requested block.
                    data[mark:mark + 1] = m[address:address + 1]
                    return 0x27
                data[mark:mark + size] = m[address:address + size]
                if path != JOURNAL:
                    self.target_writes.append(path)
            self.refs[ref] = (path, mark + size)
            self.put_number(p + 6, size)
        else:
            self.fail(f"Unexpected MLI call ${command:02X}")
        return 0

    def call(self, name):
        cpu = self.cpu
        cpu.pc, cpu.sp, cpu.a = self.labels[name], 0xFF, 0
        cpu.stPushWord(0xDFFF)
        for _ in range(500_000):
            if cpu.pc == 0xE000:
                self.assertFalse(self.refs)
                return cpu.a if cpu.p & cpu.CARRY else 0
            if cpu.pc == self.labels["iv_open"]:
                self.filename = self.path(cpu.a + (cpu.x << 8))
                data = self.source[self.filename]
                self.put_number(self.labels["iv_eof"], len(data), 3)
            elif cpu.pc == self.labels["iv_read"]:
                offset = 512 * cpu.a
                data = self.source[self.filename][offset:offset + 512]
                self.mem[0x9800:0x9A00] = data.ljust(512, b"\0")
            elif cpu.pc == 0xBF00:
                args = cpu.stPopWord() + 1
                cpu.a = self.mli(self.mem[args], self.number(args + 1))
                if cpu.a:
                    cpu.p |= cpu.CARRY
                else:
                    cpu.p &= ~cpu.CARRY
                cpu.pc = args + 3
                continue
            else:
                cpu.step()
                continue
            cpu.p &= ~cpu.CARRY
            cpu.step()          # RTS from the source-reader stub
        self.fail(f"Importer stalled at ${cpu.pc:04X}")

    def test_reboot_with_source_removed(self):
        self.fail_write = MAP
        self.assertEqual(self.call("import_copy_edition"), 0x27)
        self.assertEqual(self.dest[JOURNAL][0], 0xA5)
        self.assertEqual(self.dest[HERO], self.source[HERO])
        wanted, self.source = self.source, {}
        self.reboot()
        self.fail_write = None
        self.assertEqual(self.call("import_resume"), 0)
        self.assertEqual(self.dest[MAP], wanted[MAP])
        self.assertEqual(self.dest[JOURNAL], bytes(512))

    def test_damaged_journal(self):
        self.fail_write = HERO
        self.assertEqual(self.call("import_copy_edition"), 0x27)
        self.dest[JOURNAL][514] ^= 1
        self.fail_write = None
        self.assertEqual(self.call("import_resume"), 0x4B)
        self.assertFalse(self.target_writes)
        self.assertEqual(self.dest[JOURNAL][0], 0xA5)

    def test_insufficient_space_for_sparse_replay(self):
        self.space = 0
        self.assertEqual(self.call("import_copy_edition"), 0x48)
        self.assertFalse(self.target_writes)
        self.assertEqual(self.dest[JOURNAL], bytes(512))

    def test_unchanged_edition_and_abandoned_staging(self):
        self.dest[JOURNAL].extend(bytes(9000))
        self.assertEqual(self.call("import_resume"), 0)
        self.assertEqual(self.dest[JOURNAL], bytes(512))
        self.assertEqual(self.call("import_copy_edition"), 0)
        self.target_writes.clear()
        self.assertEqual(self.call("import_copy_edition"), 0)
        self.assertFalse(self.target_writes)
        self.assertEqual(self.dest[JOURNAL], bytes(512))


if __name__ == "__main__":
    unittest.main()
