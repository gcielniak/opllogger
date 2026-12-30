# Capture guide

How to log the music of a DOS program. Set up the capture card first: see [PicoMEM](hardware/picomem.md).

## Log a program

1. Start the log **before** the program, so that the instrument setup is logged as well:

   ```
   PMINIT /opllog 1
   ```

   It shows `Running` and the name of the log file.
2. Run the program with AdLib or Sound Blaster music, and let the music play.
3. Quit, then check the number of lost writes, which should be 0:

   ```
   PMINIT /opllog 2
   ```

4. Stop, which closes the file:

   ```
   PMINIT /opllog 0
   ```

Make one log per tune when you can: `opllog2vgm.py` makes one VGM file from each log. It takes several logs at once, or `OPL*.LOG`.

Silence before the first note does no harm, as the converter removes it.

## Record a VGM file directly

With `PMINIT /oplvgm 1` in place of `PMINIT /opllog 1`, the PicoMEM writes a VGM file that needs no conversion. The other steps are the same, and `PMINIT /opllog 0` stops it too.

Use it to get the music with no other tool. Make a log to study a sound driver or to prepare a music pack, because a VGM file does not have:

- the exact times: they are rounded to 1/44100 s (23 us) instead of 1 us
- the place of the lost writes, only their number, in the notes of the file
- the port used by each write, and the timer registers

The capture is the same for both, and so is the risk of lost writes. The silence before the first note is removed, and the file has no loop and no title.

On a real PC, a log and a VGM file of the same song had the same 47,546 writes, up to the fade-out. Their times were 10 us apart typically, 34 us for 99% of the writes, and 0.6 ms at worst.

## Convert to VGM

```
python tools/opllog2vgm.py OPL00001.LOG
python tools/opllog2vgm.py OPL00001.LOG -o theme.vgz --title "Main theme" --game "Some game"
```

| Option | Effect |
|---|---|
| `--check` | Only check the logs, do not convert them |
| `-o FILE` | Output file. Compressed if the name ends with `.vgz` |
| `--chip opl2`, `--chip opl3` | Force the chip. By default it is detected from the log |
| `--keep-silence` | Keep the silence before the first note |
| `--tail SECONDS` | Time to add after the last write (1 by default) |
| `--title`, `--game` | Names to store in the file |

The timer registers are left out, as they make no sound. VGM has 44,100 steps per second, so a write moves by about 11 us at most, and these errors do not add up.

## Check a log

Each conversion also checks the log, and `python tools/opllog2vgm.py --check OPL*.LOG` only does the check:

```
OPL00001.LOG: 8106 writes
  Lost writes: none
  Odd gaps: none (longest pause 2.9 s at 1:10.56)
  Clock: 348 of 349 groups of writes are on the steps of a 240.020 Hz timer
    Error: 8 us typical, 369 us for 99%, 849 us at worst (0:20.78)
    Off the steps: 0:18.19 (normal for the setup, and for sounds started by a key)
```

- **Lost writes** are the ones that the capture card saw but could not store. It can't count a write that it did not see.
- **Odd gaps** are pauses of at least 1 second, and much longer than usual in this log, while a note is on. Listen to these places: a long last chord is one as well.
- **Clock:** DOS music runs from the PC timer, so the writes come in groups that start on regular steps. The steps are found from the log. A small error means that the recording is steady. It includes the delays of the program itself.
- **Speed** compares the capture card with the PC, when the program uses the standard 18.2 Hz timer. 100 ppm is 6 ms per minute.
- **Clock moved** means that the steps go on at a new position. It is normal between two tunes. In the middle of a tune, it is a delay or a skip, of the size shown or this plus any number of whole steps.

The check can't tell everything. A skip of exactly a whole number of steps looks like a pause in the music, a move of less than a sixth of a step (4 ms at most) only makes the error larger, and short logs (less than 24 groups of writes) have too little to find the timer. The rate shown can be 2 or 3 times the real one in a short log.

## Limits

- The first Sound Blaster Pro (2 x OPL2) is not supported by the converter.
- OPL3 has only been tested with small made-up logs, for the converter and for `/oplvgm`.
- Programs that write to the OPL very fast, such as those that play samples through it, have not been tried yet. Check the number of lost writes.
