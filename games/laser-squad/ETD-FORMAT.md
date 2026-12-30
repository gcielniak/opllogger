# The .ETD music format of Laser Squad (DOS, Krisalis, 1992)

Worked out from the player code in the game's programs (the same player is in `SQUAD.EXE`, `INTRO1.EXE`, `INTRO2.EXE`, `INTRO3.EXE` and `LSQDBCC.EXE`) and from the files in `Laser-Squad_DOS_EN.zip`. The name of the program that made the files is not known.

An .ETD file is a small tracker module for the nine channels of an OPL2 chip: instruments, a list of positions, and tracks of 64 lines. There is no signature. All offsets are from the start of the file.

## File layout

| Offset | Size | Content |
|---|---|---|
| 0 | 468 | 26 instruments of 18 bytes |
| 468 | 2304 | 256 positions of 9 bytes |
| 2772 | 1 | Number of tracks, minus 1 |
| 2773 | 9 | 0 |
| 2782 | 128 each | Tracks, up to the end of the file |

The player does not read bytes 2772 to 2781.

## Instruments

Seven characters of name, then 11 values that go straight to the OPL registers, in this order:

| Byte | Register | Operator |
|---|---|---|
| 0-6 | Name, not used by the player | |
| 7 | E0 waveform | 1 (modulator) |
| 8 | 60 attack, decay | 1 |
| 9 | 80 sustain, release | 1 |
| 10 | 20 tremolo, vibrato, multiple | 1 |
| 11 | 40 level | 1 |
| 12 | E0 | 2 (carrier) |
| 13 | 60 | 2 |
| 14 | 80 | 2 |
| 15 | 20 | 2 |
| 16 | 40 | 2 |
| 17 | C0 feedback, connection | |

Unnamed instruments are called `No_Name`. Most have all values 0 and make no sound, but a few hold a real instrument, so go by the values and not the name. In INTROMUS.ETD and VICTORY.ETD number 26 is called `blank` and is silent as well.

## Positions

Each position has 9 track numbers, one for each channel, which play together. Track 0 is empty in all the files. The positions are played in order until a jump command.

A file can hold several tunes. Nothing in the file says where they start: the starts are in the programs (see the list below).

## Tracks

A track has 64 lines of 2 bytes. Seen as a little-endian 16-bit word:

| Bits | Content |
|---|---|
| 15-9 | Note, 0 = none. 125 to 127 are commands |
| 8-4 | Instrument 1 to 26, 0 = no change |
| 3-0 | Pitch slide, 0 = no change |

Example: bytes `70 22` are the word 2270h: note 17 (E1), instrument 7, no slide.

### Commands

For these, the low byte is the parameter, and the line has no note for that channel. The other channels still play their line.

| Note | Bytes | Meaning |
|---|---|---|
| 125 | `nn FA` | Speed: a line lasts nn + 1 ticks |
| 126 | `nn FC` | After this line, go to line 0 of position nn |
| 127 | `00 FE` | After this line, go to line 0 of the next position |

### Notes

The player takes a 16-bit value from a table: bits 0-9 are the OPL frequency number, bits 10-12 the block. The low byte goes to register A0, the high byte to B0, and the key-on bit (20h) is added.

- Notes 2 to 97 are 8 octaves. `block = (note - 2) / 12`, and `(note - 2) mod 12` picks from:
  `16B 181 198 1B0 1CA 1E5 202 220 241 263 287 2AE` (hex)
- The pitch is that of MIDI note `note + 11`, about 10 cents flat. Note 60 is close to B4 (MIDI 71).
- Note 1 has the value 0, so no pitch. The files never use it.
- A new note always starts again: the player writes A0 and B0 with key off, then with key on.
- There is no note off. A note is ended by the next note, by its own envelope, or by changing to a silent instrument.

### Pitch slide

| Value | Effect |
|---|---|
| 1-7 | Up by 2 x value at each tick |
| 8 | Stop the slide |
| 9-15 | Down by 2 x (value - 8) at each tick |

The amount is added to the 13-bit block and frequency number, taken as one number, from the same tick on. It goes on until the next note or slide value. The player does not correct for the block, so a slide across a block limit jumps in pitch. The drums and effects use this for falling tones (15 is the most common value).

## Player

- **Tick:** the PC timer is set to 5D37h (23863), which gives 50.0 ticks per second.
- **On the first tick of a line**, for channels 1 to 9: the instrument (only if it is not the current one, 11 writes), the note, then the slide.
- **On every tick:** the slides, with a write to A0 and B0 for each sliding channel.
- **At the start of a tune:** register 01 = 20h (waveforms on), BD = 40h (deep vibrato, no rhythm mode), 08 = 0. All the instrument registers and pitches are set to 0, with a key on for each channel. These nine silent notes are at the start of every log.
- The speed is not reset, so each tune sets it on its first line.
- **Volume:** the program gives an attenuation of 0 to 63 for its fades. It is added to the level of operator 2, and of operator 1 when bit 0 of C0 is set, up to 63. While it is not 0, the levels of all the channels are written again at each tick.

## Tunes

| LSQTUNE | File | First position | Repeats from |
|---|---|---|---|
| 1 | FRONTEND.ETD | 0 | 2 |
| 2 | INT1GRA\INTROMUS.ETD | 1 | 6 |
| 3 | INT1GRA\INTROMUS.ETD | 14 | 19 |
| 4 | INT1GRA\INTROMUS.ETD | 30 | 34 |
| 5 | INT1GRA\INTROMUS.ETD | 39 | ends: goes to position 0, which is silent |
| 6 | INT1GRA\INTROMUS.ETD | 26 | ends: goes to position 0, which is silent |
| 7 | INT2GRA\INT2MUS.ETD | 1 | 3 |
| 8 | INT2GRA\INT2MUS.ETD | 11 | 12 |
| 9 | INT2GRA\INT2MUS.ETD | 23 | 22 |
| 10 | INT2GRA\INT2MUS.ETD | 30 | 30 |
| 11 | INTRO3.EXE, offset 20E30h, 4830 bytes | 0 | 1 |
| 12 | INTRO3.EXE, offset 2210Eh, 4446 bytes | 0 | 0 |
| 13 | INTRO3.EXE, offset 2326Ch, 4190 bytes | 0 | 1 |
| 14 | SELECT.ETD | 0 | 0 |
| 15 | PICKSTUF.ETD | 0 | 0 |
| 16 | VICTORY.ETD | 1 | 3 |

- Position 0 of INTROMUS.ETD and VICTORY.ETD is a silent loop, for when nothing plays.
- VICTORY.ETD is a changed copy of INTROMUS.ETD. Its positions from 12 on are left over from there.
- The start of tune 16 is read from the file, not from the program: the program does not seem to give a start position for it.
- SOUNDFX.ETD and LASERFX.ETD hold sound effects, one per position, on channel 9 only. Position 0 is the resting state that nearly all of them go back to. No program has the name LASERFX.ETD in it, so it looks unused.

## Checks

The format was turned into a small player and compared with the game running in DOSBox, for all 16 tunes and at least one full pass of each. Every note has the same channel, pitch and instrument, within 5 ms. Logs of all 16 tunes from a real PC have the same notes too, within 9 ms.
