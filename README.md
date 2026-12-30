# opllogger

Record the music that DOS programs play on an AdLib or Sound Blaster (Yamaha OPL2/OPL3) card, straight from a real PC, and turn it into VGM files.

A capture card on the ISA bus stores every OPL register write with its time in microseconds. The scripts here convert these logs on a modern computer.

## Quick start

You need an old PC with an OPL sound card and a [PicoMEM](docs/hardware/picomem.md) with the logger firmware, plus Python 3 on a modern computer. The scripts need no other packages.

1. On the old PC, log a program:

   ```
   PMINIT /opllog 1
   GAME
   PMINIT /opllog 0
   ```

2. Copy `OPLLOG\OPL00001.LOG` from the PicoMEM's MicroSD to the modern computer.
3. Convert it:

   ```
   python tools/opllog2vgm.py OPL00001.LOG
   ```

`OPL00001.vgm` can be played with VGM players such as VGMPlay.

## Contents

| Path | Content |
|---|---|
| [docs/capture-guide.md](docs/capture-guide.md) | How to log a program and convert the result |
| [docs/dosbox-guide.md](docs/dosbox-guide.md) | How to record the same music in DOSBox and compare |
| [docs/log-format.md](docs/log-format.md) | The log file format, for other capture hardware and converters |
| [docs/chiplog.md](docs/chiplog.md) | CHIPLOG, a readable text log for any sound chip (draft) |
| [docs/hardware/picomem.md](docs/hardware/picomem.md) | Setting up the PicoMEM |
| [tools/opllog2vgm.py](tools/opllog2vgm.py) | Log to VGM converter, and log check (lost writes, gaps, steady clock) |
| [tools/chiplogconv.py](tools/chiplogconv.py) | Converts logs and VGM files to CHIPLOG text, and back to logs |
| [tools/oplcompare.py](tools/oplcompare.py) | Compares two recordings of a tune, note by note |
| [tools/oplpack.py](tools/oplpack.py) | Cuts a recording to its start and its loop, with tags, for a VGM pack |
| [dosbox](dosbox) | Docker image and script to record in DOSBox without a screen |
| [games/laser-squad](games/laser-squad) | The music format, and scripts to record its tunes on a real PC and in DOSBox |
| [games/prince-of-persia](games/prince-of-persia) | How the game's sound driver works, and scripts to record its tunes and make VGM files without recording |
| [games/stone-age](games/stone-age) | Scripts to record its tunes on a real PC and in DOSBox, and to make the pack |
| [tests](tests) | Checks on small made-up files |

## Tests

```
python -m unittest discover tests
```

## What is not here

Original game files, and logs or music made from them, are not included for copyright reasons. Please don't add them. The game tools read your own copy of the game.
