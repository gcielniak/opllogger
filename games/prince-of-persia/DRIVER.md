# How Prince of Persia (DOS) plays its AdLib music

Worked out from PRINCE.EXE 1.3 (code addresses are those in the `pop13_ida` disassembly shared on the princed.org forum). `pop2vgm.py` implements all of this.

## Files

- `MIDISND1.DAT`, `MIDISND2.DAT`: 22 tunes. Resource id = 10000 + tune number. Each is a type byte (02) and a standard MIDI file, 480 ticks per beat, format 0 or 1 depending on the game version.
- `PRINCE.DAT` resource 1: the AdLib instruments. A count byte (75), then 16 bytes each:

| Byte | Meaning |
|---|---|
| 0, 1 | A0 and B0 values, used only by drums |
| 2 | C0 value (feedback, connection) |
| 3-7 | operator 1: registers 20, 40, 60, 80, E0 |
| 8-12 | operator 2: the same five |
| 13 | 0 = melodic, 1-5 = drum number |
| 14, 15 | not used by the AdLib driver |

## Sequencer (13C50 start, 13D57 timer interrupt, 13E3F events)

- Asks for a 240 Hz timer. The divisor is 1193181 / 240 cut down to 4971, so a tick is 4166.17 us.
- Position is kept in 16.16 fixed point:
  - `midi_tick = tempo * 256 / 480`
  - `timer_tick = 1000000 * 256 / 240`
  - `step = timer_tick * 65536 / midi_tick`, all rounded down
- **Tempo bug (13DF9):** the middle and low bytes of the tempo are swapped. 750000 (0B 71 B0) plays as 766065 (0B B0 71). This is why tunes run a few percent slow or fast.
- Several tracks are supported. Only the first track sets the tempo and ends the tune.
- The driver is reset at the start and end of each tune: A0 and B0 of all nine voices are set to 0.

## AdLib driver (17CC8 entry, AL = function or MIDI status)

- **Voices:** nine, taken in rotation, starting after the last one tried. If all are busy the note is dropped. The rotation is not reset between tunes.
- **Note on:** C0, then 20, 40, 60, 80, E0 for each operator, then A0 and B0.
- **Note off:** B0 with the key bit cleared.
- **Pitch:** `n = note - 31 + transpose`, block = n / 12, and n mod 12 picks from 200 21E 23F 261 285 2AB 2D4 300 32E 35E 390 3C7 (hex).
- **Volume:** `level = (level + 64) * 225 / (velocity + 161) - 64`, limited to 0-63. It applies to operator 2, and to operator 1 only when bit 0 of C0 is set.
- **SysEx** `00 00 34 01 00 nn` transposes by nn semitones. Most tunes use +12, one uses +24.
- Pitch bend and two controllers are in the code, but no tune uses them, so `pop2vgm.py` leaves them out.

## Instruments

- An instrument is a patch of ready-made register values (table above). The driver adds no effects of its own, such as pitch slides; vibrato and tremolo come from the chip's flags in registers 20-35.
- A MIDI program change picks the patch for its channel. The number is an index into the game's own table, not General MIDI. After a reset, channel n uses patch n.
- Voices are not tied to instruments. Every note writes the whole patch (11 registers) into the voice it gets, then the pitch.
- Velocity changes only the level (40-55). Velocity 64 plays the patch as stored; louder notes are attenuated less, softer ones more.
- Patches with byte 13 set use the chip's rhythm mode: 1 bass drum, 2 snare, 3 tom, 4 cymbal, 5 hi-hat. None of the 22 tunes play one.

## Checks

- Same writes on the same ticks as the game's original code, run in an emulator, for all 22 tunes in both data layouts.
- Real PC, v1.3: all 40,930 writes of the 22 logged tunes are identical and in the same order.
- Real PC, older version: the same for the 8,060 writes of the five tunes in the first log, which use the format 1 data.
- Timer ticks are at most 0.05 ms from their place in the v1.3 logs, once the drift between the two clocks (38 millionths) is taken out.
