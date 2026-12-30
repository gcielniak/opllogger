# Laser Squad (DOS, 1992)

The game has 16 AdLib tunes in its own tracker format. You need your own copy of the game: no game files or music are included here.

| Path | Content |
|---|---|
| [ETD-FORMAT.md](ETD-FORMAT.md) | The music format, and where each tune is |
| [capture/](capture) | LSQTUNE, a DOS program that puts any tune on the title screen, and batch files to log on a real PC |
| [dosbox/](dosbox) | Scripts to record the same tunes in DOSBox |

LSQTUNE is used for both, so the game itself plays the same tune the same way on a real PC and in DOSBox.

Build LSQTUNE with [Open Watcom](https://github.com/open-watcom/open-watcom-v2):

```
wcl -cc -bt=dos -mc -os -fe=LSQTUNE.EXE LSQTUNE.C
```

## On a real PC

`LSQLOG 2` logs tune 2, and `LSQALL` logs all of them. [capture/README.TXT](capture/README.TXT) has the steps.

## In DOSBox

With the image from the [DOSBox guide](../../docs/dosbox-guide.md), this records all 16 tunes into `vgm`, with no screen or key presses. In a Windows command prompt:

```
docker run --rm -v "C:\GAMES\LASER:/game:ro" -v "%CD%\vgm:/out" opllogger-dosbox python3 games/laser-squad/dosbox/record-tunes.py /game /out
```

Add tune numbers at the end to record only those. Tunes are recorded at normal speed, several at a time, so all 16 take 5 to 10 minutes. Each file has the whole tune and about 30 seconds of its repeat.

### By hand, on Windows

`LSQBOX.BAT` does the same with a DOSBox-VGM on your own screen. It has not been tried yet.

1. Make a copy of the game's folder, and add `LSQTUNE.EXE`, `LSQBOX.BAT` and `LSQBOX.CONF` to it.
2. Change the place of DOSBox-VGM at the top of `LSQBOX.BAT`, then run `LSQBOX 2` for tune 2.
3. When the game asks for the sound card, press Ctrl+Alt+F7 to start recording, then 1 for ADLIB. The tune starts right away.
4. Let it play for the length shown by LSQTUNE, and at least 30 seconds more if it repeats.
5. Press Ctrl+Alt+F7 to stop recording, **then** close DOSBox with Ctrl+F9. The file is only written when the recording stops.

## Compare

```
python tools/oplcompare.py vgm/TUNE02.vgm OPL00002.LOG
```

## Checks

- DOSBox recordings of all 16 tunes, each with about 30 seconds of its repeat: every note has the channel, pitch, instrument and volume worked out from the game files by a separate player made from [ETD-FORMAT.md](ETD-FORMAT.md). The times are within 1.2 ms, or 7 ms for tune 15.
- The logs from a real PC are still to come.
