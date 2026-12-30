# CHIPLOG: a text log for any sound chip, version 1

**Draft.** The name and the details can still change.

A CHIPLOG file (`.chiplog`) holds the register writes that a program made to its sound chips, and their times, as text. It works for any chip that is controlled by writing registers. It comes from WSGLOG, a format for Namco arcade sound chips, and WSGLOG files are read as they are.

It does not replace the other formats here:

| Format | Use |
|---|---|
| [`.LOG`](log-format.md) | What the capture card writes. Small and simple to write in real time |
| `.chiplog` | Reading, comparing and editing recordings, with every write and its exact time |
| `.vgm` | Playing. Times are rounded to 1/44100 s |

## Example

```
#CHIPLOG 1

[header]
chip = "ym3812"
clock = 1000000                 # times are in microseconds
source = "PicoMEM log OPL00001.LOG, times measured by the card"
sb_port = "220"

[events]
t=3265854 01=20
t=3265926 BD=40
t=3446566 B0=06
t=3446640 A0=63
t=3446712 B0=26         # ch 1 A#1 -10c
t=3685838 A0=AE
t=3685912 B0=26         # ch 1 C2 -9c
@end t=4012345
```

## File layout

- UTF-8 text. The first line is `#CHIPLOG 1`: the name and the version. Readers also accept `#WSGLOG 1`, with the same meaning.
- `#` starts a comment, except in a quoted string. Comments hold no data: a program can drop them or write new ones.
- The sections are `[header]`, `[ticks]` (optional), `[waves]` (optional) and `[events]`, in this order.
- Before `[events]`, each line is `key = value`: a string in double quotes, a whole number (`220` or `0xDC`), `true` or `false`, a list `[1, 2]` or a table `{ a = 1 }`. This is a part of [TOML](https://toml.io).

## [header]

| Key | Needed | Meaning |
|---|---|---|
| `chip` | yes | Name of the chip, see [Chips](#chips). A list for more than one: `["ym3812", "ym3812"]` |
| `clock` | yes | Time units per second, for all the times in the file |
| `registers`, `bits` | for other chips | Number of registers and bits in each, for a chip that is not in the list below |
| `chip_clock` | no | Clock of the chip in Hz, if it is not the usual one |
| `source` | no | How the recording was made, and how exact its times are |
| `ends` | no | Why the log stops: `"finished"` (the sound ended), `"looped"` (it repeats from `@loop`), `"cut"` (the sound went on) or `"broken"` (the recording was interrupted, such as by a power cut) |
| `writes` | no | `"changes"` if the writes that repeat the value of a register are left out |
| `recorded` | no | Local date and time of the recording: `"2026-12-30T18:10:10"`. From a PicoMEM, only correct if its clock is set |
| `sb_port` | no | Sound Blaster base port, in hex |
| `title`, `author`, `date`, `notes` | no | About the music. `author` is the composer. `title_jp` and `author_jp` are in Japanese |
| `game_title`, `system`, `developer`, `publisher` | no | About the program. `game_title_jp` is in Japanese |

With more than one chip, `registers`, `bits` and `chip_clock` can be lists too, with one number for each chip. Readers keep the keys that they do not know. WSGLOG files have a few more, about the arcade game.

## [ticks] and [waves]

Both are for recordings that have this data:

- `[ticks]` describes the timer that the sound driver runs from: `source` says what it is, and `nominal` lists the expected times between ticks, in time units.
- `[waves]` is the wave table of a chip that has it in ROM: `0 = "79ABCDDEEEDDCBA9 7543211000112345"`, one hex digit per sample.

## [events]

One event per line. The time never goes backward. Events at the same time happen in the order of the file.

| Line | Meaning |
|---|---|
| `t=T R=V ...` | Writes at time T |
| `+D R=V ...` | Writes at D after the last `@tick` |
| `@tick N t=T` | Tick number N of the driver |
| `@via t=T "388"` | The next writes come this way, see below |
| `@lost t=T n=N` | N writes are missing here |
| `@loop t=T` | The music repeats from here to `@end`. At most one |
| `@mark t=T "text"` | A note |
| `@end t=T` | End of the log. Needed, and always the last line |

`R` is a register: two or more hex digits, or a name from the table of chips. `V` is the value in hex. With more than one chip, `2:B0=32` is a write to the second one, and no number means the first one.

`@via` matters when a chip can be reached in more than one way. For PC sound cards it is `"388"` (ports 388h-38Bh), `"sb+0"` or `"sb+8"` (Sound Blaster base port +0 to +3, or +8 to +Bh). Without it, the writes went to 388h, or the recording does not know.

## Chips

| `chip` | Registers | Bits | Names | Usual clock |
|---|---|---|---|---|
| `ym3526` (OPL) | 00-FF | 8 | | 3579545 Hz |
| `ym3812` (OPL2) | 00-FF | 8 | | 3579545 Hz |
| `ymf262` (OPL3) | 000-1FF, 100-1FF is the second bank | 8 | | 14318180 Hz |
| `namco-wsg3` | 00-1F | 4 | `on` | |
| `namco-15xx` | 00-3F | 8 | `on` | |
| `namco-cus30` | 000-13F | 8 | `on` | |

Any other chip works if the header has `registers` and `bits`. `on` is the sound enable switch of a Namco board, 1 bit.

## What is new since WSGLOG

- The first line, and the file extension.
- The OPL chips, chips described in the header, and more than one chip.
- `@via` and `@lost`, `"broken"` for `ends`, and the header keys `chip_clock`, `registers`, `bits`, `recorded` and `sb_port`.

A WSGLOG file becomes a CHIPLOG file by changing its first line only.

## Converter

```
python tools/chiplogconv.py OPL00001.LOG                   -> OPL00001.chiplog
python tools/chiplogconv.py dosbox.vgm                     -> dosbox.chiplog
python tools/chiplogconv.py OPL00001.chiplog -o copy.LOG   -> back to a log
```

- A `.LOG` file keeps everything, and converting it back gives the same file, byte for byte. The converter checks this each time.
- A `.vgm` or `.vgz` file keeps the OPL writes, the loop and the tags. Commands for other chips are left out, and it says so.
- The comments name the notes that start, for an OPL chip with its melodic channels numbered from 1.
- A log does not say which chip was in the PC: it becomes `ym3812`, or `ymf262` if it uses the second bank. A Sound Blaster Pro with two OPL2 chips looks like an OPL3 here.
- To get a VGM file, convert back to `.LOG` and use [opllog2vgm.py](../tools/opllog2vgm.py).

`oplcompare.py` takes `.chiplog` files too. For your own scripts, [tools/chiplog.py](../tools/chiplog.py) reads and writes the format.
