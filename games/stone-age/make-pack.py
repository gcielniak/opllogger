#!/usr/bin/env python3
"""Make the Stone Age VGM pack from recordings of the 8 tunes, in the order of SATUNE.

  python make-pack.py dosbox -s "DOSBox 0.74-3" TUNE01.vgm TUNE02.vgm ... TUNE08.vgm
  python make-pack.py real-pc -s "PicoMEM ISA card in a real PC" OPL00052.LOG ... OPL00059.LOG

A folder counts as all its .vgm, .vgz and .LOG files, sorted by name. The first argument is
the folder for the pack: 8 looping .vgz files, a playlist and a text file with the lengths.
Each recording must go on for a few seconds after the tune has started again.
"""
import argparse
import datetime
import gzip
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import oplcompare  # noqa: E402
import oplpack  # noqa: E402
import opllog2vgm  # noqa: E402

GAME = "Stone Age"
COMPOSER = "Thomas Detert"
DRUMS = 5
# Names from the game's jukebox, and the seconds until the tune starts again
TUNES = (
    ("Stardust Falling", 98.43),
    ("Bone and Stone", 144.13),
    ("Plastic Age", 210.92),
    ("Autumn Storm", 117.76),
    ("The Dragon's Tale", 210.92),
    ("No Choice Left", 140.61),
    ("Wildlife", 216.19),
    ("The Golden Valley", 168.74),
)

TEXT = """***********************************************
* VGM music package                           *
* http://vgmrips.net/                         *
***********************************************
Game name:           Stone Age
System:              IBM PC/AT
OS:                  DOS
Music hardware:      Adlib/SoundBlaster
                     (YM3812)

Music author:        Thomas Detert
Game developer:      Stonehenge Soft Art
Game publisher:      Eclipse Software Design
Game release date:   1992

Package created by:  {creator}
Package version:     1.00

Song list, in jukebox order:
Song name                           Length:
                                    Total  Loop
{songs}

{total}


Notes:
The song titles are from the game's jukebox.
Recorded with:
{source}


Package history:
1.00 {date} {creator}: Initial release.
"""


def separate_setup(writes):
    """The driver silences the channels, then the drums, just before the first row of a tune. Move everything up to
    there one second back, as the two can be too close to tell apart by their times."""
    writes = [w for w in writes if w[1] not in opllog2vgm.TIMER_REGS]
    first = next((n for n, note in oplpack.key_ons(writes) if oplpack.can_be_heard(note)), 0)
    silence = [(reg, 0) for reg in range(0xB0, 0xB6)]
    ends = [n + 6 for n in range(first - 5) if [w[1:] for w in writes[n:n + 6]] == silence]
    if not ends:
        raise ValueError("the start of the tune is missing")
    end = ends[-1]
    if [reg for _, reg, _ in writes[end:end + DRUMS]] == [0xBD] * DRUMS:
        end += DRUMS
    return [(time - 1, reg, value) for time, reg, value in writes[:end]] + writes[end:]


def main():
    parser = argparse.ArgumentParser(description="Make the Stone Age VGM pack from 8 recordings")
    parser.add_argument("output", type=Path, help="folder for the pack")
    parser.add_argument("recordings", type=Path, nargs="+", help="the 8 recordings in order, or their folder")
    parser.add_argument("-s", "--source", required=True, help="how they were recorded, for the text file")
    parser.add_argument("--creator", default="", help="name of the person who made the pack")
    args = parser.parse_args()
    files = []
    for path in args.recordings:
        files += sorted(f for f in path.iterdir() if f.suffix.lower() in (".vgm", ".vgz", ".log")) \
            if path.is_dir() else [path]
    if len(files) != len(TUNES):
        parser.error(f"{len(files)} recordings, but there are {len(TUNES)} tunes")

    args.output.mkdir(parents=True, exist_ok=True)
    names, songs, total = [], [], 0
    for number, (file, (title, seconds)) in enumerate(zip(files, TUNES), 1):
        name = f"{number:02} {title}.vgz"
        tags = {"title": title, "game": GAME, "system": "IBM PC/AT", "composer": COMPOSER, "date": "1992",
                "creator": args.creator, "notes": f"Jukebox: F{number}"}
        try:
            cut = oplpack.cut(separate_setup(oplcompare.read_file(file)), one_pass=seconds)
        except (OSError, EOFError, ValueError) as error:
            sys.exit(f"{file}: {error}")
        (args.output / name).write_bytes(gzip.compress(oplpack.make_vgm(*cut, tags), 9, mtime=0))
        length = cut[3]
        print(f"{name}: from {file.name}, {len(cut[0])} writes, {oplpack.length_text(length)}")
        names.append(name)
        songs.append(f"{name[:-4]:35} {oplpack.length_text(length):>5}  {oplpack.length_text(length):>5}")
        total += length
    text = TEXT.format(
        creator=args.creator or "?", songs="\n".join(songs), date=datetime.date.today(), source=args.source,
        total=f"{'Total Length':35} {oplpack.length_text(total):>5}  {oplpack.length_text(2 * total):>5}")
    (args.output / f"{GAME}.txt").write_bytes(text.replace("\n", "\r\n").encode("cp1252"))
    (args.output / f"{GAME}.m3u").write_bytes("".join(name + "\r\n" for name in names).encode("cp1252"))


if __name__ == "__main__":
    main()
