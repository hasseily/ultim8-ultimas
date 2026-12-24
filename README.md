# Ultim8 Ultimas

One bootable ProDOS HDV for the 8-bit Apple II Ultima games. Use an enhanced
Apple //e with at least 128 KB of RAM and a writable ProDOS block device.
The launcher also supports the Apple IIgs.

## Download version 1.0.3

[Download the ZIP](https://github.com/hasseily/ultim8-ultimas/releases/download/1.0.3/U8Ultima-1.0.3.zip) · [Download the HDV](https://github.com/hasseily/ultim8-ultimas/releases/download/1.0.3/U8Ultima-1.0.3.hdv) · [Release notes and SHA-256 checksums](https://github.com/hasseily/ultim8-ultimas/releases/tag/1.0.3)

The ZIP contains the same bootable HDV as the direct download. Extract it
before use. If you have saved games on an older Ultim8 HDV, keep that
image. Boot the new HDV and use **Extras → Import Saved Games** to bring
your progress forward. [Import instructions](#import-saved-games)

## Start the archive

Boot the Ultim8 HDV as a writable hard disk. Press any
key at the title screen to continue to the High Resolution (HGR) launcher.
Use the arrow keys to move and Return to select. The numbered shortcuts
open games or editions directly. Press X for Extras, C for Credits, or
Esc to return from an edition menu.
To return from a game, reboot from the HDV. Keep the ProDOS volume name
`U8` because Ultima II Trilogy uses it to select its data directories.

You can also start `/U8/ULTIM8.SYSTEM` from another ProDOS disk. Ultima IV
and V support remapped SmartPort drives under ProDOS 8 v2.0.3 and v2.4.3.
If either game reports **Use drive 1**, move the HDV to the first SmartPort
drive and boot from it.

Appletini on the //e uses 320×400 interlaced Brooks SHR when its slot-7
LINTXT interface is available. Apple IIgs, VidHD, and Appletini without
that interface use 320×200 Super Hi-Res. The HGR title shows the centered
logo. The menus, credits, and save editors use full-screen HGR. The build
reads their bitmap font from the 1989 Ultima II program disk in
`originals/`. A few punctuation glyphs come from Appletini Demos to fill
positions the game uses for symbols.

When the launcher detects a stereo Mockingboard, it loops “Stones” from
the April 1988 Ultima V disks on the title screen and menus. Playback
stops when you launch a game.

## Editions

| Edition | Data in the HDV |
| --- | --- |
| Akalabeth | DOS files extracted from `originals/` and launched with ProDOS BASIC.SYSTEM |
| Ultima I, Original (1981) | Program, maps, and graphics from the DOS 3.3 preservation conversion of the 1981 release. BASIC.SYSTEM loads maps and saves from the HDV. |
| Ultima I, The Beginning (1986) | ProDOS edition from Alex Lee’s collection |
| Ultima II, revision 3 (1982) | Files from the three 4am-preserved disks in `originals/`. The game uses native ProDOS file calls. |
| Ultima II, Trilogy (1989) | Program, Player, and Galactic files from `originals/`. The game switches ProDOS directories on the HDV. |
| Ultima II, Beastie DHGR | Files from Beastie’s three disks in `originals/`. The port keeps double hi-res graphics and uses native ProDOS file calls. |
| Ultima III, Exodus | Supplied Player disk data with the ProDOS engine from Alex Lee’s collection |
| Ultimore, Egypt / Pirate World / Slavelords / Spaceship Crash | Maps, dialogue, graphics, and saves extracted from the four supplied WOZ images. Each scenario uses its own directory. |
| Ultima IV, Quest of the Avatar | Disk files, maps, and saves from `originals/` with the ProDOS port's loader and relocated modules |
| Ultima V, Warriors of Destiny (12-Apr-1988) | Files and raw map data from all eight sides in `originals/`. The hard-drive changes cover the loader, DinkeyDOS, and the world-map read in TEMP.SUBS. |

Each Ultima II edition has its own Player and Galactic files. Revision 3 and
Beastie’s edition store the active disk side in the last byte of their
`PLAYER` file so a saved game can reopen the correct map directory.
In Ultima I (1981), confirming a new character replaces the current
character and restores the four world maps. Ultima I (1986) reads and
writes its player save in the game's HDV directory.

Each Ultimore scenario shows its name at the Ultima III opening prompt and
in the options menu. Select **Journey onward** to play the selected scenario.

In Ultima IV, **Journey Onward** resumes Sir Rambo and his companions. Since
version 1.0.1 the bundled party starts at (136, 158), the position on the
supplied Britannia disk. In 1.0 it starts at (145, 145). Choose
**Initiate new game** to replace the bundled party with your own.

In Ultima V, **Create New Character** sets up a new
party. Choose **Transfer from Ultima IV** to start a new Ultima V party using
the lead character from the Ultima IV Britannia save on the HDV. Follow the
game's prompts to convert the character.

## Edit a save

Press **X** for Extras and **P** for Party Editors. Select Ultima I through V
and choose the edition when prompted.
Create and save a character in the game first if the slot is empty. Ultima III
and all four Ultimore scenarios let you edit the active party or the roster.
The roster supplies characters when you form a new party. In Ultima IV and V,
select a character by letter or press S for shared party supplies.

Choose an attribute and enter a decimal value within the displayed range.
Press Return to accept the value, then S to save it or Esc to cancel. Each save
changes the selected field in that edition's save file. The original Apple II
Akalabeth has no character save.

## Import saved games

Version 1.0.3 can import saves from a 1.0, 1.0.1, or 1.0.2 Ultim8 disk.
Choose one edition or import all 12, including the four Ultimore scenarios.
Akalabeth has no disk save.

1. Boot the new, writable Ultim8 Ultimas HDV. Mount the older Ultim8 HDV
   in a second SmartPort drive. For example, use slot 7, drive 1 for the
   new disk and slot 7, drive 2 for the old one. Both volumes can keep
   the name `U8`. The source HDV can be write-protected.
2. Press **X** for Extras and **I** for **Import Saved Games**. Press
   **Return** to find the old disk. If the launcher finds more than one
   source, press **N** to show the next drive and **Return** to select it.
   If the controller only registers drives at startup, mount both HDVs and
   reboot from the new disk.
3. Choose **All 12 editions** or select a game and edition. Check the
   **Read from** and **Write to** drives. Press **I** to replace the
   selected saves on the boot disk, or **Esc** to cancel.
4. Keep both disks mounted until **Import complete** appears. Unmount the
   source before you resume a game so its `/U8` paths select the boot disk.

Import copies the source's current saves, including a default or empty
party if that is what the source contains. Along with characters and
rosters, it copies world data such as the four maps in Ultima I (1981)
and the Player and Galactic maps in Ultima II. Each Ultimore scenario
retains its own party and map.

The launcher checks and stages one edition at a time on the boot disk.
If power is interrupted while it applies an edition, boot the new HDV
again to finish that edition. Recovery uses the copy on the boot disk,
so it can finish with the old disk removed. For an interrupted **All 12
editions** import, mount the source and repeat the import to copy any
remaining editions.

## Play Ultima music

Press **X** for Extras and **M** for Ultima Music. Choose a game and a song.
The jukebox has 53 entries. Ultima III supplies 10, Ultima IV supplies 13,
and Ultima V supplies 15 in each of its two sound-card arrangements.
Use **N** and **P** to change pages when those options appear. Each selection
loops. Press any key to browse while it plays. **Esc** from the game list
returns to Extras and restores “Stones.”

| Game | Selections |
| --- | --- |
| Ultima III | Wanderer, Towne, Lord British's Castle, Dungeons, Combat, Shopping, Exodus' Castle, Rule Britannia, Alive, Ambrosia |
| Ultima IV | Wanderer, Towne, Castle, Dungeon, Combat, Shrines, Shopping, Rule Britannia, Fanfare of Lord British, and four short cues from the Rule Britannia music bank |
| Ultima V | Ultima Theme, Britannic Lands, Cap'n Johne's Hornpipe, Engagement and Melee, Stones, Greyson's Tale, Fanfare for the Virtuous, The Missing Monarch, Villager's Tarantella, Halls of Doom, Worlds Below, Lord Blackthorn, Dream of Lady Nan, Joyous Reunion, Rule Britannia |

Ultima III plays its original three voices through both speakers. Ultima IV
uses the stereo Mockingboard score. **British Fragment 1–4** are the four
short cues selected by **B**, then **2–5**, on the original game's title
screen. The Ultimore scenarios share the Ultima III
music. We found no separate sound-card score in the supplied 8-bit
Akalabeth, Ultima I, or Ultima II editions.

Ultima V has two entries. **Ultima V (Mockingboard)** plays all 15 selections
on a stereo Mockingboard or a Phasor in compatibility mode. **Ultima V
(Phasor)** plays the same selections using the original driver's native
four-chip arrangements. Try **Ultima Theme** to hear eight simultaneous
voices, or **Lord Blackthorn** to hear seven. The player detects the card
and selects native mode when you play a Phasor arrangement.

## Build the HDV

Install Python 3.11 or later, Pillow 10.1 or later, py65 1.2.0, cc65,
and Cadius 1.4.5. The build runs the Ultima III, IV, and V music drivers
in py65. It records the sound-chip register writes and timer periods for
the launcher. Ultima III uses the driver in the supplied ProDOS port.
Ultima IV and V use the drivers and scores from the original program disks.
Put `ca65`, `ld65`, and `cadius` on PATH or pass the path to Cadius with
`--cadius`.

Place the following input files in `inputs/`. The builder checks their
SHA-256 hashes before it extracts files.

- `ProDOS_2_4_3.po` from the 140 KB ProDOS 2.4.3 release. [ProDOS 2.4.3](https://prodos8.com/releases/prodos-243/)
- `8-bit_Games.zip` containing `8-bit Games.hdv`. The reference ports live under `PRODOSHACKGAMES/U/`. [Alex Lee’s 8-bit Games collection](https://www.whatisthe2gs.apple2.org.za/time-out-for-some-8-bit-fun-iigs-style/) · [Download](https://www.whatisthe2gs.apple2.org.za/files/8-bit_Games.zip)
- `ultima_1.dsk` and `ultima_2.dsk` from the DOS 3.3 preservation conversion of the 1981 Ultima I disks. These supply the program and player files for the ProDOS port. [Apple II Asimov archive](https://mirrors.apple2.org.za/ftp.apple.asimov.net/images/games/rpg/ultima/ultima_I/)

```powershell
python tools/build.py
```

Use `--output` to build another copy. The builder requires `--replace`
before it overwrites an existing image and the saves in it.

## Verification

GSSquared reproduced the 1.0.2 Ultima V crash at `00/109B` on an Apple IIgs with
ProDOS 8 v2.0.3 on SmartPort unit 1 and U8 on unit 4. Both Ultima IV and V
mistook the ProDOS remapper for a slot ROM. Version 1.0.3 resolves the
physical unit and firmware entry before either game takes over disk I/O.
The other games and Extras continue to use ProDOS.

All 13 game selections and all three Extras loaded from unit 4 in GSSquared.
Ultima IV resumed Sir Rambo and Ultima V reached its menu on IIgs units
1 through 4 and enhanced //e units 1 and 4. Both games also passed unit 4
tests with ProDOS 8 v2.4.3. On unit 4, Ultima V saved a character transferred
from IV and **Journey Onward** reloaded the new roster after a cold boot.
A separate py65 test ran both loaders against the Appletini SmartPort ROM
with simulated disk reads, writes, and errors.
Physical testing of 1.0.3 on Appletini ONE+ is pending.

On an enhanced //e in GSSquared, 1.0.3 imported all 290 saves from a
1.0.2 test disk with changes in every save file. The source disk checksum
and all 1,054 other files on the destination stayed the same.

In GSSquared on an enhanced //e, a 1.0.2 boot disk imported one edition
and all 12 editions from a second `U8` volume. The all-editions test changed
all 290 save files on a copy of the 1.0 source disk before import. After
import, each destination save matched its source. The source disk checksum
and the contents of all 1,054 other destination files stayed the same.
With two source disks mounted, selecting the 1.0.1 disk on slot 4, drive 1
also imported all 290 files into slot 7, drive 1.
After importing the stock 1.0 Ultima IV save and ejecting the source,
**Journey Onward** resumed Sir Rambo at (145, 145).
Another test interrupted an Ultima IV import after two of its four files
were written. A cold boot with only the destination mounted recovered the
full save before the main menu opened. Physical SmartPort testing of the
save importer is pending.
Run `python -m unittest discover -s tests` for the source-reader and
interrupted-write regression tests.

For 1.0.1, playback tests ran all 53 jukebox entries through a complete
loop in a 65C02 simulation. The sound-chip writes and timer settings
matched the streams on the release disk. An enhanced //e in GSSquared
booted the HDV, opened a party editor, played music from each game, and
returned to the launcher theme. A separate GSSquared Phasor test traced
volume writes to all four chips during “Greyson's Tale” and verified the
return to Mockingboard mode on exit. Physical-card testing of the 1.0.1
jukebox is still pending.

The 1.0.1 image starts with the original Ultima IV Britannia save. Its
`LIST`, `PRTY`, and `ROST` files differ from the save shipped in 1.0.
The other 1,279 files in the game directories match the 1.0 release.

The 8 MiB HDV passes Cadius volume checks. Game tests in GSSquared used
an enhanced //e with the HDV mounted as the only disk. Ultima I (1981) created a
character, entered the outdoor map, saved and reloaded after a reboot.
An in-game position set with the debugger also verified the Montor city
overlay. Ultima II revision 3 and Beastie DHGR created characters, reached
the world map, and saved. Both loaded the original Galactic map 60 byte
for byte from prepared saves and then saved from that map. A flight test
in Beastie DHGR used the debugger to set ship coordinates and verified
the map loads on Earth and Uranus. Ultima II Trilogy created a character
and entered the world. Akalabeth reached the outdoor map. Ultima IV opened
its supplied Britannia save, and Ultimore Pirate World reached its scenario
map. Ultima V created a character, entered the world, moved, and saved to
the HDV. It also imported the Ultima IV lead character and entered the world
with the converted party. A missing Ultima IV roster returned to the
Ultima V menu and preserved its saves.

The Ultima V payload matches 163 files and seven raw data ranges from the
April disks byte for byte. DinkeyDOS, TEMP.SUBS, and TRANSFER contain the HDV
I/O changes. GSSquared boot checks verified the HGR title, standard SHR, and
both Appletini Brooks fields and their line palettes. Each returned to the
HGR menu after a keypress. Save editor checks verified the exact disk
writes for each edition, both Exodus save types in all five scenarios,
and shared party supplies in Ultima IV and V.

## Credits

- **Richard Garriott and Origin Systems** for Ultima.
- **Ken Arnold** for the Ultima scores and **David Watson (Iolo) and
  Kathleen Jones (Gwenno)** for “Stones.”
- **4AM** for disk preservation, Passport, and the Total Replay examples.
- **qkumba** for the ProDOS conversions and the Appletini detection example.
- **Alex Lee** for preserving and documenting the ProDOS ports in 8-bit Games.
- **Beastie** for the Ultima II DHGR edition.
- **John Brooks and the ProDOS team** for ProDOS 2.4.3.

See [third-party notices](THIRD-PARTY-NOTICES.md) for the launcher’s reference code.
