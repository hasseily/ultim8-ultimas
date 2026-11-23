"""Package the approved native title screen assets."""

from pathlib import Path


ASSETS = Path(__file__).resolve().parents[1] / "assets"


def write_title_assets(folder):
    for extension, size in (("hgr", 8192), ("shr", 32768), ("3200", 78336)):
        asset = ASSETS / f"title.{extension}"
        data = asset.read_bytes()
        if len(data) != size:
            raise ValueError(f"{asset.name} must contain {size} bytes")
        if extension == "3200":
            if any(data[0x7E00:0x8000]):
                raise ValueError(f"{asset.name} needs a black standard palette while loading")
            # Both fields use 320-mode pixels and separate $A000 palettes.
            for start, bank in ((0, 1), (39168, 0)):
                control = bytes((1, bank, 0, 0xA0, 0xB3, 0xB2, 0xB0, 0xB0))
                if data[start + 0x7DF8 : start + 0x7E00] != control:
                    raise ValueError(f"{asset.name} has an incompatible Brooks field")
        (folder / f"TITLE.{extension.upper()}#060000").write_bytes(data)
