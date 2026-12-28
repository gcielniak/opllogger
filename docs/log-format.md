# OPL log format, version 1

The format of the `OPLnnnnn.LOG` files. It does not depend on the capture hardware. The [PicoMEM](hardware/picomem.md) logger is the first to write it, which is where the `PM` of the signature comes from.

All the numbers are little-endian. A 32 byte header is followed by 8 byte records.

## Header

| Offset | Size | Content |
|---|---|---|
| 0 | 8 | `PMOPLLOG` |
| 8 | 2 | Format version: 1 |
| 10 | 2 | Header size: 32. The first record is at this offset |
| 12 | 2 | Record size: 8 |
| 14 | 2 | Sound Blaster base port (220h...), 0 if only 388h was used |
| 16 | 4 | Time units per second: 1000000 |
| 20 | 4 | Start date and time, FAT format (date in the high 16 bits). Only correct if the PicoMEM clock is set |
| 24 | 8 | Reserved: 0 |

## Records

| Offset | Size | Content |
|---|---|---|
| 0 | 4 | Time in microseconds since the start of the log, low 32 bits |
| 4 | 1 | Register number |
| 5 | 1 | Register bank: 0, or 1 for the second OPL3 register set |
| 6 | 1 | Value written |
| 7 | 1 | Type |

| Type | Meaning |
|---|---|
| 00h | Write to 388h-38Bh |
| 01h | Write to Sound Blaster port +0 to +3 |
| 02h | Write to Sound Blaster port +8 to +Bh |
| 80h | Time extension. Bytes 4-6 are bits 32 to 55 of the time, for all the next records. Until then these bits are 0. Written every 71.6 minutes |
| 81h | Writes lost at this point. Bytes 4-6 are their number |
| 82h | End of the log. The time is the total duration |

Ignore the unknown types from 80h. The time never goes backward.

## Notes for a converter

- Every data port write is logged, including the timer registers 02h, 03h and 04h (bank 0), that VGM does not need.
- Only the register number and the data are stored: selecting a register without writing to it is not logged.
- Type 01h: on Sound Blaster 1.x and 2.0 these ports are the CMS chips, not an OPL, so ignore these records.
  On the first Sound Blaster Pro (2 x OPL2), "bank 0" is the left chip, and "bank 1" the right chip.
  On Sound Blaster Pro 2 and 16 (OPL3), types 00h, 01h and 02h are all the same chip.
- A program that writes the same data to 388h and to the Sound Blaster ports appears twice.
