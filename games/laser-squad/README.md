# Laser Squad (DOS, 1992)

The game has 16 AdLib tunes in its own tracker format. You need your own copy of the game: no game files or music are included here.

| Path | Content |
|---|---|
| [ETD-FORMAT.md](ETD-FORMAT.md) | The music format, and where each tune is |
| [make-pack.py](make-pack.py) | Makes the looping, tagged VGM pack from 16 recordings |
| [make-tunes.py](make-tunes.py) | Makes the 16 tune files from your copy of the game |
| [fix-delays.py](fix-delays.py) | Makes the AdLib music right on fast PCs |
| [capture/](capture) | Batch files to put any tune on the title screen, and to log it on a real PC |
| [dosbox/](dosbox) | Scripts to record the same tunes in DOSBox |

`LSQTUNE.BAT` is used for both, so the game itself plays the same tune the same way on a real PC and in DOSBox. It copies one of the 16 files made by `make-tunes.py` over the title music. Make them once, on a modern computer:

```
python make-tunes.py C:\GAMES\LASER
```

This adds a `TUNES` folder to the game's folder. The title screen always plays from the start of a file, but some tunes begin in the middle of one, so the script moves their start.

## On a real PC

`LSQLOG 2` logs tune 2, and `LSQALL` logs all of them. [capture/README.TXT](capture/README.TXT) has the steps.

### On a fast PC

The music can sound wrong on a fast PC, such as a Pentium II, also without any change to the game. The game times a loop to find how long to wait after each write to the OPL2, but keeps only 8 bits of the result. On a fast PC the pause is then far too short, and the chip misses writes. This fixes `SQUAD.EXE` and the three `INTRO` programs, and keeps the originals as `.ORG`:

```
python fix-delays.py C:\GAMES\LASER
```

Copy the four programs to the DOS PC. The logs are right with or without the fix, as the PicoMEM can follow the faster writes.

## In DOSBox

`make-tunes.py` is not needed here, as the recording script runs it. With the image from the [DOSBox guide](../../docs/dosbox-guide.md), this records all 16 tunes into `vgm`, with no screen or key presses. In a Windows command prompt:

```
docker run --rm -v "C:\GAMES\LASER:/game:ro" -v "%CD%\vgm:/out" opllogger-dosbox python3 games/laser-squad/dosbox/record-tunes.py /game /out
```

Add tune numbers at the end to record only those. Tunes are recorded at normal speed, several at a time, so all 16 take 5 to 10 minutes. Each file has the whole tune and about 30 seconds of its repeat.

### By hand, on Windows

`LSQBOX.BAT` does the same with a DOSBox-VGM on your own screen. It has not been tried yet.

1. Make a copy of the game's folder, and add the `TUNES` folder, `LSQTUNE.BAT`, `LSQBOX.BAT` and `LSQBOX.CONF` to it.
2. Change the place of DOSBox-VGM at the top of `LSQBOX.BAT`, then run `LSQBOX 2` for tune 2.
3. When the game asks for the sound card, press Ctrl+Alt+F7 to start recording, then 1 for ADLIB. The tune starts right away.
4. Let it play for the length shown by LSQTUNE, and at least 30 seconds more if it repeats.
5. Press Ctrl+Alt+F7 to stop recording, **then** close DOSBox with Ctrl+F9. The file is only written when the recording stops.

## Compare

```
python tools/oplcompare.py vgm/TUNE02.vgm OPL00002.LOG
```

## Make the pack

```
python games/laser-squad/make-pack.py pack-dosbox vgm -s "DOSBox 0.74-3"
python games/laser-squad/make-pack.py pack-pc logs -s "PicoMEM ISA card in a real PC"
```

`vgm` and `logs` are folders with exactly 16 recordings, which sort in the order of the tunes. The game does not name its tunes, so the names in the pack are descriptions. "Selection" and "Equipment" are guesses from the file names `SELECT.ETD` and `PICKSTUF.ETD`.

Results with the DOSBox recordings and logs of all 16 tunes from a real PC (Pentium II, Sound Blaster, PicoMEM 1, game patched to wait longer between writes):

- **Recordings:** every note that they share is the same. The times are typically 0.1 to 1.1 ms apart and 7.7 ms at worst, after a steady speed difference of 0.003 to 0.006%.
- **Packs:** the same writes in the same order in all 16 tunes, 15 ms apart at worst (the speed difference included). Each looping file, played several times over, has the same notes as its uncut recording.

## Checks

- DOSBox recordings of all 16 tunes, each with about 30 seconds of its repeat: every note has the channel, pitch, instrument and volume worked out from the game files by a separate player made from [ETD-FORMAT.md](ETD-FORMAT.md). The times are within 1.2 ms, or 7 ms for tune 15.
- Logs of all 16 tunes from a real PC (Pentium II 400 MHz, with the delay fix): no lost writes, and every note has the calculated channel, pitch and instrument, for the whole of each log. The times are typically within 1.3 ms, 9 ms at worst. The volumes are the same as well, up to the fade-out when the game is left.
- Without the fix, writes were 4 to 6 us apart on that PC and the music sounded wrong, but the logs had the same notes. With it, they are 73 us apart and it sounds right.
