"""Read DOS 3.3 images and locate entries on ProDOS volumes."""

from pathlib import Path
from typing import BinaryIO

BLOCK_SIZE = 512


def find_entry(image: BinaryIO, directory: int, name: str) -> bytes:
    name_bytes = name.encode("ascii")
    visited = set()
    while directory and directory not in visited:
        visited.add(directory)
        image.seek(directory * BLOCK_SIZE)
        block = image.read(BLOCK_SIZE)
        if len(block) != BLOCK_SIZE:
            break
        for offset in range(4, BLOCK_SIZE - 39 + 1, 39):
            entry = block[offset:offset + 39]
            if entry[0] >> 4 in (1, 2, 3, 0xD) and entry[1:1 + (entry[0] & 0xF)] == name_bytes:
                return entry
        directory = int.from_bytes(block[2:4], "little")
    raise ValueError(f"Missing ProDOS entry: {name}")


def read_disk(source: Path) -> bytes:
    data = source.read_bytes()
    if len(data) != 35 * 16 * 256:
        raise ValueError(f"Expected a 140 KB DOS-order image: {source}")
    return data


def dos_to_prodos(source: Path) -> bytes:
    data = read_disk(source)
    order = (0, *range(14, 0, -1), 15)
    return b"".join(
        data[start + sector * 256:start + (sector + 1) * 256]
        for start in range(0, len(data), 4096)
        for sector in order
    )


def dos_catalog(image: bytes, vtoc_sector=0):
    def sector(track, number):
        if track >= 35 or number >= 16:
            raise ValueError(f"Invalid DOS track/sector {track}/{number}")
        position = (track * 16 + number) * 256
        return image[position:position + 256]

    track, number = sector(17, vtoc_sector)[1:3]
    catalog_sectors = set()
    while track:
        if vtoc_sector and (track, number) == (17, vtoc_sector):
            break
        if (track, number) in catalog_sectors:
            raise ValueError("DOS catalog loop")
        catalog_sectors.add((track, number))
        catalog = sector(track, number)
        for offset in range(11, 256, 35):
            entry = catalog[offset:offset + 35]
            if entry[0] in (0, 255):
                continue
            name = bytes(c & 0x7F for c in entry[3:33]).decode("ascii").rstrip()
            data = bytearray()
            ts_track, ts_number = entry[:2]
            ts_sectors = set()
            while ts_track:
                if (ts_track, ts_number) in ts_sectors:
                    raise ValueError(f"DOS track/sector list loop: {name}")
                ts_sectors.add((ts_track, ts_number))
                linked = sector(ts_track, ts_number)
                start = int.from_bytes(linked[5:7], "little") * 256
                for index, (t, s) in enumerate(zip(linked[12::2], linked[13::2])):
                    if (t, s) == (0, 0):
                        continue
                    position = start + index * 256
                    end = position + 256
                    if end > len(data):
                        data.extend(bytes(end - len(data)))
                    data[position:end] = sector(t, s)
                ts_track, ts_number = linked[1:3]
            yield name, entry[2] & 0x7F, bytes(data)
        track, number = catalog[1:3]
