#!/usr/bin/env python3
"""Make the Laser Squad VGM pack from recordings of the 16 tunes, in the order of LSQTUNE.

  python make-pack.py dosbox -s "DOSBox 0.74-3" TUNE01.vgm TUNE02.vgm ... TUNE16.vgm
  python make-pack.py real-pc -s "PicoMEM ISA card in a real PC" OPL00035.LOG ... OPL00051.LOG

A folder counts as all its .vgm, .vgz and .LOG files, sorted by name. The first argument is
the folder for the pack: 16 looping .vgz files, a playlist and a text file with the lengths.
"""
import argparse
import datetime
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import oplpack  # noqa: E402

GAME = "Laser Squad"
COMPOSER = "Matt Furniss"
# The game does not name its tunes: these names come from where each one plays, or its file name
TITLES = (
    "Title Screen",
    *(f"The Assassins - Intro {n}" for n in range(1, 6)),
    *(f"Moonbase Assault - Intro {n}" for n in range(1, 5)),
    "Rescue from the Mines - Intro",
    "The Cyber Hordes - Intro",
    "Paradise Valley - Intro",
    "Selection",
    "Equipment",
    "Victory",
)

TEXT = """***********************************************
* VGM music package                           *
* http://vgmrips.net/                         *
***********************************************
Game name:           Laser Squad
System:              IBM PC/AT
OS:                  DOS
Music hardware:      AdLib/SoundBlaster
                     (YM3812)

Music author:        Matt Furniss
Game developer:      Krisalis Software
Game publisher:      Krisalis Software
Game release date:   1992

Package created by:  {creator}
Package version:     1.00

Song list:
Song name                           Length:
                                    Total  Loop
{songs}

{total}


Notes:
{notes}


Package history:
1.00 {date} {creator}: Initial release.
"""


def wrap(text, width=48):
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + 1 + len(word) > width:
            lines.append("")
        lines[-1] += (" " if lines[-1] else "") + word
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Make the Laser Squad VGM pack from 16 recordings")
    parser.add_argument("output", type=Path, help="folder for the pack")
    parser.add_argument("recordings", type=Path, nargs="+", help="the 16 recordings in order, or their folder")
    parser.add_argument("-s", "--source", required=True, help="how they were recorded, for the text file")
    parser.add_argument("--creator", default="", help="name of the person who made the pack")
    args = parser.parse_args()
    files = []
    for path in args.recordings:
        files += sorted(f for f in path.iterdir() if f.suffix.lower() in (".vgm", ".vgz", ".log")) \
            if path.is_dir() else [path]
    if len(files) != len(TITLES):
        parser.error(f"{len(files)} recordings, but there are {len(TITLES)} tunes")

    args.output.mkdir(parents=True, exist_ok=True)
    names, songs, total, total_loop = [], [], 0, 0
    for number, (file, title) in enumerate(zip(files, TITLES), 1):
        name = f"{number:02} {title}.vgz"
        tags = {"title": title, "game": GAME, "system": "IBM PC/AT", "composer": COMPOSER, "date": "1992",
                "creator": args.creator}
        try:
            writes, loop, length = oplpack.pack(file, args.output / name, tags)
        except (OSError, EOFError, ValueError) as error:
            sys.exit(f"{file}: {error}")
        print(f"{name}: from {file.name}, {len(writes)} writes, {oplpack.length_text(length)}, "
              + (f"loop {loop:.2f} s" if loop else "no loop"))
        names.append(name)
        songs.append(f"{name[:-4]:35} {oplpack.length_text(length):>5}  "
                     + (f"{oplpack.length_text(loop):>5}" if loop else "    -"))
        total += length
        total_loop += length + (loop or 0)
    text = TEXT.format(
        creator=args.creator or "?", songs="\n".join(songs), date=datetime.date.today(),
        total=f"{'Total Length':35} {oplpack.length_text(total):>5}  {oplpack.length_text(total_loop):>5}",
        notes=wrap(f"Recorded with: {args.source}.") + "\n\n"
        + wrap("The game does not name its tunes. The names say where each one plays, or come from its file name."))
    (args.output / f"{GAME}.txt").write_bytes(text.replace("\n", "\r\n").encode("cp1252"))
    (args.output / f"{GAME}.m3u").write_bytes("".join(name + "\r\n" for name in names).encode("cp1252"))


if __name__ == "__main__":
    main()
