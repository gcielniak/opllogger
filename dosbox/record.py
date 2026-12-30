#!/usr/bin/env python3
"""Run a DOS program in DOSBox without a screen, press keys, and save its music as a VGM file.

  record.py GAMEDIR -o tune.vgm --run "GAME" --steps "wait 5, start, key 1, wait 60, stop"

GAMEDIR is copied first, so your own files are not changed. The steps are:

  wait 5     let the program run for 5 seconds
  key 1      press a key, by its X11 name: 1, Return, Escape, Control_L+c...
  start      start the VGM recording
  stop       stop it, which writes the file
  screen X   save a screenshot as X.png, to see what the program shows

Linux only: needs Xvfb, xdotool and a DOSBox with VGM recording (see Dockerfile).
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Starts and stops the recording with Ctrl+F12. An X server keeps the usual Ctrl+Alt+F7 for itself
MAPPER = Path(__file__).resolve().parent / "mapper.map"
CONFIG = """[sdl]
output=surface
usescancodes=false
mapperfile={mapper}
[dosbox]
captures={captures}
[cpu]
cycles=fixed {cycles}
[sblaster]
sbtype={sbtype}
oplmode={oplmode}
[autoexec]
@echo off
mount c "{game}"
c:
"""


def parse_steps(text):
    steps = []
    for part in text.split(","):
        name, _, value = part.strip().partition(" ")
        if name not in ("wait", "key", "start", "stop", "screen") or (name in ("start", "stop")) == bool(value):
            raise ValueError(f"unknown step: {part.strip()}")
        steps.append((name, float(value) if name == "wait" else value.strip()))
    if [n for n, _ in steps if n in ("start", "stop")] != ["start", "stop"]:
        raise ValueError("the steps need one start, then one stop")
    return steps


def start_display():
    """Start a virtual screen on a free display number. Return (process, name)."""
    read, write = os.pipe()
    server = subprocess.Popen(["Xvfb", "-displayfd", str(write), "-screen", "0", "1024x768x24", "-nolisten", "tcp"],
                              pass_fds=[write], stderr=subprocess.DEVNULL)
    os.close(write)
    with os.fdopen(read) as pipe:
        number = pipe.readline().strip()
    if not number:
        sys.exit("record.py: Xvfb did not start")
    return server, f":{number}"


def record(args, steps, work):
    game, captures = work / "game", work / "captures"
    shutil.copytree(args.game, game)
    captures.mkdir()
    config = work / "dosbox.conf"
    config.write_text(CONFIG.format(game=game, captures=captures, mapper=MAPPER, cycles=args.cycles, sbtype=args.sbtype,
                                    oplmode=args.oplmode))
    command = [args.dosbox, "-conf", str(config)]
    for line in args.run:
        command += ["-c", line]

    server, display = start_display()
    env = dict(os.environ, DISPLAY=display, SDL_VIDEODRIVER="x11", SDL_AUDIODRIVER="dummy")
    dosbox = None

    def tool(*words):
        subprocess.run(words, env=env, check=True, stdout=subprocess.DEVNULL)

    try:
        with open(work / "dosbox.log", "w") as log:
            dosbox = subprocess.Popen(command, env=env, stdout=log, stderr=log)
        tool("xdotool", "search", "--sync", "--onlyvisible", "--name", "DOSBox", "windowfocus")
        for name, value in steps:
            if dosbox.poll() is not None:
                sys.exit("record.py: DOSBox ended too early:\n" + (work / "dosbox.log").read_text())
            if name == "wait":
                time.sleep(value)
            elif name == "screen":
                tool("import", "-window", "root", f"{value}.png")
            else:
                # DOSBox polls the keyboard, so hold each key for a moment
                keys = (value if name == "key" else "Control_L+F12").split("+")
                for direction, order in (("keydown", keys), ("keyup", keys[::-1])):
                    for key in order:
                        tool("xdotool", direction, key)
                        time.sleep(0.05)
    finally:
        for process in (dosbox, server):
            if process:
                process.kill()
                process.wait()
    files = [f for f in captures.iterdir() if f.suffix.lower() == ".vgm" and f.stat().st_size]
    if len(files) != 1:
        sys.exit("record.py: no VGM file was recorded:\n" + (work / "dosbox.log").read_text())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(files[0], args.output)


def main():
    parser = argparse.ArgumentParser(description="Record the OPL music of a DOS program in DOSBox")
    parser.add_argument("game", type=Path, help="folder that becomes drive C:")
    parser.add_argument("-o", "--output", type=Path, required=True, help="VGM file to write")
    parser.add_argument("--run", action="append", required=True, help="DOS command (can be given more than once)")
    parser.add_argument("--steps", required=True, help='for example "wait 5, start, key 1, wait 60, stop"')
    parser.add_argument("--dosbox", default=os.environ.get("DOSBOX", "dosbox"), help="DOSBox program")
    parser.add_argument("--cycles", type=int, default=10000, help="emulated speed (default: 10000)")
    parser.add_argument("--sbtype", default="sb1")
    parser.add_argument("--oplmode", default="opl2")
    args = parser.parse_args()
    try:
        steps = parse_steps(args.steps)
    except ValueError as error:
        parser.error(str(error))
    if not args.game.is_dir():
        parser.error(f"{args.game} is not a folder")
    with tempfile.TemporaryDirectory() as work:
        record(args, steps, Path(work))
    print(args.output)


if __name__ == "__main__":
    main()
