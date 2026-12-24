"""Build a bootable Ultim8 Ultimas ProDOS HDV from local source media."""

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from akalabeth import import_akalabeth
from import_saves import verify_import_layout, write_import_manifest
from menu_art import write_menu_art
from music_u3 import write_u3_music
from music_u4 import write_u4_music
from music_u5 import write_u5_music
from title import write_title_assets
from ultima1_1981 import import_ultima1_1981
from ultima1_1986 import use_local_player_save
from ultima2 import import_ultima2
from ultima2_dos import import_ultima2_dos, EDITIONS
from ultima3 import clear_roster_marker, import_ultima3_player, label_ultimore, SCENARIOS
from ultima4 import finish_tracks, import_ultima4
from ultima5 import import_ultima5

ROOT = Path(__file__).resolve().parents[1]
SYSTEM_SHA256 = "398d333cb2ab92df9f8bb2cf64b946f2567116910eb8359cf4bdee5d4194f0fa"
PORTS_SHA256 = "d517eeb3de10c24f01c8569717c5bbd031aa714264b7087893750c7dcb4a8ca9"
U1_PROGRAM_SHA256 = "e8e42962a3cb0035cf23175e00065a680cca7954bf82958eec566b01993af469"
U1_PLAYER_SHA256 = "24852125d6971fafb2e29260da66478134644f824cdf0f95abb105da01305ca8"
PORTS = {
    "Ultima.I": "U1.SYSTEM",
    "Ultima.III": "LOADER.SYSTEM",
    "Ultima.IV": "LOADER.SYSTEM",
    "Ultima.V": "LOADER.SYSTEM",
}


def verify(path, expected):
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if digest != expected:
        raise ValueError(f"Unexpected SHA-256 for {path}")


def execute(tool, *args):
    arguments = [arg.as_posix() if isinstance(arg, Path) else str(arg) for arg in args]
    result = subprocess.run([str(tool), *arguments],
                            cwd=ROOT, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    if result.returncode or re.search(r"\b(?:Error\s*:|Error\(s\)\s*:\s*[1-9])",
                                      result.stdout, re.IGNORECASE):
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout


def cadius_extract(cadius, disk, path, folder):
    execute(cadius, "EXTRACTFILE", disk, path, folder, "--quiet")
    matches = list(folder.glob(path.rsplit("/", 1)[1] + "#*"))
    if len(matches) != 1:
        raise ValueError(f"Expected one extracted file: {path}")
    return matches[0].read_bytes()


def write_jukebox_index(path, groups):
    """Each game has a track count, a table of title/path pairs and a heading."""
    lines = [f"jukebox_game_count = {len(groups)}", "jukebox_games:"]
    for game, (_, tracks, native) in enumerate(groups):
        lines += [f"    .byte {len(tracks)}", f"    .word tracks_{game}, game_{game}"]
        lines.append(f"    .byte {int(native)}")
    for game, (name, tracks, _) in enumerate(groups):
        lines += [f'game_{game}: .asciiz "{name}"', f"tracks_{game}:"]
        for song in range(len(tracks)):
            lines.append(f"    .word title_{game}_{song}, path_{game}_{song}")
        for song, (title, basename) in enumerate(tracks):
            lines += [f'title_{game}_{song}: .asciiz "{title}"',
                      f'pathname path_{game}_{song}, "/U8/JUKEBOX/{basename}"']
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def build(args, work):
    def run(*values):
        return execute(args.cadius, *values)

    def assemble_driver(name):
        obj = work / f"{name}.o"
        binary = work / f"{name}.bin"
        execute("ca65", "-o", obj, f"src/{name}.s")
        execute("ld65", "-t", "none", "-o", binary, obj)
        return binary.read_bytes()

    verify(args.system, SYSTEM_SHA256)
    verify(args.ports, PORTS_SHA256)
    verify(args.u1_program, U1_PROGRAM_SHA256)
    verify(args.u1_player, U1_PLAYER_SHA256)
    port_image = work / "Ports.hdv"
    with ZipFile(args.ports) as archive, archive.open("8-bit Games.hdv") as source:
        with port_image.open("wb") as target:
            shutil.copyfileobj(source, target)

    image = work / "Ultim8-Ultimas.hdv"
    volume = "/U8/"
    run("CREATEVOLUME", image, "U8", "8192KB")
    with image.open("r+b") as target, args.system.open("rb") as source:
        target.write(source.read(1024))

    system = work / "System"
    system.mkdir()
    prodos = system / "PRODOS#FF0000"
    prodos.write_bytes(cadius_extract(args.cadius, args.system,
                                     "/PRODOS.2.4.3/PRODOS", work))
    basic_system = cadius_extract(args.cadius, args.system,
                                  "/PRODOS.2.4.3/BASIC.SYSTEM", work)
    games = work / "Games"
    games.mkdir()
    import_ultima2(ROOT / "originals/Ultima 2/Ultima II - re-release (1989)",
                   games, work, run)

    run("EXTRACTFOLDER", port_image, "/EIGHTBIT.GAMES/PRODOSHACKGAMES/U/Ultima.V",
        games, "--quiet")
    ultima5 = work / "UltimaV.April"
    transfer_reader = work / "u5transfer.bin"
    execute("ca65", "-o", work / "u5transfer.o", "src/u5_transfer.s")
    execute("ld65", "-C", "src/u5_transfer.cfg",
            "-o", transfer_reader, work / "u5transfer.o")
    import_ultima5(ROOT / "originals/Ultima 5/Ultima V (12-APR-88)", ultima5,
                   games / "Ultima.V", work, run, transfer_reader.read_bytes(),
                   assemble_driver("u5_driver"))
    run("EXTRACTFOLDER", port_image, "/EIGHTBIT.GAMES/PRODOSHACKGAMES/U/Ultima.III",
        games, "--quiet")
    jukebox = work / "Jukebox"
    jukebox.mkdir()
    u5_stereo, u5_phasor = write_u5_music(ultima5 / "ULTIMA5", jukebox)
    groups = [
        ("Ultima III", write_u3_music(games / "Ultima.III", jukebox), False),
        ("Ultima IV", write_u4_music(ROOT / "originals/Ultima 4/Ultima IV", jukebox), False),
        ("Ultima V (Mockingboard)", u5_stereo, False),
        ("Ultima V (Phasor)", u5_phasor, True),
    ]
    write_jukebox_index(work / "jukebox_tracks.inc", groups)
    write_import_manifest(work / "import_manifest.inc")
    music_player = system / "MENU.MUSIC#060C00"
    execute("ca65", "-o", work / "music.o", "src/music.s")
    execute("ld65", "-C", "src/music.cfg", "-o", music_player, work / "music.o")
    (work / "music_size.inc").write_text(
        f"MUSIC_PLAYER_BYTES = {music_player.stat().st_size}\n", encoding="ascii",
    )

    launcher = system / "ULTIM8.SYSTEM#FF2000"
    write_menu_art(work, games / "PRGM/HTXT#065000")
    execute("ca65", "-I", "src", "-I", work, "--bin-include-dir", work,
            "-o", work / "launcher.o", "src/launcher.s")
    linked = work / "launcher.bin"
    launcher_labels = work / "launcher.labels"
    execute("ld65", "-C", "src/launcher.cfg", "-o", linked,
            "-Ln", launcher_labels, work / "launcher.o")
    sizes = {label: int(address, 16) for _, address, label in map(
        str.split, launcher_labels.read_text().splitlines()
    )}
    importer_size = sizes[".__IMPORTER_SIZE__"]
    editor_size = sizes[".__EDITOR_SIZE__"]
    code = linked.read_bytes()
    editor_end = len(code) - importer_size
    editor_start = editor_end - editor_size
    launcher.write_bytes(code[:editor_start])
    (system / "EXTRAS#066000").write_bytes(code[editor_start:editor_end])
    (system / "IMPORT#066000").write_bytes(code[editor_end:])
    (system / "IMPORT.STATE#060000").write_bytes(bytes(512))
    write_title_assets(system)
    run("ADDFOLDER", image, volume, system, "--quiet")
    run("CREATEFOLDER", image, volume + "JUKEBOX", "--quiet")
    run("ADDFOLDER", image, volume + "JUKEBOX/", jukebox, "--quiet")

    akalabeth = games / "Akalabeth"
    import_akalabeth(ROOT / "originals/Ultima 0 - Akalabeth/akalabeth/game.dsk",
                     akalabeth, basic_system)
    run("CREATEFOLDER", image, volume + "AKALABETH", "--quiet")
    run("ADDFOLDER", image, volume + "AKALABETH/", akalabeth, "--quiet")

    ultima1_1981 = games / "U1.1981"
    import_ultima1_1981(args.u1_program, args.u1_player, ultima1_1981, basic_system)
    run("CREATEFOLDER", image, volume + "U1.1981", "--quiet")
    run("ADDFOLDER", image, volume + "U1.1981/", ultima1_1981, "--quiet")

    for folder in ("PRGM", "PLY", "GALAC"):
        run("CREATEFOLDER", image, volume + folder, "--quiet")
        run("ADDFOLDER", image, volume + folder + "/", games / folder, "--quiet")

    u2_loader = work / "u2dos.bin"
    u2_labels = work / "u2dos.labels"
    execute("ca65", "-o", work / "u2dos.o", "src/u2dos.s")
    execute("ld65", "-C", "src/u2dos.cfg", "-o", u2_loader, "-Ln", u2_labels, work / "u2dos.o")
    labels = {name.removeprefix("."): int(address, 16)
              for _, address, name in map(str.split, u2_labels.read_text().splitlines())}
    for folder in EDITIONS:
        import_ultima2_dos(ROOT / "originals/Ultima 2", games / folder, u2_loader.read_bytes(), labels)
        run("CREATEFOLDER", image, volume + folder, "--quiet")
        run("ADDFOLDER", image, volume + folder + "/", games / folder, "--quiet")

    for folder, loader in PORTS.items():
        roster_staged = False
        if folder == "Ultima.V":
            game = ultima5
        elif folder == "Ultima.III":
            game = games / folder
        else:
            run("EXTRACTFOLDER", port_image, f"/EIGHTBIT.GAMES/PRODOSHACKGAMES/U/{folder}",
                games, "--quiet")
            game = games / folder
        if folder == "Ultima.I":
            use_local_player_save(game)
        if folder == "Ultima.III":
            source = ROOT / "originals/Ultima 3"
            for name, label in SCENARIOS.items():
                scenario = games / name
                shutil.copytree(game, scenario)
                scenario_roster_staged = import_ultima3_player(
                    source / f"Ultimore - {label} (woz-a-day collection)" / f"Ultimore - {label}.woz",
                    scenario,
                )
                label_ultimore(scenario, label)
                run("CREATEFOLDER", image, volume + name, "--quiet")
                run("ADDFOLDER", image, volume + name + "/", scenario, "--quiet")
                if scenario_roster_staged:
                    clear_roster_marker(image, name)
            roster_staged = import_ultima3_player(
                source / "Ultima III/Ultima III side B.woz", game
            )
        if folder == "Ultima.IV":
            sector_reader = work / "u4sector.bin"
            execute("ca65", "-o", work / "u4sector.o", "src/u4_sector.s")
            execute("ld65", "-t", "none", "--start-addr", "0x0A7F",
                    "-o", sector_reader, work / "u4sector.o")
            ultima4_tracks = import_ultima4(ROOT / "originals/Ultima 4/Ultima IV",
                                           game, sector_reader.read_bytes(),
                                           assemble_driver("u4_driver"))
        if not list(game.glob(loader + "#FF*")):
            raise ValueError(f"Missing {loader} in {folder}")
        run("CREATEFOLDER", image, volume + folder, "--quiet")
        run("ADDFOLDER", image, volume + folder + "/", game, "--quiet")
        if roster_staged:
            clear_roster_marker(image, folder)
        if folder == "Ultima.IV":
            finish_tracks(image, ultima4_tracks)

    verify_import_layout(image)
    print(run("CHECKVOLUME", image))
    image.replace(args.output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cadius", default="cadius", help="Path to Cadius 1.4.5 or later")
    parser.add_argument("--system", type=Path, default=ROOT / "inputs/ProDOS_2_4_3.po")
    parser.add_argument("--ports", type=Path, default=ROOT / "inputs/8-bit_Games.zip")
    parser.add_argument("--u1-program", type=Path, default=ROOT / "inputs/ultima_1.dsk")
    parser.add_argument("--u1-player", type=Path, default=ROOT / "inputs/ultima_2.dsk")
    parser.add_argument("--output", type=Path, default=ROOT / "build/Ultim8-Ultimas.hdv")
    parser.add_argument("--replace", action="store_true", help="Replace an existing image")
    args = parser.parse_args()
    args.system = args.system.resolve()
    args.ports = args.ports.resolve()
    args.u1_program = args.u1_program.resolve()
    args.u1_player = args.u1_player.resolve()
    args.output = args.output.resolve()
    if args.output.exists() and not args.replace:
        parser.error(f"{args.output} already exists. Use --replace to overwrite its saves.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ultim8-", dir=args.output.parent) as temporary:
        build(args, Path(temporary))
    print(args.output)


if __name__ == "__main__":
    main()
