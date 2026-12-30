#!/usr/bin/env python3
"""Record the Stone Age tunes as VGM files in DOSBox, several at a time.

  record-tunes.py GAMEDIR OUTDIR              all 8 tunes
  record-tunes.py GAMEDIR OUTDIR 2 5          only tunes 2 and 5

GAMEDIR is the folder with STONEAGE.BAT. It is not changed.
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
# Seconds until each tune repeats, as listed by SATUNE
LENGTHS = (98, 144, 211, 118, 211, 141, 216, 169)
EXTRA = 37      # The start of the game, and a part of the repeat


def main():
    parser = argparse.ArgumentParser(description="Record the Stone Age tunes in DOSBox")
    parser.add_argument("game", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("tunes", type=int, nargs="*", help="tune numbers, 1 to 8 (default: all)")
    parser.add_argument("--jobs", type=int, default=os.cpu_count(), help="tunes to record at the same time")
    args = parser.parse_args()
    if any(not 1 <= n <= len(LENGTHS) for n in args.tunes):
        parser.error("the tunes are 1 to 8")
    if not any(f.name.upper() == "STONEAGE.BAT" for f in args.game.glob("*")):
        parser.error(f"no STONEAGE.BAT in {args.game}")

    def record(tune):
        # The music starts with the game, so DOS waits for a key until the recording is on
        wait = LENGTHS[tune - 1] + EXTRA
        run = subprocess.run([sys.executable, ROOT / "dosbox" / "record.py", game,
                              "-o", args.output / f"TUNE{tune:02}.vgm",
                              "--run", "pause", "--run", f"call SATUNE {tune}", "--run", "call STONEAGE",
                              "--steps", f"wait 2, start, key Return, wait {wait}, stop"],
                             capture_output=True, text=True)
        print(run.stdout + run.stderr, end="", flush=True)
        return run.returncode

    with tempfile.TemporaryDirectory() as work:
        game = Path(work) / "game"
        shutil.copytree(args.game, game)
        shutil.copyfile(HERE.parent / "capture" / "SATUNE.BAT", game / "SATUNE.BAT")
        with ThreadPoolExecutor(max(args.jobs or 1, 1)) as pool:
            failed = sum(code != 0 for code in pool.map(record, args.tunes or range(1, 9)))
    sys.exit(f"{failed} recordings failed" if failed else 0)


if __name__ == "__main__":
    main()
