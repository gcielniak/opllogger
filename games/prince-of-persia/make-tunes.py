#!/usr/bin/env python3
"""Make the TUNES folder used by POPTUNE.BAT from your copy of Prince of Persia.

  python make-tunes.py GAMEDIR              writes GAMEDIR/TUNES/24.DAT to 56.DAT
  python make-tunes.py GAMEDIR -o FOLDER    writes them to another folder

The game plays its main theme first, tune 54 in MIDISND2.DAT. Each file made here is a copy of
that file with another tune added, and the main theme's entry in its table points to it.
"""
import argparse
import struct
import sys
from pathlib import Path

import pop2vgm

FIRST = 10000           # Tune 24 is resource 10024
THEME = FIRST + 54
MAX_SIZE = 60000        # The game reads the table's place as 16 bits


def swap(sounds, tune):
    """Return MIDISND2.DAT with the tune, as (length, bytes with their checksum), as main theme."""
    table, _ = struct.unpack_from("<IH", sounds, 0)
    count = struct.unpack_from("<H", sounds, table)[0]
    result = bytearray(sounds[:table] + tune + sounds[table:])
    struct.pack_into("<I", result, 0, table + len(tune))
    for i in range(count):
        entry = table + len(tune) + 2 + 8 * i
        if struct.unpack_from("<H", result, entry)[0] == THEME:
            struct.pack_into("<IH", result, entry + 2, table, len(tune) - 1)
            break
    else:
        raise pop2vgm.PopError("no main theme in MIDISND2.DAT")
    if len(result) > MAX_SIZE:
        raise pop2vgm.PopError("MIDISND2.DAT gets too big")
    return bytes(result)


def make_tunes(game):
    """Return {tune number: file}."""
    try:                    # Another tune may be in MIDISND2.DAT now
        second = pop2vgm.find_file(game, "MIDISND2.ORG")
    except pop2vgm.PopError:
        second = pop2vgm.find_file(game, "MIDISND2.DAT")
    tunes = {}
    for path in pop2vgm.find_file(game, "MIDISND1.DAT"), second:
        for number, data in pop2vgm.read_dat(path).items():
            if number - FIRST in pop2vgm.NAMES:
                tunes[number - FIRST] = bytes([0xFF - sum(data) & 0xFF]) + data
    missing = sorted(set(pop2vgm.NAMES) - set(tunes))
    if missing:
        raise pop2vgm.PopError(f"the game has no tune {', '.join(map(str, missing))}")
    sounds = Path(second).read_bytes()
    return {number: swap(sounds, tunes[number]) for number in sorted(tunes)}


def main():
    parser = argparse.ArgumentParser(description="Make the TUNES folder for POPTUNE.BAT")
    parser.add_argument("game", type=Path, help="folder with PRINCE.EXE")
    parser.add_argument("-o", "--output", type=Path, help="default: TUNES in the game's folder")
    args = parser.parse_args()
    try:
        files = make_tunes(args.game)
        output = args.output or args.game / "TUNES"
        output.mkdir(parents=True, exist_ok=True)
        for number, data in files.items():
            (output / f"{number}.DAT").write_bytes(data)
    except (pop2vgm.PopError, OSError, struct.error) as error:
        sys.exit(f"make-tunes: {error}")
    print(f"{len(files)} tunes written to {output}")


if __name__ == "__main__":
    main()
