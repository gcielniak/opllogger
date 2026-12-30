#!/usr/bin/env python3
"""Make Laser Squad's AdLib music right on fast PCs.

  python fix-delays.py GAMEDIR            fix the game's programs, keeping the originals as .ORG
  python fix-delays.py GAMEDIR -o FOLDER  write the fixed programs to another folder instead

The OPL2 chip needs a pause after each write. The game times a loop to find how
long to wait, but keeps only 8 bits of the result, so on a fast PC the pause is
far too short and the chip misses writes. This replaces the two waiting loops
by the usual method, which works at any speed: read the port 6 times after a
register number and 35 times after a value.
"""
import argparse
import re
import sys
from pathlib import Path

PROGRAMS = ("SQUAD.EXE", "INTRO1.EXE", "INTRO2.EXE", "INTRO3.EXE")
# push cx / mov cx,[count] / loop $ / pop cx / ret, twice: after a register number, then after a value
OLD = re.compile(rb"\x51\x8B\x0E..\xE2\xFE\x59\xC3\x51\x8B\x0E..\xE2\xFE\x59\xC3", re.S)


def wait(reads):
    """push cx / mov cx,reads / in al,dx / loop / pop cx / ret"""
    return bytes([0x51, 0xB9, reads, 0, 0xEC, 0xE2, 0xFD, 0x59, 0xC3])


NEW = wait(6) + wait(35)


def fix(data, name):
    """Return the fixed program, or None if it is fixed already."""
    found = list(OLD.finditer(data))
    if not found and data.count(NEW) == 1:
        return None
    if len(found) != 1:
        sys.exit(f"{name} is not the expected version, nothing was changed")
    return data[:found[0].start()] + NEW + data[found[0].end():]


def main():
    parser = argparse.ArgumentParser(description="Fix the AdLib delays of Laser Squad for fast PCs")
    parser.add_argument("game", type=Path, help="folder with LASER.EXE")
    parser.add_argument("-o", "--output", type=Path, help="folder for the fixed programs (default: change the game)")
    args = parser.parse_args()
    if not args.game.is_dir():
        parser.error(f"no folder {args.game}")
    files = {f.name.upper(): f for f in args.game.iterdir()}
    missing = [name for name in PROGRAMS if name not in files]
    if missing:
        sys.exit(f"{', '.join(missing)} not in {args.game}")
    old = {name: files[name].read_bytes() for name in PROGRAMS}
    new = {name: fix(data, name) for name, data in old.items()}
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
    for name in PROGRAMS:
        if args.output:
            (args.output / name).write_bytes(new[name] or old[name])
        elif new[name]:
            files[name].with_suffix(".ORG").write_bytes(old[name])
            files[name].write_bytes(new[name])
        print(f"{name}: {'fixed' if new[name] else 'was fixed already'}")


if __name__ == "__main__":
    main()
