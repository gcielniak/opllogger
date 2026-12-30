# DOSBox guide

How to record the same music in DOSBox and on a real PC, to show that both give the same notes.

## Set up

[dosbox/Dockerfile](../dosbox/Dockerfile) builds a Linux image with DOSBox 0.74-3 and VGM recording, which runs without a screen. With [Docker](https://docs.docker.com/get-started/get-docker/) installed, run this in the top folder of the repository:

```
docker build -t opllogger-dosbox -f dosbox/Dockerfile .
```

It takes a few minutes and downloads a few hundred MB. DOSBox itself is not stored in this repository: the image is built from a fixed version of [DOSBox-0.74-3-VGM-mod](https://github.com/SuperChai64/DOSBox-0.74-3-VGM-mod), whose author calls it a work in progress. Its recording code comes from **DOSBox-VGM** by NewRisingSun, a Windows program from [this vgmrips topic](https://vgmrips.net/forum/viewtopic.php?t=2585).

## Record

[dosbox/record.py](../dosbox/record.py) runs a program, presses keys and saves the music. For example, for a game started with `GAME.EXE` that asks for a sound card after a few seconds:

```
docker run --rm -v "C:\GAMES\GAME:/game:ro" -v "%CD%\vgm:/out" opllogger-dosbox python3 dosbox/record.py /game -o /out/tune.vgm --run GAME --steps "wait 8, start, key 1, wait 60, stop"
```

Add a step such as `screen /out/menu` to get a picture of what the program shows. `--oplmode opl3 --sbtype sb16` is for OPL3 programs.

Games with their own script: [Laser Squad](../games/laser-squad), [Prince of Persia](../games/prince-of-persia), [Stone Age](../games/stone-age).

If a tune is slower than on the real PC, try `--cycles 60000`. Some programs wait after each write to the chip for longer on a slow PC.

The first writes in each file are the state of all the registers when the music started. They are added by DOSBox and are not made by the program. Registers that no program has written to can have random values there.

## Compare

```
python tools/oplcompare.py dosbox.vgm OPL00001.LOG
```

It takes `.vgm`, `.vgz`, `.LOG` and [`.chiplog`](chiplog.md) files in any order, and does not need the recordings to start and stop at the same place. It compares each note's channel, pitch, instrument and volume, then the times:

| Line | Meaning |
|---|---|
| Notes | Number of notes in each file |
| Same | Notes that match, and the time they cover |
| Differ | Notes that do not match. Notes before or after the shared part do not count |
| Speed | Overall speed difference |
| Time | How far apart the matching notes are |

Pitch and volume changes while a note sounds are not compared. A real PC takes time for each register write, so notes in a chord are normally some tenths of a millisecond apart from those in an emulator.

## Cut for a pack

```
python tools/oplpack.py tune.vgm -o "01 Main Theme.vgz" --title "Main Theme" --game "Some Game" --composer "Name"
```

This works on `.vgm`, `.vgz` and `.LOG` files with one tune each, and gives a VGM file that starts at the first note and loops. Record until the tune has repeated for at least 10 seconds, plus 5 seconds if the program fades the music when it stops.

- **Loop:** found by looking for the notes that repeat up to the end of the recording. Without a repeat, the file ends after the last note. The loop can start some seconds into the tune, where the chip is in the same state in both passes.
- **Loop to the first note:** if you know that the tune starts again after 98.43 seconds, add `--pass 98.43`. The recording then only has to go on for a moment after that. Listen to the loop, because notes that ring over it can sound a little different.
- **Start:** what comes before the first note is replaced by the state of the chip at that note. Writes that change nothing are left out.

So a DOSBox recording and a log from a real PC should give the same writes in the same order, and only their times differ a little.
