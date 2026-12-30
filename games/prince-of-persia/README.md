# Prince of Persia (DOS, 1990)

The game has 22 AdLib tunes, stored as MIDI files and played by its own driver. You need your own copy of the game: no game files or music are included here.

| File | Content |
|---|---|
| [DRIVER.md](DRIVER.md) | How the driver plays the music, worked out from version 1.3 |
| [pop2vgm.py](pop2vgm.py) | Makes VGM files straight from the game files, without a capture |
| [make-tunes.py](make-tunes.py) | Makes the 22 files for POPTUNE from your copy of the game |
| [capture/](capture) | Batch files to make the game play any tune first, and to log it on a real PC |
| [dosbox/](dosbox) | Script to record the same tunes in DOSBox |
| [make-pack.py](make-pack.py) | Makes the tagged VGM pack from 22 recordings |

## VGM files from the game files

```
python pop2vgm.py C:\GAMES\PRINCE -o vgm
python pop2vgm.py C:\GAMES\PRINCE --list
```

It makes the same register writes as the game, including its tempo bug. Add `--true-tempo` for the tempos written in the music files.

## Record the tunes

`POPTUNE.BAT` puts any tune in place of the main theme, which the game plays first. It copies one of the 22 files made by `make-tunes.py` over `MIDISND2.DAT`. Make them once, on a modern computer:

```
python make-tunes.py C:\GAMES\PRINCE
```

This adds a `TUNES` folder to the game's folder.

### On a real PC

`POPLOG 24` logs tune 24, and `POPALL` logs all of them. [capture/README.TXT](capture/README.TXT) has the steps.

### In DOSBox

`make-tunes.py` is not needed here, as the recording script runs it. With the image from the [DOSBox guide](../../docs/dosbox-guide.md), this records all 22 tunes into `vgm`, with no screen or key presses. In a Windows command prompt:

```
docker run --rm -v "C:\GAMES\PRINCE:/game:ro" -v "%CD%\vgm:/out" opllogger-dosbox python3 games/prince-of-persia/dosbox/record-tunes.py /game /out
```

Add tune numbers at the end to record only those. All 22 take about 3 minutes on 4 processor cores.

The script sets DOSBox to 60000 cycles. At 10000, each write to the chip takes about 0.2 ms, the notes in a chord add up, and the tunes get up to 2% longer than on a fast PC.

## Make the pack

```
python games/prince-of-persia/make-pack.py pack-dosbox vgm -s "DOSBox 0.74-3"
python games/prince-of-persia/make-pack.py pack-pc logs -s "PicoMEM ISA card in a real PC"
```

`vgm` and `logs` are folders with exactly 22 recordings, which sort in the order of the tune numbers. The tunes do not repeat, so the files have no loop. Each one ends 2 seconds after the game silences the tune.

## Checks

With version 1.3 of the game, for all 22 tunes:

- Logs from a real PC (Pentium II 400 MHz, Sound Blaster, PicoMEM 1), DOSBox recordings and `pop2vgm.py` give the same writes in the same order.
- The packs from the logs and from DOSBox are 7.3 ms apart at worst.
- The logs were made with an earlier DOS program instead of `POPTUNE.BAT`. It made the same `MIDISND2.DAT` for every tune. The batch files were run in DOSBox, but not on a real PC yet.
