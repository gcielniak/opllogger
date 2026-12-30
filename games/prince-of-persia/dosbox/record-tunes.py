#!/usr/bin/env python3
"""Record the Prince of Persia tunes as VGM files in DOSBox, several at a time.

  record-tunes.py GAMEDIR OUTDIR              all 22 tunes
  record-tunes.py GAMEDIR OUTDIR 24 56        only tunes 24 and 56

GAMEDIR is the folder with PRINCE.EXE. It is not changed.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
# Seconds that each tune lasts, as listed by POPTUNE
LENGTHS = {24: 4, 25: 3, 26: 14, 27: 12, 28: 8, 29: 6, 30: 4, 32: 8, 33: 3, 35: 11, 36: 15, 37: 4, 39: 19, 40: 7,
           41: 14, 43: 4, 50: 15, 52: 30, 53: 17, 54: 25, 55: 17, 56: 118}
EXTRA = 10      # The start of the game, and a silence after the tune
CYCLES = 60000  # As fast as a Pentium: on a slow PC, waiting for the OPL2 makes the music slower


def main():
    parser = argparse.ArgumentParser(description="Record the Prince of Persia tunes in DOSBox")
    parser.add_argument("game", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("tunes", type=int, nargs="*", help="tune numbers, 24 to 56 (default: all)")
    parser.add_argument("--jobs", type=int, default=os.cpu_count(), help="tunes to record at the same time")
    args = parser.parse_args()
    if any(n not in LENGTHS for n in args.tunes):
        parser.error("the tunes are " + ", ".join(map(str, LENGTHS)))
    if not any(f.name.upper() == "PRINCE.EXE" for f in args.game.glob("*")):
        parser.error(f"no PRINCE.EXE in {args.game}")

    def record(tune):
        # The music starts with the game, so DOS waits for a key until the recording is on
        wait = LENGTHS[tune] + EXTRA
        run = subprocess.run([sys.executable, ROOT / "dosbox" / "record.py", game,
                              "-o", args.output / f"TUNE{tune}.vgm",
                              "--run", "pause", "--run", f"call POPTUNE.BAT {tune}", "--run", "PRINCE",
                              "--cycles", str(CYCLES),
                              "--steps", f"wait 2, start, key Return, wait {wait}, stop"],
                             capture_output=True, text=True)
        print(run.stdout + run.stderr, end="", flush=True)
        return run.returncode

    with tempfile.TemporaryDirectory() as work:
        game = Path(work) / "game"
        shutil.copytree(args.game, game)
        shutil.copyfile(HERE.parent / "capture" / "POPTUNE.BAT", game / "POPTUNE.BAT")
        if subprocess.run([sys.executable, HERE.parent / "make-tunes.py", game]).returncode:
            sys.exit(1)
        with ThreadPoolExecutor(max(args.jobs or 1, 1)) as pool:
            failed = sum(code != 0 for code in pool.map(record, args.tunes or sorted(LENGTHS, key=LENGTHS.get)[::-1]))
    sys.exit(f"{failed} recordings failed" if failed else 0)


if __name__ == "__main__":
    main()
