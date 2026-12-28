# Prince of Persia (DOS, 1990)

The game has 22 AdLib tunes, stored as MIDI files and played by its own driver. You need your own copy of the game: no game files or music are included here.

| File | Content |
|---|---|
| [DRIVER.md](DRIVER.md) | How the driver plays the music, worked out from version 1.3 |
| [pop2vgm.py](pop2vgm.py) | Makes VGM files straight from the game files, without a capture |
| [capture/](capture) | POPTUNE, a DOS program to log each tune on a real PC, and batch files that start and stop the log |

## VGM files from the game files

```
python pop2vgm.py C:\GAMES\PRINCE -o vgm
python pop2vgm.py C:\GAMES\PRINCE --list
```

It makes the same register writes as the game, including its tempo bug. Add `--true-tempo` for the tempos written in the music files.

## Log the tunes on a real PC

POPTUNE puts any tune in place of the main theme, which the game plays first. `LOGSTART 24` swaps in tune 24, starts the log and runs the game, and `LOGSTOP` closes the log. [capture/README.TXT](capture/README.TXT) has the steps. It has been tested with version 1.3 in DOSBox, but not yet on a real PC.

Build it with [Open Watcom](https://github.com/open-watcom/open-watcom-v2):

```
wcl -cc -bt=dos -mc -os -fe=POPTUNE.EXE POPTUNE.C
```
