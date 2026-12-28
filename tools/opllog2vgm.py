#!/usr/bin/env python3
"""Convert PicoMEM OPL logs (OPLnnnnn.LOG, format in docs/log-format.md) to VGM files.

  python opllog2vgm.py OPL00001.LOG                  -> OPL00001.vgm
  python opllog2vgm.py OPL00001.LOG -o prince.vgz    -> compressed VGM
"""
import argparse
import gzip
import struct
import sys
from pathlib import Path

LOG_HEADER = struct.Struct("<8sHHHHII8s")
LOG_RECORD = struct.Struct("<I4B")           # time, register, bank, value, type
SRC_388, SRC_SB, SRC_SB8 = 0x00, 0x01, 0x02
REC_TIMEHIGH, REC_LOST, REC_END = 0x80, 0x81, 0x82

VGM_RATE = 44100
VGM_VERSION = 0x151
VGM_HEADER_SIZE = 0x80
OPL2_CLOCK, OPL3_CLOCK = 3579545, 14318180
CMD_OPL2, CMD_OPL3_BANK0, CMD_OPL3_BANK1 = 0x5A, 0x5E, 0x5F
CMD_WAIT, CMD_END = 0x61, 0x66
TIMER_REGS = (0x02, 0x03, 0x04)              # Bank 0. No effect on the sound


def read_log(data):
    """Return (writes, lost, tick_hz), with writes a list of (time, source, register, value).
    Bit 8 of the register is the bank. The time is in units of 1/tick_hz second."""
    if len(data) < LOG_HEADER.size:
        raise ValueError("not a PicoMEM OPL log")
    magic, version, header_size, record_size, _, tick_hz, _, _ = LOG_HEADER.unpack_from(data)
    if magic != b"PMOPLLOG":
        raise ValueError("not a PicoMEM OPL log")
    if version != 1 or record_size != LOG_RECORD.size or not tick_hz:
        raise ValueError(f"log format version {version} is not supported")

    writes, lost, high = [], 0, 0
    for pos in range(header_size, len(data) - record_size + 1, record_size):
        time, b0, b1, b2, kind = LOG_RECORD.unpack_from(data, pos)
        if kind == REC_TIMEHIGH:
            high = b0 | b1 << 8 | b2 << 16
        elif kind == REC_LOST:
            lost += b0 | b1 << 8 | b2 << 16
        elif kind == REC_END:
            break
        elif kind in (SRC_388, SRC_SB, SRC_SB8):
            writes.append((high << 32 | time, kind, b0 | (b1 & 1) << 8, b2))
    return writes, lost, tick_hz


def is_opl3(writes):
    """OPL3 programs switch the chip to OPL3 mode with bit 0 of register 105h."""
    return any(reg == 0x105 and value & 1 for _, _, reg, value in writes)


def first_note_time(writes):
    """Time of the first key on (melodic or percussion), or of the first write if none."""
    for time, _, reg, value in writes:
        if 0xB0 <= reg & 0xFF <= 0xB8 and value & 0x20 or reg == 0xBD and value & 0x20 and value & 0x1F:
            return time
    return writes[0][0]


def wait_commands(samples):
    out = bytearray()
    while samples:
        n = min(samples, 0xFFFF)
        out += struct.pack("<BH", CMD_WAIT, n)
        samples -= n
    return out


def gd3_tag(title, game):
    # English/Japanese pairs: track, game, system, author. Then date, converter, notes
    fields = [title, "", game, "", "IBM PC/AT", "", "", "", "", "opllog2vgm", ""]
    text = "".join(f + "\0" for f in fields).encode("utf-16-le")
    return b"Gd3 " + struct.pack("<II", 0x100, len(text)) + text


def make_vgm(writes, tick_hz, opl3, start, tail, title="", game=""):
    """The writes before "start" are kept, all at time 0, as they can prepare the chip."""
    body = bytearray()
    now = 0
    for time, _, reg, value in writes:
        # Convert the absolute time, so that the rounding errors do not add up
        sample = (max(time - start, 0) * VGM_RATE + tick_hz // 2) // tick_hz
        body += wait_commands(sample - now)
        now = sample
        if opl3:
            body += bytes((CMD_OPL3_BANK1 if reg & 0x100 else CMD_OPL3_BANK0, reg & 0xFF, value))
        else:
            body += bytes((CMD_OPL2, reg & 0xFF, value))
    end = round(tail * VGM_RATE)
    body += wait_commands(end)
    now += end
    body.append(CMD_END)

    gd3 = gd3_tag(title, game)
    gd3_pos = VGM_HEADER_SIZE + len(body)
    header = bytearray(VGM_HEADER_SIZE)
    header[0:4] = b"Vgm "
    for offset, value in (
        (0x04, gd3_pos + len(gd3) - 0x04),   # File size
        (0x08, VGM_VERSION),
        (0x14, gd3_pos - 0x14),
        (0x18, now),                         # Length in samples
        (0x34, VGM_HEADER_SIZE - 0x34),      # Start of the data
        (0x5C, OPL3_CLOCK) if opl3 else (0x50, OPL2_CLOCK),
    ):
        struct.pack_into("<I", header, offset, value)
    return bytes(header + body + gd3), now / VGM_RATE


def main():
    parser = argparse.ArgumentParser(description="Convert a PicoMEM OPL log to VGM")
    parser.add_argument("log", type=Path)
    parser.add_argument("-o", "--output", type=Path, help="output file, compressed if it ends with .vgz")
    parser.add_argument("--chip", choices=("auto", "opl2", "opl3"), default="auto")
    parser.add_argument("--keep-silence", action="store_true", help="keep the silence before the first note")
    parser.add_argument("--tail", type=float, default=1.0, help="seconds to add after the last write (default: 1)")
    parser.add_argument("--title", default="", help="track name to store in the file")
    parser.add_argument("--game", default="", help="game name to store in the file")
    args = parser.parse_args()
    if args.tail < 0:
        parser.error("--tail can't be negative")

    try:
        writes, lost, tick_hz = read_log(args.log.read_bytes())
    except (OSError, ValueError) as error:
        sys.exit(f"{args.log}: {error}")

    opl3 = is_opl3(writes) if args.chip == "auto" else args.chip == "opl3"
    if not opl3:
        # On an OPL2 card, the Sound Blaster ports +0 to +3 are the CMS chips. There is no bank 1
        kept = [w for w in writes if w[1] != SRC_SB and not w[2] & 0x100]
        if len(kept) != len(writes):
            print(f"Note: ignored {len(writes) - len(kept)} writes that are not for an OPL2 (try --chip opl3)")
        writes = kept
    writes = [w for w in writes if w[2] not in TIMER_REGS]
    if not writes:
        sys.exit(f"{args.log}: no OPL music in this log")
    if lost:
        print(f"Warning: {lost} writes were lost during the recording")

    start = 0 if args.keep_silence else first_note_time(writes)
    vgm, seconds = make_vgm(writes, tick_hz, opl3, start, args.tail, args.title, args.game)
    output = args.output or args.log.with_suffix(".vgm")
    output.write_bytes(gzip.compress(vgm) if output.suffix.lower() == ".vgz" else vgm)
    print(f"{output}: {'OPL3' if opl3 else 'OPL2'}, {len(writes)} writes, {int(seconds) // 60}:{seconds % 60:04.1f}")


if __name__ == "__main__":
    main()
