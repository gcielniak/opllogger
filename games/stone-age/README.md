# Stone Age (DOS, 1992)

The game has 8 tunes, which it also plays in a jukebox. You need your own copy of the game: no game files or music are included here.

| Path | Content |
|---|---|
| [capture/](capture) | Batch files to open the game with any tune, and to log it on a real PC |
| [dosbox/](dosbox) | Script to record the same tunes in DOSBox |
| [make-pack.py](make-pack.py) | Makes the looping, tagged VGM pack from 8 recordings |

The game opens with the tune in `1STARDUS.CMF`. `SATUNE.BAT` copies one of the other tunes over that file, so the game itself plays it from the start. It keeps the original, and `SATUNE OFF` puts it back.

Don't record from the jukebox. The driver, `FXDRIVER.EXE`, can start a tune there with wrong notes or drum hits that keep sounding: loading an instrument starts a note with the old pitch, and the right one only follows at the next row of the tune. The opening tune always started cleanly.

The `.CMF` files are not the Creative format of that name. They were made with SoundFX MacsOpera, and AdPlug can play them.

## On a real PC

`SALOG 2` logs tune 2, and `SAALL` logs all of them. [capture/README.TXT](capture/README.TXT) has the steps.

## In DOSBox

With the image from the [DOSBox guide](../../docs/dosbox-guide.md), this records all 8 tunes into `vgm`, with no screen or key presses. In a Windows command prompt:

```
docker run --rm -v "C:\GAMES\STONEAGE:/game:ro" -v "%CD%\vgm:/out" opllogger-dosbox python3 games/stone-age/dosbox/record-tunes.py /game /out
```

Add tune numbers at the end to record only those. Tunes are recorded at normal speed, several at a time, so all 8 take about 8 minutes on 4 processor cores.

## Make the pack

```
python games/stone-age/make-pack.py pack-dosbox vgm -s "DOSBox 0.74-3"
python games/stone-age/make-pack.py pack-pc logs -s "PicoMEM ISA card in a real PC"
```

`vgm` and `logs` are folders with exactly 8 recordings, which sort in the order of the tunes. Each file in the pack is one pass of a tune, and loops to its first note, as in the game. The registers keep their values at the loop, so ringing notes go on. Some drums then ring a little less than in the game until they are next hit, because the first pass has different old drum bits in register BDh.

## Checks

- Logs of all 8 tunes from a real PC (Pentium II 400 MHz, Sound Blaster, PicoMEM 1): no lost writes, and every note and drum hit is the one in the `.CMF` file, up to the fade when the game is left.
- DOSBox recordings of all 8 tunes, each with about 30 seconds of its repeat: the same notes as the logs, typically 0.3 ms apart or less, 4 ms at worst, after a steady speed difference of 0.004%.
- Packs from both: the same writes in the same order in all 8 tunes, 12 ms apart at worst (the speed difference included).
- The loop to the first note, played in an OPL emulator: the loudness stays within 0.4 dB of the game's own second pass in every half second.
