#!/usr/bin/env python3
"""Make the Prince of Persia VGM pack from recordings of the 22 tunes, in the order of POPTUNE.

  python make-pack.py dosbox -s "DOSBox 0.74-3" TUNE24.vgm TUNE25.vgm ... TUNE56.vgm
  python make-pack.py real-pc -s "PicoMEM ISA card in a real PC" OPL00002.LOG ... OPL00026.LOG

A folder counts as all its .vgm, .vgz and .LOG files, sorted by name. The first argument is
the folder for the pack: 22 .vgz files, a playlist and a text file with the lengths. The tunes
do not repeat. What the game plays after a tune is left out.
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

GAME = "Prince of Persia"
COMPOSER = "Francis Mechner"
TAIL = 2                # Seconds after the end of a tune, for the last notes to fade
# Names in the order of the pack, with the tune number. All but the last are from the vgmrips pack by nlflint
TUNES = (
    ("Prologue A", 54), ("Prologue B", 55), ("Princess", 50), ("Jaffar", 53), ("Heartbeat", 52), ("Danger", 25),
    ("Accident", 24), ("Potion 1", 33), ("Victory", 37), ("Prince", 41), ("Heartbeat 2", 27), ("Heroic Death", 28),
    ("Potion 2", 30), ("The Shadow", 32), ("Float", 39), ("Timer", 35), ("Tragic End", 36), ("Jaffar2", 29),
    ("Jaffar Dead", 43), ("Embrace", 26), ("Epilogue", 56), ("Cutscene 12 Short Time", 40),
)

TEXT = """***********************************************
* VGM music package                           *
* http://vgmrips.net/                         *
***********************************************
Game name:           Prince of Persia
System:              IBM PC/AT
OS:                  DOS
Music hardware:      Adlib/SoundBlaster
                     (YM3812)

Music author:        Francis Mechner,
                     Michael Barrett
Game developer:      Broderbund
Game publisher:      Broderbund
Game release date:   1990

Package created by:  {creator}
Package version:     1.00

Song list, in approximate game order:
Song name                           Length:
                                    Total  Loop
{songs}

{total}


Notes:
Recorded with:
{source}

Song names and order are from the vgmrips pack
by nlflint, except number 22.


Package history:
1.00 {date} {creator}: Initial release.
"""


def cut(writes):
    """Return the tune for oplpack.make_vgm(). The driver clears all nine channels in a row when a
    tune ends, and also before it starts."""
    writes = [w for w in writes if w[1] not in opllog2vgm.TIMER_REGS]
    # What a DOSBox recording has before the driver starts is not from the game: it lists the state of
    # the chip, with random values for registers that were never written
    begin = [(0x01, 0x00), (0xBD, 0x00), (0x01, 0x20)]
    writes = writes[next((n for n in range(len(writes)) if [w[1:] for w in writes[n:n + 3]] == begin), 0):]
    clear = [(base + n, 0) for n in range(9) for base in (0xA0, 0xB0)]
    heard = [n for n, note in oplpack.key_ons(writes) if oplpack.can_be_heard(note)]
    if not heard:
        raise ValueError("no notes in this recording")
    end = next((n for n in range(heard[0], len(writes)) if [w[1:] for w in writes[n:n + 18]] == clear), None)
    if end is None:
        raise ValueError("the end of the tune is missing")
    last = max(n for n in heard if n < end)
    # The tunes have repeats inside, so no loop is looked for
    return oplpack.cut(writes[:end + 18], min_repeat=float("inf"), tail=writes[end + 17][0] - writes[last][0] + TAIL)


def main():
    parser = argparse.ArgumentParser(description="Make the Prince of Persia VGM pack from 22 recordings")
    parser.add_argument("output", type=Path, help="folder for the pack")
    parser.add_argument("recordings", type=Path, nargs="+", help="the 22 recordings in order, or their folder")
    parser.add_argument("-s", "--source", required=True, help="how they were recorded, for the text file")
    parser.add_argument("--creator", default="", help="name of the person who made the pack")
    args = parser.parse_args()
    files = []
    for path in args.recordings:
        files += sorted(f for f in path.iterdir() if f.suffix.lower() in (".vgm", ".vgz", ".log")) \
            if path.is_dir() else [path]
    if len(files) != len(TUNES):
        parser.error(f"{len(files)} recordings, but there are {len(TUNES)} tunes")
    recordings = dict(zip(sorted(tune for _, tune in TUNES), files))

    args.output.mkdir(parents=True, exist_ok=True)
    names, songs, total = [], [], 0
    for number, (title, tune) in enumerate(TUNES, 1):
        file, name = recordings[tune], f"{number:02} {title}.vgz"
        tags = {"title": title, "game": GAME, "system": "IBM PC/AT", "composer": COMPOSER, "date": "1990",
                "creator": args.creator}
        try:
            tune_writes = cut(oplcompare.read_file(file))
        except (OSError, EOFError, ValueError) as error:
            sys.exit(f"{file}: {error}")
        (args.output / name).write_bytes(gzip.compress(oplpack.make_vgm(*tune_writes, tags), 9, mtime=0))
        length = tune_writes[3]
        print(f"{name}: tune {tune} from {file.name}, {len(tune_writes[0])} writes, {oplpack.length_text(length)}")
        names.append(name)
        songs.append(f"{name[:-4]:35} {oplpack.length_text(length):>5}      -")
        total += length
    text = TEXT.format(
        creator=args.creator or "?", songs="\n".join(songs), date=datetime.date.today(), source=args.source,
        total=f"{'Total Length':35} {oplpack.length_text(total):>5}  {oplpack.length_text(total):>5}")
    (args.output / f"{GAME}.txt").write_bytes(text.replace("\n", "\r\n").encode("cp1252"))
    (args.output / f"{GAME}.m3u").write_bytes("".join(name + "\r\n" for name in names).encode("cp1252"))


if __name__ == "__main__":
    main()
