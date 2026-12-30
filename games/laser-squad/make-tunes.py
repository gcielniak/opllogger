#!/usr/bin/env python3
"""Make the TUNES folder used by LSQTUNE.BAT from your copy of Laser Squad.

  python make-tunes.py GAMEDIR              writes GAMEDIR/TUNES/1.ETD to 16.ETD
  python make-tunes.py GAMEDIR -o FOLDER    writes them to another folder

The title screen always starts FRONTEND.ETD at position 0, and some tunes start
in the middle of a file. So the table of positions is rotated, and the jump
commands in the tracks are changed to match. ETD-FORMAT.md describes the format.
"""
import argparse
import sys
from pathlib import Path

MAX_SIZE = 30000        # What the title screen can load
TABLE, TABLE_SIZE = 468, 256 * 9
TRACKS = 2782
JUMP = 126

# File, first position, and for the tunes inside INTRO3.EXE: offset and size
TUNES = (
    ("FRONTEND.ETD", 0),
    ("INT1GRA/INTROMUS.ETD", 1),
    ("INT1GRA/INTROMUS.ETD", 14),
    ("INT1GRA/INTROMUS.ETD", 30),
    ("INT1GRA/INTROMUS.ETD", 39),
    ("INT1GRA/INTROMUS.ETD", 26),
    ("INT2GRA/INT2MUS.ETD", 1),
    ("INT2GRA/INT2MUS.ETD", 11),
    ("INT2GRA/INT2MUS.ETD", 23),
    ("INT2GRA/INT2MUS.ETD", 30),
    ("INTRO3.EXE", 0, 0x20E30, 4830),
    ("INTRO3.EXE", 0, 0x2210E, 4446),
    ("INTRO3.EXE", 0, 0x2326C, 4190),
    ("SELECT.ETD", 0),
    ("PICKSTUF.ETD", 0),
    ("VICTORY.ETD", 1),
)


def find(folder, name):
    """Find a file, in upper or lower case."""
    path = folder
    for part in name.split("/"):
        path = next((p for p in path.iterdir() if p.name.upper() == part), None) if path.is_dir() else None
        if path is None:
            sys.exit(f"{name} is not in {folder}")
    return path


def check(etd, name, size=None):
    """Stop if this does not look like a tune file of the expected version."""
    tracks, rest = divmod(len(etd) - TRACKS, 128)
    if (len(etd) > MAX_SIZE or tracks < 1 or rest or (size and len(etd) != size)
            or max(etd[TABLE:TABLE + 9 * 40]) >= tracks
            or not all(0x20 <= c <= 0x7E for c in etd[:7])):
        sys.exit(f"{name} is not the expected version")


def start_at(etd, start):
    """Return the tune file changed so that position `start` becomes position 0."""
    etd = bytearray(etd)
    table = etd[TABLE:TABLE + TABLE_SIZE]
    etd[TABLE:TABLE + TABLE_SIZE] = table[9 * start:] + table[:9 * start]
    for i in range(TRACKS, len(etd), 2):
        if etd[i + 1] >> 1 == JUMP:
            etd[i] = (etd[i] - start) % 256
    return bytes(etd)


def tune(game, number):
    name, start, *part = TUNES[number - 1]
    if number == 1 and any(p.name.upper() == "FRONTEND.ORG" for p in game.iterdir()):
        name = "FRONTEND.ORG"       # Another tune may be in FRONTEND.ETD now
    data = find(game, name).read_bytes()
    if part:
        offset, size = part
        data = data[offset:offset + size]
        check(data, name, size)
    else:
        check(data, name)
    return start_at(data, start)


def main():
    parser = argparse.ArgumentParser(description="Make the TUNES folder for LSQTUNE.BAT")
    parser.add_argument("game", type=Path, help="folder with LASER.EXE")
    parser.add_argument("-o", "--output", type=Path, help="default: TUNES in the game's folder")
    args = parser.parse_args()
    if not args.game.is_dir():
        parser.error(f"no folder {args.game}")
    files = [tune(args.game, n) for n in range(1, len(TUNES) + 1)]
    output = args.output or args.game / "TUNES"
    output.mkdir(parents=True, exist_ok=True)
    for number, data in enumerate(files, 1):
        (output / f"{number}.ETD").write_bytes(data)
    print(f"{len(files)} tunes written to {output}")


if __name__ == "__main__":
    main()
