"""Decode standard 16-sector WOZ2 data disks into DOS 3.3 sector order."""

from pathlib import Path
from struct import unpack_from
from zlib import crc32

DOS_ORDER = (0, 7, 14, 6, 13, 5, 12, 4, 11, 3, 10, 2, 9, 1, 8, 15)
GCR = {byte: value for value, byte in enumerate(bytes.fromhex(
    "96 97 9A 9B 9D 9E 9F A6 A7 AB AC AD AE AF B2 B3 "
    "B4 B5 B6 B7 B9 BA BB BC BD BE BF CB CD CE CF D3 "
    "D6 D7 D9 DA DB DC DD DE DF E5 E6 E7 E9 EA EB EC "
    "ED EE EF F2 F3 F4 F5 F6 F7 F9 FA FB FC FD FE FF"
))}


def unframe(bits):
    """Ignore leading zeroes before each Disk II byte latch."""
    two_revolutions = bits + bits
    position = 0
    while position <= len(two_revolutions) - 8:
        if two_revolutions[position] == "1":
            yield int(two_revolutions[position:position + 8], 2)
            position += 8
        else:
            position += 1


def decode_data(encoded):
    values = []
    checksum = 0
    for byte in encoded:
        if byte not in GCR:
            return None
        checksum ^= GCR[byte]
        values.append(checksum)
    if checksum:
        return None
    data = bytearray(256)
    for index in range(256):
        low = (values[index % 86] >> (2 * (index // 86))) & 3
        data[index] = (values[index + 86] << 2) | ((low & 1) << 1) | (low >> 1)
    return bytes(data)


def decode_track(bits, track):
    nibbles = bytes(unframe(bits))
    sectors = {}
    start = 0
    while len(sectors) < 16:
        address = nibbles.find(b"\xD5\xAA\x96", start)
        if address < 0 or address + 11 > len(nibbles):
            break
        start = address + 3
        volume, number, sector, checksum = (
            ((nibbles[index] & 0x55) << 1) | (nibbles[index + 1] & 0x55)
            for index in range(start, start + 8, 2)
        )
        if number != track or sector >= 16 or (volume ^ number ^ sector) != checksum:
            continue
        data = nibbles.find(b"\xD5\xAA\xAD", start + 8, start + 57)
        if data < 0 or data + 346 > len(nibbles):
            continue
        decoded = decode_data(nibbles[data + 3:data + 346])
        if decoded is not None:
            sectors[DOS_ORDER[sector]] = decoded
    if len(sectors) != 16:
        raise ValueError(f"WOZ track {track} has {len(sectors)} readable sectors")
    return b"".join(sectors[sector] for sector in range(16))


def read_woz2_disk(source: Path) -> bytes:
    data = source.read_bytes()
    if data[:8] != b"WOZ2\xFF\x0A\x0D\x0A":
        raise ValueError(f"Expected a WOZ2 disk: {source}")
    checksum, = unpack_from("<I", data, 8)
    if checksum and crc32(data[12:]) != checksum:
        raise ValueError(f"WOZ checksum mismatch: {source}")
    chunks = {}
    offset = 12
    while offset + 8 <= len(data):
        tag, size = unpack_from("<4sI", data, offset)
        offset += 8
        if offset + size > len(data):
            raise ValueError(f"Truncated WOZ chunk: {source}")
        chunks[tag] = (offset, size)
        offset += size
    if offset != len(data):
        raise ValueError(f"Truncated WOZ chunk header: {source}")

    tmap, map_size = chunks[b"TMAP"]
    tracks, track_size = chunks[b"TRKS"]
    if map_size != 160 or track_size < 1280:
        raise ValueError(f"Unexpected WOZ track table: {source}")
    disk = bytearray()
    for track in range(35):
        entry = data[tmap + track * 4]
        if entry >= 160:
            raise ValueError(f"Missing WOZ track {track}: {source}")
        block, blocks, count = unpack_from("<HHI", data, tracks + entry * 8)
        start = block * 512
        length = (count + 7) // 8
        if not count or length > blocks * 512 or start + length > tracks + track_size:
            raise ValueError(f"Invalid WOZ track {track}: {source}")
        bits = "".join(f"{byte:08b}" for byte in data[start:start + length])[:count]
        disk.extend(decode_track(bits, track))
    return bytes(disk)
