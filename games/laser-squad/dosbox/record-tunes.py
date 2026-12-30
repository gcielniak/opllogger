#!/usr/bin/env python3
"""Record the Laser Squad tunes as VGM files in DOSBox, several at a time.

  record-tunes.py GAMEDIR OUTDIR              all 16 tunes
  record-tunes.py GAMEDIR OUTDIR 2 5          only tunes 2 and 5

GAMEDIR is the folder with LASER.EXE. It is not changed.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
# Seconds until each tune repeats or stops, as listed by LSQTUNE
LENGTHS = (115, 61, 92, 45, 5, 29, 70, 42, 61, 8, 27, 27, 23, 18, 260, 67)
EXTRA = 35      # A part of the repeat, to find the loop


def main():
    parser = argparse.ArgumentParser(description="Record the Laser Squad tunes in DOSBox")
    parser.add_argument("game", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("tunes", type=int, nargs="*", help="tune numbers, 1 to 16 (default: all)")
    parser.add_argument("--jobs", type=int, default=os.cpu_count(), help="tunes to record at the same time")
    parser.add_argument("--lsqtune", type=Path, default=os.environ.get("LSQTUNE", "LSQTUNE.EXE"),
                        help="place of LSQTUNE.EXE")
    args = parser.parse_args()
    if any(not 1 <= n <= len(LENGTHS) for n in args.tunes):
        parser.error("the tunes are 1 to 16")
    if not any(f.name.upper() == "LASER.EXE" for f in args.game.glob("*")):
        parser.error(f"no LASER.EXE in {args.game}")

    def record(tune):
        wait = LENGTHS[tune - 1] + EXTRA
        run = subprocess.run([sys.executable, ROOT / "dosbox" / "record.py", game,
                              "-o", args.output / f"TUNE{tune:02}.vgm",
                              "--run", f"LSQTUNE {tune}", "--run", "if not errorlevel 1 LASER /NI",
                              "--steps", f"wait 8, start, key 1, wait {wait}, stop"], capture_output=True, text=True)
        print(run.stdout + run.stderr, end="", flush=True)
        return run.returncode

    with tempfile.TemporaryDirectory() as work:
        game = Path(work) / "game"
        shutil.copytree(args.game, game)
        shutil.copyfile(args.lsqtune, game / "LSQTUNE.EXE")
        with ThreadPoolExecutor(max(args.jobs or 1, 1)) as pool:
            failed = sum(code != 0 for code in pool.map(record, args.tunes or range(1, 17)))
    sys.exit(f"{failed} recordings failed" if failed else 0)


if __name__ == "__main__":
    main()
