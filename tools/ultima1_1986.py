"""Keep the ProDOS Ultima I remake's save in the game's HDV directory."""

from pathlib import Path


def use_local_player_save(directory: Path) -> None:
    path = directory / "MI.U1#067000"
    data = bytearray(path.read_bytes())
    offset = 0x7E38 - 0x7000
    old = b"/U1.PLAYER/U1.VARS\0\0\0"
    if data[offset:offset + len(old)] != old:
        raise ValueError(f"Unexpected Ultima I player pathname: {path}")
    # Generation, continue and the overworld save call share this string.
    data[offset:offset + len(old)] = b"/U8/ULTIMA.I/U1.VARS\0"
    path.write_bytes(data)
